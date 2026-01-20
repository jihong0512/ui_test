#!/bin/bash

# 本地开发环境停止脚本

echo "========================================="
echo "停止本地开发服务"
echo "========================================="
echo ""

# 停止 Celery Worker
if [ -f "logs/celery_worker.pid" ]; then
    CELERY_PID=$(cat logs/celery_worker.pid)
    if ps -p $CELERY_PID > /dev/null 2>&1; then
        kill $CELERY_PID
        echo "✓ 已停止 Celery Worker (PID: $CELERY_PID)"
    else
        echo "⚠️  Celery Worker 进程不存在"
    fi
    rm -f logs/celery_worker.pid
else
    # 尝试通过进程名查找并停止
    pkill -f "celery.*worker.*celery_app" && echo "✓ 已停止 Celery Worker" || echo "⚠️  未找到 Celery Worker 进程"
fi

# 停止后端服务
if [ -f "logs/backend.pid" ]; then
    BACKEND_PID=$(cat logs/backend.pid)
    if ps -p $BACKEND_PID > /dev/null 2>&1; then
        kill $BACKEND_PID
        echo "✓ 已停止后端服务 (PID: $BACKEND_PID)"
    else
        echo "⚠️  后端服务进程不存在"
    fi
    rm -f logs/backend.pid
else
    # 尝试通过进程名查找并停止
    pkill -f "uvicorn.*app.main:app" && echo "✓ 已停止后端服务" || echo "⚠️  未找到后端服务进程"
fi

# 停止前端服务
if [ -f "logs/frontend.pid" ]; then
    FRONTEND_PID=$(cat logs/frontend.pid)
    if ps -p $FRONTEND_PID > /dev/null 2>&1; then
        kill $FRONTEND_PID
        echo "✓ 已停止前端服务 (PID: $FRONTEND_PID)"
    else
        echo "⚠️  前端服务进程不存在"
    fi
    rm -f logs/frontend.pid
else
    # 尝试通过进程名查找并停止
    pkill -f "react-scripts.*start" && echo "✓ 已停止前端服务" || echo "⚠️  未找到前端服务进程"
fi

echo ""
echo "========================================="
echo "✓ 所有服务已停止"
echo "========================================="

