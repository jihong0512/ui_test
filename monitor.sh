#!/bin/bash

# UI智能自动化测试平台 - 监控脚本
# 监控所有服务状态和性能

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

echo -e "${BLUE}🔍 UI智能自动化测试平台 - 服务监控${NC}"
echo "=================================================="
echo ""

# 检查Docker是否运行
if ! docker info > /dev/null 2>&1; then
    echo -e "${RED}❌ Docker未运行${NC}"
    exit 1
fi

# 检查服务状态
echo -e "${YELLOW}📊 服务状态：${NC}"
docker-compose -f docker-compose.simple.yml ps
echo ""

# 检查健康状态
echo -e "${YELLOW}🏥 健康检查：${NC}"

# MySQL健康检查
if docker-compose -f docker-compose.simple.yml exec -T mysql mysqladmin ping -h localhost -u root -p123456 > /dev/null 2>&1; then
    echo -e "${GREEN}✅ MySQL: 健康${NC}"
else
    echo -e "${RED}❌ MySQL: 不健康${NC}"
fi

# Redis健康检查
if docker-compose -f docker-compose.simple.yml exec -T redis redis-cli ping > /dev/null 2>&1; then
    echo -e "${GREEN}✅ Redis: 健康${NC}"
else
    echo -e "${RED}❌ Redis: 不健康${NC}"
fi

# Neo4j健康检查
if curl -f http://localhost:7476 > /dev/null 2>&1; then
    echo -e "${GREEN}✅ Neo4j: 健康${NC}"
else
    echo -e "${RED}❌ Neo4j: 不健康${NC}"
fi

# 后端API健康检查
if curl -s http://localhost:8007/docs > /dev/null 2>&1; then
    echo -e "${GREEN}✅ 后端API: 健康${NC}"
else
    echo -e "${RED}❌ 后端API: 不健康${NC}"
fi

# 前端健康检查
if curl -s http://localhost:3009 > /dev/null 2>&1; then
    echo -e "${GREEN}✅ 前端: 健康${NC}"
else
    echo -e "${RED}❌ 前端: 不健康${NC}"
fi

echo ""

# 资源使用情况
echo -e "${YELLOW}💻 资源使用情况：${NC}"
docker stats --no-stream --format "table {{.Container}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.NetIO}}\t{{.BlockIO}}"
echo ""

# 最近日志（最后10行）
echo -e "${YELLOW}📝 最近日志（最后10行）：${NC}"
echo "---------- 后端日志 ----------"
docker-compose -f docker-compose.simple.yml logs --tail=10 backend 2>/dev/null || echo "无法获取后端日志"
echo ""
echo "---------- 前端日志 ----------"
docker-compose -f docker-compose.simple.yml logs --tail=10 frontend 2>/dev/null || echo "无法获取前端日志"
echo ""

# 磁盘使用情况
echo -e "${YELLOW}💾 磁盘使用情况：${NC}"
df -h | grep -E "(Filesystem|/dev/)" | head -5
echo ""

# 网络连接测试
echo -e "${YELLOW}🌐 网络连接测试：${NC}"
echo "测试各个服务的端口连通性..."

ports=(
    "8007:后端API"
    "3009:前端应用"
    "3312:MySQL数据库"
    "6385:Redis缓存"
    "7476:Neo4j HTTP"
    "7688:Neo4j Bolt"
)

for port_info in "${ports[@]}"; do
    port=$(echo $port_info | cut -d: -f1)
    service=$(echo $port_info | cut -d: -f2)

    if nc -z localhost $port 2>/dev/null; then
        echo -e "${GREEN}✅ $service (端口 $port): 可访问${NC}"
    else
        echo -e "${RED}❌ $service (端口 $port): 无法访问${NC}"
    fi
done

echo ""
echo "=================================================="
echo -e "${BLUE}监控完成 - $(date)${NC}"