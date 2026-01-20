#!/bin/bash

# 重启Celery Worker脚本

echo "========================================="
echo "重启Celery Worker"
echo "========================================="
echo ""

# 停止所有现有的Celery worker
echo "1. 停止现有的Celery worker..."
pkill -f "celery.*worker.*celery_app"

# 等待进程完全停止
sleep 2

# 检查是否还有进程
remaining=$(ps aux | grep "celery.*worker.*celery_app" | grep -v grep | wc -l)
if [ $remaining -gt 0 ]; then
    echo "⚠️  仍有 $remaining 个worker进程，强制停止..."
    pkill -9 -f "celery.*worker.*celery_app"
    sleep 1
fi

# 创建日志目录
mkdir -p logs

# 切换到backend目录
cd backend || exit 1

# 在后台运行Celery worker，日志重定向到文件
echo "2. 启动新的Celery worker（后台运行）..."
nohup celery -A app.tasks.celery_app worker \
    --loglevel=info \
    --concurrency=4 \
    --queues=execution,generation,analysis,default,crawl \
    > ../logs/celery_worker.log 2>&1 &

CELERY_PID=$!
echo $CELERY_PID > ../logs/celery_worker.pid

echo ""
echo "✅ Celery worker 已重启 (PID: $CELERY_PID)"
echo "📄 日志文件: logs/celery_worker.log"
echo ""
echo "查看日志:"
echo "  tail -f logs/celery_worker.log"
echo ""
echo "验证worker状态:"
echo "  cd backend && celery -A app.tasks.celery_app inspect active_queues"
echo "========================================="
