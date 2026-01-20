#!/bin/bash

# UI智能自动化测试平台启动脚本

echo "========================================="
echo "UI智能自动化测试平台"
echo "========================================="
echo ""

# 检查Docker是否安装
if ! command -v docker &> /dev/null; then
    echo "错误: Docker未安装，请先安装Docker"
    exit 1
fi

# 检查Docker Compose是否安装
if ! command -v docker-compose &> /dev/null; then
    echo "错误: Docker Compose未安装，请先安装Docker Compose"
    exit 1
fi

# 创建.env文件（如果不存在）
if [ ! -f .env ]; then
    echo "创建.env文件..."
    cp .env.example .env
    echo ".env文件已创建，请根据需要修改配置"
fi

# 停止并删除旧容器
echo "停止旧容器..."
docker-compose down

# 构建并启动服务
echo "构建并启动服务..."
docker-compose up -d --build

# 等待服务启动
echo "等待服务启动..."
sleep 10

# 检查服务状态
echo ""
echo "========================================="
echo "服务状态:"
echo "========================================="
docker-compose ps

echo ""
echo "========================================="
echo "服务访问地址:"
echo "========================================="
echo "前端界面: http://localhost:3009"
echo "后端API: http://localhost:8007"
echo "API文档: http://localhost:8007/docs"
echo "MinIO控制台: http://localhost:9001"
echo ""
echo "默认登录账户:"
echo "用户名: admin"
echo "密码: admin123"
echo ""
echo "========================================="
echo "查看日志: docker-compose logs -f"
echo "停止服务: docker-compose down"
echo "========================================="

