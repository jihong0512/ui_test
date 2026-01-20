#!/bin/bash

# 前台启动Celery Worker脚本（推荐用于测试和调试）

echo "========================================="
echo "启动Celery Worker（前台运行）"
echo "========================================="
echo ""
echo "这将启动一个Celery worker，所有日志将实时显示在终端"
echo "按 Ctrl+C 可以停止worker"
echo ""
echo "启动中..."
echo ""

cd backend || exit 1

celery -A app.tasks.celery_app worker \
    --loglevel=info \
    --concurrency=4 \
    --queues=execution,generation,analysis,default,crawl
