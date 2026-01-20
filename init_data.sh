#!/bin/bash
# 初始化数据脚本
# 用于 Docker 部署后初始化数据库和测试数据

set -e

echo "=========================================="
echo "🚀 开始初始化数据"
echo "=========================================="

# 等待后端服务启动
echo "⏳ 等待后端服务启动..."
MAX_RETRIES=30
RETRY_COUNT=0

while [ $RETRY_COUNT -lt $MAX_RETRIES ]; do
    if curl -f -s http://localhost:8007/health > /dev/null 2>&1 || \
       curl -f -s http://localhost:8007/docs > /dev/null 2>&1; then
        echo "✅ 后端服务已启动"
        break
    fi
    RETRY_COUNT=$((RETRY_COUNT + 1))
    echo "等待中... ($RETRY_COUNT/$MAX_RETRIES)"
    sleep 2
done

if [ $RETRY_COUNT -eq $MAX_RETRIES ]; then
    echo "❌ 后端服务启动超时"
    exit 1
fi

# 等待数据库初始化完成
echo "⏳ 等待数据库初始化..."
sleep 5

# 运行 Python 初始化脚本
echo "📦 创建测试数据..."
if [ -f "create_test_data.py" ]; then
    python3 create_test_data.py
else
    echo "⚠️  未找到 create_test_data.py，跳过测试数据创建"
fi

echo "=========================================="
echo "✅ 数据初始化完成"
echo "=========================================="
echo ""
echo "访问地址:"
echo "  - 前端: http://localhost:3009"
echo "  - 后端API: http://localhost:8007"
echo "  - API文档: http://localhost:8007/docs"
echo "  - MinIO控制台: http://localhost:9001"
echo ""
echo "默认账号:"
echo "  - 用户名: admin"
echo "  - 密码: admin123"
echo ""







