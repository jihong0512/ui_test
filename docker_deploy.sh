#!/bin/bash
# Docker 部署脚本
# 用于一键部署前后端服务

set -e

echo "=========================================="
echo "🐳 Docker 部署脚本"
echo "=========================================="

# 检查 Docker 和 Docker Compose
if ! command -v docker &> /dev/null; then
    echo "❌ Docker 未安装，请先安装 Docker"
    exit 1
fi

if ! command -v docker-compose &> /dev/null && ! docker compose version &> /dev/null; then
    echo "❌ Docker Compose 未安装，请先安装 Docker Compose"
    exit 1
fi

# 使用 docker compose 或 docker-compose
if docker compose version &> /dev/null; then
    DOCKER_COMPOSE="docker compose"
else
    DOCKER_COMPOSE="docker-compose"
fi

echo "✅ Docker 环境检查通过"
echo ""

# 停止现有容器
echo "🛑 停止现有容器..."
$DOCKER_COMPOSE down

# 清理旧镜像（可选）
read -p "是否清理旧镜像? (y/N): " -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
    echo "🧹 清理旧镜像..."
    $DOCKER_COMPOSE build --no-cache
else
    echo "🔨 构建镜像..."
    $DOCKER_COMPOSE build
fi

# 启动服务
echo "🚀 启动服务..."
$DOCKER_COMPOSE up -d

# 等待服务启动
echo "⏳ 等待服务启动..."
sleep 10

# 显示服务状态
echo ""
echo "📊 服务状态:"
$DOCKER_COMPOSE ps

# 等待数据库初始化
echo ""
echo "⏳ 等待数据库初始化..."
sleep 15

# 运行初始化脚本
if [ -f "init_data.sh" ]; then
    echo "📦 初始化数据..."
    chmod +x init_data.sh
    ./init_data.sh || echo "⚠️  数据初始化失败，可以稍后手动运行"
fi

echo ""
echo "=========================================="
echo "✅ 部署完成！"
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
echo "查看日志:"
echo "  $DOCKER_COMPOSE logs -f [service_name]"
echo ""
echo "停止服务:"
echo "  $DOCKER_COMPOSE down"
echo ""







