#!/bin/bash

# 停止现有的Celery worker
echo "停止现有的Celery worker..."
pkill -f "celery.*worker.*celery_app"

# 等待进程完全停止
sleep 2

# 创建日志目录
mkdir -p logs

# 在后台运行Celery worker，日志重定向到文件
echo "启动Celery worker（后台运行，日志输出到 logs/celery_worker.log）..."
cd backend
nohup celery -A app.tasks.celery_app worker \
    --loglevel=info \
    --concurrency=4 \
    --queues=execution,generation,analysis,default,crawl \
    > ../logs/celery_worker.log 2>&1 &

CELERY_PID=$!
echo $CELERY_PID > ../logs/celery_worker.pid
echo "Celery worker 已启动 (PID: $CELERY_PID)"
echo "查看日志: tail -f logs/celery_worker.log"
