"""
WebSocket端点
用于实时推送任务进度和状态更新
"""
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query
from typing import Optional
import uuid
from loguru import logger

from app.services.websocket_manager import connection_manager

router = APIRouter()


@router.websocket("/ws/{task_id}")
async def websocket_endpoint(
    websocket: WebSocket,
    task_id: int,
    user_id: Optional[int] = Query(None)
):
    """
    WebSocket端点 - 订阅任务更新
    
    Args:
        websocket: WebSocket连接
        task_id: 任务ID
        user_id: 用户ID（可选）
    """
    connection_id = str(uuid.uuid4())
    
    try:
        # 接受连接
        await connection_manager.connect(websocket, connection_id, user_id)
        
        # 订阅任务
        connection_manager.subscribe_to_task(connection_id, task_id)
        
        # 发送欢迎消息
        await websocket.send_json({
            "type": "connected",
            "connection_id": connection_id,
            "task_id": task_id,
            "message": "Connected to task updates"
        })
        
        # 保持连接，接收消息
        while True:
            try:
                data = await websocket.receive_text()
                # 处理客户端消息（如取消订阅等）
                logger.debug(f"Received message from {connection_id}: {data}")
            except WebSocketDisconnect:
                break
                
    except WebSocketDisconnect:
        logger.info(f"WebSocket disconnected: {connection_id}")
    except Exception as e:
        logger.error(f"WebSocket error for {connection_id}: {e}")
    finally:
        connection_manager.disconnect(connection_id)


@router.websocket("/ws")
async def websocket_general_endpoint(
    websocket: WebSocket,
    user_id: Optional[int] = Query(None)
):
    """
    通用WebSocket端点 - 接收所有用户相关更新
    
    Args:
        websocket: WebSocket连接
        user_id: 用户ID（可选）
    """
    connection_id = str(uuid.uuid4())
    
    try:
        # 接受连接
        await connection_manager.connect(websocket, connection_id, user_id)
        
        # 发送欢迎消息
        await websocket.send_json({
            "type": "connected",
            "connection_id": connection_id,
            "message": "Connected to general updates"
        })
        
        # 保持连接
        while True:
            try:
                data = await websocket.receive_text()
                logger.debug(f"Received message from {connection_id}: {data}")
            except WebSocketDisconnect:
                break
                
    except WebSocketDisconnect:
        logger.info(f"WebSocket disconnected: {connection_id}")
    except Exception as e:
        logger.error(f"WebSocket error for {connection_id}: {e}")
    finally:
        connection_manager.disconnect(connection_id)

