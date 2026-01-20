"""
WebSocket管理器
用于实时推送任务进度和状态更新
"""
import asyncio
import time
from typing import Dict, Any, Set, Optional
from fastapi import WebSocket, WebSocketDisconnect
from datetime import datetime
import json
from loguru import logger
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.test_task import TestTask


class ConnectionManager:
    """WebSocket连接管理器"""
    
    def __init__(self):
        # 存储活跃连接：{connection_id: websocket}
        self.active_connections: Dict[str, WebSocket] = {}
        # 任务订阅：{task_id: Set[connection_id]}
        self.task_subscriptions: Dict[int, Set[str]] = {}
        # 用户连接：{user_id: Set[connection_id]}
        self.user_connections: Dict[int, Set[str]] = {}
        # 推送节流：按 task_id 合并/去抖
        self._pending_task_messages: Dict[int, Dict[str, Any]] = {}
        self._task_flush_handles: Dict[int, asyncio.Task] = {}
        self._last_task_broadcast: Dict[int, float] = {}
        self._task_throttle_window = 0.15  # 150ms 内的多条消息合并
    
    async def connect(self, websocket: WebSocket, connection_id: str, user_id: Optional[int] = None):
        """
        接受WebSocket连接
        
        Args:
            websocket: WebSocket连接
            connection_id: 连接ID
            user_id: 用户ID（可选）
        """
        await websocket.accept()
        self.active_connections[connection_id] = websocket
        
        if user_id:
            if user_id not in self.user_connections:
                self.user_connections[user_id] = set()
            self.user_connections[user_id].add(connection_id)
        
        logger.info(f"WebSocket connected: {connection_id}, user_id: {user_id}")
    
    def disconnect(self, connection_id: str):
        """
        断开WebSocket连接
        
        Args:
            connection_id: 连接ID
        """
        if connection_id in self.active_connections:
            del self.active_connections[connection_id]
        
        # 从任务订阅中移除
        for task_id, connections in self.task_subscriptions.items():
            connections.discard(connection_id)
        
        # 从用户连接中移除
        for user_id, connections in self.user_connections.items():
            connections.discard(connection_id)

        empty_task_ids = [task_id for task_id, connections in self.task_subscriptions.items() if not connections]
        for task_id in empty_task_ids:
            self.task_subscriptions.pop(task_id, None)
            self._pending_task_messages.pop(task_id, None)
            self._last_task_broadcast.pop(task_id, None)
            handle = self._task_flush_handles.pop(task_id, None)
            if handle:
                handle.cancel()
        
        logger.info(f"WebSocket disconnected: {connection_id}")
    
    def subscribe_to_task(self, connection_id: str, task_id: int):
        """
        订阅任务更新
        
        Args:
            connection_id: 连接ID
            task_id: 任务ID
        """
        if task_id not in self.task_subscriptions:
            self.task_subscriptions[task_id] = set()
        self.task_subscriptions[task_id].add(connection_id)
        logger.debug(f"Connection {connection_id} subscribed to task {task_id}")
    
    def unsubscribe_from_task(self, connection_id: str, task_id: int):
        """
        取消订阅任务更新
        
        Args:
            connection_id: 连接ID
            task_id: 任务ID
        """
        if task_id in self.task_subscriptions:
            self.task_subscriptions[task_id].discard(connection_id)
        logger.debug(f"Connection {connection_id} unsubscribed from task {task_id}")
    
    async def send_personal_message(self, message: Dict[str, Any], connection_id: str):
        """
        发送个人消息
        
        Args:
            message: 消息内容
            connection_id: 连接ID
        """
        if connection_id in self.active_connections:
            try:
                websocket = self.active_connections[connection_id]
                await websocket.send_json(message)
            except Exception as e:
                logger.error(f"Failed to send message to {connection_id}: {e}")
                self.disconnect(connection_id)
    
    async def broadcast_to_task(self, task_id: int, message: Dict[str, Any]):
        """
        向订阅任务的所有连接广播消息
        
        Args:
            task_id: 任务ID
            message: 消息内容
        """
        if task_id not in self.task_subscriptions:
            return

        now = time.monotonic()
        last_sent = self._last_task_broadcast.get(task_id, 0)

        # 如果距离上次推送时间足够远，直接发送；否则合并消息并延迟发送
        if (now - last_sent) >= self._task_throttle_window and task_id not in self._pending_task_messages:
            self._last_task_broadcast[task_id] = now
            await self._send_to_task_subscribers(task_id, message)
            return

        merged = {**self._pending_task_messages.get(task_id, {}), **message}
        merged.setdefault("timestamp", datetime.utcnow().isoformat())
        self._pending_task_messages[task_id] = merged

        if task_id not in self._task_flush_handles:
            self._task_flush_handles[task_id] = asyncio.create_task(self._flush_task_message(task_id))

    async def _send_to_task_subscribers(self, task_id: int, message: Dict[str, Any]):
        """发送消息到订阅了某 task_id 的连接。"""
        if task_id not in self.task_subscriptions:
            return

        disconnected = []
        for connection_id in self.task_subscriptions[task_id]:
            if connection_id in self.active_connections:
                try:
                    websocket = self.active_connections[connection_id]
                    await websocket.send_json(message)
                except Exception as e:
                    logger.error(f"Failed to broadcast to {connection_id}: {e}")
                    disconnected.append(connection_id)
            else:
                disconnected.append(connection_id)

        for connection_id in disconnected:
            self.disconnect(connection_id)

    async def _flush_task_message(self, task_id: int):
        """将合并的任务消息在节流窗口后统一推送。"""
        try:
            await asyncio.sleep(self._task_throttle_window)
            payload = self._pending_task_messages.pop(task_id, None)
            if payload:
                self._last_task_broadcast[task_id] = time.monotonic()
                await self._send_to_task_subscribers(task_id, payload)
        finally:
            self._task_flush_handles.pop(task_id, None)
    
    async def broadcast_to_user(self, user_id: int, message: Dict[str, Any]):
        """
        向用户的所有连接广播消息
        
        Args:
            user_id: 用户ID
            message: 消息内容
        """
        if user_id not in self.user_connections:
            return
        
        disconnected = []
        for connection_id in self.user_connections[user_id]:
            if connection_id in self.active_connections:
                try:
                    websocket = self.active_connections[connection_id]
                    await websocket.send_json(message)
                except Exception as e:
                    logger.error(f"Failed to broadcast to user {user_id}: {e}")
                    disconnected.append(connection_id)
            else:
                disconnected.append(connection_id)
        
        # 清理断开的连接
        for connection_id in disconnected:
            self.disconnect(connection_id)


