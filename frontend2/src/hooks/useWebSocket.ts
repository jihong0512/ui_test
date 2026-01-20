/**
 * WebSocket Hook
 * 用于实时接收任务进度和状态更新
 */
import { useEffect, useRef, useState, useCallback } from 'react';

interface WebSocketMessage {
  type: string;
  task_id?: number;
  progress?: number;
  message?: string;
  status?: string;
  sub_status?: string;
  current_step?: string;
  timestamp?: string;
  [key: string]: any;
}

interface UseWebSocketOptions {
  taskId?: number;
  userId?: number;
  onMessage?: (message: WebSocketMessage) => void;
  onProgress?: (progress: number, message: string) => void;
  onStatusChange?: (status: string, message?: string) => void;
  autoReconnect?: boolean;
  reconnectInterval?: number;
}

export const useWebSocket = (options: UseWebSocketOptions = {}) => {
  const {
    taskId,
    userId,
    onMessage,
    onProgress,
    onStatusChange,
    autoReconnect = true,
    reconnectInterval = 3000,
  } = options;

  const [isConnected, setIsConnected] = useState(false);
  const [connectionId, setConnectionId] = useState<string | null>(null);
  const wsRef = useRef<WebSocket | null>(null);
  const reconnectTimeoutRef = useRef<NodeJS.Timeout | null>(null);
  const reconnectAttemptsRef = useRef(0);
  const maxReconnectAttempts = 5;

  const getWebSocketUrl = useCallback(() => {
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const host = window.location.host;
    const port = process.env.REACT_APP_API_PORT || '8007';
    const baseUrl = `${protocol}//${host.split(':')[0]}:${port}`;
    
    if (taskId) {
      return `${baseUrl}/api/v1/ws/${taskId}${userId ? `?user_id=${userId}` : ''}`;
    }
    return `${baseUrl}/api/v1/ws${userId ? `?user_id=${userId}` : ''}`;
  }, [taskId, userId]);

  const connect = useCallback(() => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      return; // 已经连接
    }

    try {
      const url = getWebSocketUrl();
      const ws = new WebSocket(url);

      ws.onopen = () => {
        console.log('WebSocket connected');
        setIsConnected(true);
        reconnectAttemptsRef.current = 0;
      };

      ws.onmessage = (event) => {
        try {
          const message: WebSocketMessage = JSON.parse(event.data);
          
          // 设置连接ID
          if (message.type === 'connected' && message.connection_id) {
            setConnectionId(message.connection_id);
          }
          
          // 处理进度更新
          if (message.type === 'task_progress' && message.progress !== undefined) {
            onProgress?.(message.progress, message.message || '');
          }
          
          // 处理状态变更
          if (message.type === 'task_status_change' && message.status) {
            onStatusChange?.(message.status, message.message);
          }
          
          // 通用消息处理
          onMessage?.(message);
        } catch (error) {
          console.error('Failed to parse WebSocket message:', error);
        }
      };

      ws.onerror = (error) => {
        console.error('WebSocket error:', error);
        setIsConnected(false);
      };

      ws.onclose = () => {
        console.log('WebSocket disconnected');
        setIsConnected(false);
        
        // 自动重连
        if (autoReconnect && reconnectAttemptsRef.current < maxReconnectAttempts) {
          reconnectAttemptsRef.current++;
          reconnectTimeoutRef.current = setTimeout(() => {
            console.log(`Reconnecting... (attempt ${reconnectAttemptsRef.current})`);
            connect();
          }, reconnectInterval);
        }
      };

      wsRef.current = ws;
    } catch (error) {
      console.error('Failed to create WebSocket connection:', error);
      setIsConnected(false);
    }
  }, [getWebSocketUrl, onMessage, onProgress, onStatusChange, autoReconnect, reconnectInterval]);

  const disconnect = useCallback(() => {
    if (reconnectTimeoutRef.current) {
      clearTimeout(reconnectTimeoutRef.current);
      reconnectTimeoutRef.current = null;
    }

    if (wsRef.current) {
      wsRef.current.close();
      wsRef.current = null;
    }

    setIsConnected(false);
    setConnectionId(null);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const sendMessage = useCallback((message: any) => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify(message));
    } else {
      console.warn('WebSocket is not connected');
    }
  }, []);

  useEffect(() => {
    connect();
    
    return () => {
      disconnect();
    };
  }, [connect, disconnect]);

  return {
    isConnected,
    connectionId,
    connect,
    disconnect,
    sendMessage,
  };
};

