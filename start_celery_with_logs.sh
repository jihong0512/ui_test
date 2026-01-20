#!/bin/bash

# 停止现有的Celery worker
echo "停止现有的Celery worker..."
pkill -f "celery.*worker.*celery_app"

# 等待进程完全停止
sleep 2

# 在前台运行Celery worker（可以看到实时日志）
echo "启动Celery worker（前台运行，按Ctrl+C停止）..."
echo "========================================="
echo "智能体日志会实时显示在这里"
echo "========================================="
echo ""

cd backend
celery -A app.tasks.celery_app worker \
    --loglevel=info \
    --concurrency=4 \
    --queues=execution,generation,analysis,default,crawl