class TaskProgressBroadcaster:
    """任务进度广播器"""
    
    def __init__(self, connection_manager: ConnectionManager):
        self.connection_manager = connection_manager
    
    async def broadcast_progress(
        self,
        task_id: int,
        progress: int,
        message: str,
        sub_status: Optional[str] = None,
        current_step: Optional[str] = None
    ):
        """
        广播任务进度
        
        Args:
            task_id: 任务ID
            progress: 进度（0-100）
            message: 进度消息
            sub_status: 子状态
            current_step: 当前步骤
        """
        broadcast_message = {
            "type": "task_progress",
            "task_id": task_id,
            "progress": progress,
            "message": message,
            "sub_status": sub_status,
            "current_step": current_step,
            "timestamp": datetime.utcnow().isoformat()
        }
        
        await self.connection_manager.broadcast_to_task(task_id, broadcast_message)
        logger.debug(f"Broadcasted progress for task {task_id}: {progress}% - {message}")
    
    async def broadcast_status_change(
        self,
        task_id: int,
        status: str,
        message: Optional[str] = None
    ):
        """
        广播任务状态变更
        
        Args:
            task_id: 任务ID
            status: 新状态
            message: 状态变更消息
        """
        broadcast_message = {
            "type": "task_status_change",
            "task_id": task_id,
            "status": status,
            "message": message or f"Task status changed to {status}",
            "timestamp": datetime.utcnow().isoformat()
        }
        
        await self.connection_manager.broadcast_to_task(task_id, broadcast_message)
        logger.debug(f"Broadcasted status change for task {task_id}: {status}")


# 全局实例
connection_manager = ConnectionManager()
task_progress_broadcaster = TaskProgressBroadcaster(connection_manager)
