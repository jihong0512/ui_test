#!/bin/bash

# UI智能自动化测试平台 - 部署脚本
# 解决数据库连接和容器启动问题

set -e

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo -e "${YELLOW}🚀 开始部署UI智能自动化测试平台...${NC}"

# 停止现有服务
echo -e "${YELLOW}🛑 停止现有服务...${NC}"
docker-compose down 2>/dev/null || true

# 清理相关容器和镜像
echo -e "${YELLOW}🧹 清理Docker资源...${NC}"
docker system prune -f

# 停止冲突的容器
echo -e "${YELLOW}🛑 停止可能冲突的服务...${NC}"
docker stop financial-rag-mysql 2>/dev/null || true
docker stop financial-rag-neo4j 2>/dev/null || true
docker stop financial-rag-redis 2>/dev/null || true

# 等待容器完全停止
sleep 5

# 清理Docker网络
docker network prune -f

# 创建必要的目录
echo -e "${YELLOW}📁 创建必要的目录...${NC}"
mkdir -p storage/uploads storage/screenshots logs config/neo4j config/mysql scripts

# 设置权限
chmod 755 config/neo4j config/mysql scripts

# 使用简化的Docker配置
echo -e "${YELLOW}📝 创建简化的Docker配置...${NC}"

cat > docker-compose.simple.yml << 'EOF'
version: '3.8'

services:
  # MySQL数据库 - 简化版
  mysql:
    image: mysql:8.0
    container_name: uitest_mysql
    ports:
      - "3312:3306"
    environment:
      MYSQL_ROOT_PASSWORD: "123456"
      MYSQL_DATABASE: uitest
      MYSQL_CHARACTER_SET_SERVER: utf8mb4
      MYSQL_COLLATION_SERVER: utf8mb4_unicode_ci
    volumes:
      - mysql_data:/var/lib/mysql
      - ./scripts/init_mysql.sql:/docker-entrypoint-initdb.d/init.sql
    command: >
      --default-authentication-plugin=mysql_native_password
      --character-set-server=utf8mb4
      --collation-server=utf8mb4_unicode_ci
      --innodb-buffer-pool-size=256M
      --max-connections=200
    networks:
      - uitest_network
    restart: unless-stopped

  # Redis缓存 - 简化版
  redis:
    image: redis:7-alpine
    container_name: uitest_redis
    ports:
      - "6385:6379"
    command: >
      redis-server
      --appendonly yes
      --requirepass redis123456
      --maxmemory 512mb
      --maxmemory-policy allkeys-lru
    volumes:
      - redis_data:/data
    networks:
      - uitest_network
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 30s
      timeout: 10s
      retries: 3

  # Neo4j - 简化版
  neo4j:
    image: neo4j:5.15-community
    container_name: uitest_neo4j
    ports:
      - "7476:7474"  # HTTP (Neo4j Browser)
      - "7688:7687"  # Bolt
    environment:
      NEO4J_AUTH: neo4j/uitest123456
      NEO4J_dbms_memory_heap_initial__size: 256m
      NEO4J_dbms_memory_heap_max__size: 1G
      NEO4J_dbms_security_procedures_unrestricted: gds.*,apoc.*
    volumes:
      - neo4j_data:/data
      - neo4j_logs:/logs
    networks:
      - uitest_network
    restart: unless-stopped

  # 后端服务
  backend:
    build:
      context: ./backend
      dockerfile: Dockerfile
    container_name: uitest_backend
    ports:
      - "8007:8000"
    environment:
      # 数据库连接
      DATABASE_URL: "mysql+aiomysql://root:123456@mysql:3306/uitest?charset=utf8mb4"

      # Redis连接
      REDIS_URL: "redis://redis:6379/0"

      # Neo4j连接
      NEO4J_URI: "bolt://neo4j:7687"
      NEO4J_USER: "neo4j"
      NEO4J_PASSWORD: "uitest123456"

      # 其他配置
      DEBUG: "false"
      CELERY_BROKER_URL: "redis://redis:6379/0"
      CELERY_RESULT_BACKEND: "redis://redis:6379/0"

      # 数据库连接池配置
      DB_POOL_SIZE: 5
      DB_MAX_OVERFLOW: 10

      # 时区设置
      TZ: "Asia/Shanghai"

    volumes:
      - ./backend:/app
      - uploads_data:/app/storage/uploads
      - screenshots_data:/app/storage/screenshots
      - logs_data:/app/logs

    depends_on:
      mysql:
        condition: service_started
      redis:
        condition: service_healthy
      neo4j:
        condition: service_started

    networks:
      - uitest_network

    restart: unless-stopped

  # 前端服务
  frontend:
    build:
      context: ./frontend
      dockerfile: Dockerfile
    container_name: uitest_frontend
    ports:
      - "3009:3000"
    environment:
      - REACT_APP_API_URL=http://localhost:8007
      - REACT_APP_WS_URL=ws://localhost:8007

    depends_on:
      - backend

    networks:
      - uitest_network

    restart: unless-stopped

  # Celery Worker
  celery-worker:
    build:
      context: ./backend
      dockerfile: Dockerfile
    container_name: uitest_celery_worker
    command: celery -A app.tasks.celery_app worker --loglevel=info --concurrency=2

    environment:
      DATABASE_URL: "mysql+aiomysql://root:123456@mysql:3306/uitest?charset=utf8mb4"
      REDIS_URL: "redis://redis:6379/0"
      NEO4J_URI: "bolt://neo4j:7687"
      NEO4J_USER: "neo4j"
      NEO4J_PASSWORD: "uitest123456"
      CELERY_BROKER_URL: "redis://redis:6379/0"
      CELERY_RESULT_BACKEND: "redis://redis:6379/0"
      TZ: "Asia/Shanghai"

    volumes:
      - ./backend:/app
      - uploads_data:/app/storage/uploads
      - screenshots_data:/app/storage/screenshots
      - logs_data:/app/logs

    depends_on:
      mysql:
        condition: service_started
      redis:
        condition: service_healthy
      backend:
        condition: service_started

    networks:
      - uitest_network

    restart: unless-stopped

# 网络配置
networks:
  uitest_network:
    driver: bridge
    ipam:
      config:
        - subnet: 172.26.0.0/16

# 数据卷
volumes:
  mysql_data:
    driver: local
  redis_data:
    driver: local
  neo4j_data:
    driver: local
  neo4j_logs:
    driver: local
  uploads_data:
    driver: local
  screenshots_data:
    driver: local
  logs_data:
    driver: local
EOF

echo -e "${GREEN}✅ 创建简化Docker配置完成${NC}"

# 使用简化配置启动服务
echo -e "${YELLOW}🚀 使用简化配置启动服务...${NC}"
docker-compose -f docker-compose.simple.yml down

# 首先启动基础服务
echo -e "${YELLOW}🔧 启动基础服务 (MySQL, Redis, Neo4j)...${NC}"
docker-compose -f docker-compose.simple.yml up -d mysql redis

# 等待基础服务就绪
echo -e "${YELLOW}⏳ 等待基础服务就绪...${NC}"
sleep 30

# 检查基础服务状态
echo -e "${YELLOW}🔍 检查基础服务状态...${NC}"
echo "MySQL状态:"
docker-compose -f docker-compose.simple.yml logs mysql | tail -10

echo -e "\nRedis状态:"
docker-compose -f docker-compose.simple.yml logs redis | tail -10

# 测试MySQL连接
echo -e "${YELLOW}🧪 测试MySQL连接...${NC}"
for i in {1..10}; do
    if docker-compose -f docker-compose.simple.yml exec -T mysql mysqladmin ping -h localhost -u root -p123456 2>/dev/null; then
        echo -e "${GREEN}✅ MySQL连接成功${NC}"
        break
    fi
    echo -e "${YELLOW}等待MySQL启动... ($i/10)${NC}"
    sleep 5
done

# 启动Neo4j
echo -e "${YELLOW}🧠 启动Neo4j...${NC}"
docker-compose -f docker-compose.simple.yml up -d neo4j

# 等待Neo4j就绪
echo -e "${YELLOW}⏳ 等待Neo4j就绪...${NC}"
sleep 30

# 测试Neo4j连接
echo -e "${YELLOW}🧪 测试Neo4j连接...${NC}"
for i in {1..10}; do
    if curl -f http://localhost:7476 2>/dev/null; then
        echo -e "${GREEN}✅ Neo4j连接成功${NC}"
        break
    fi
    echo -e "${YELLOW}等待Neo4j启动... ($i/10)${NC}"
    sleep 10
done

# 启动应用服务
echo -e "${YELLOW}🚀 启动应用服务...${NC}"
docker-compose -f docker-compose.simple.yml up -d backend frontend celery-worker

# 等待应用服务启动
echo -e "${YELLOW}⏳ 等待应用服务启动...${NC}"
sleep 30

# 检查所有服务状态
echo -e "${YELLOW}🔍 检查所有服务状态...${NC}"
docker-compose -f docker-compose.simple.yml ps

# 测试API连接
echo -e "${YELLOW}🌐 测试API连接...${NC}"
for i in {1..10}; do
    if curl -s http://localhost:8007/docs > /dev/null 2>&1; then
        echo -e "${GREEN}✅ 后端API连接成功${NC}"
        break
    fi
    echo -e "${YELLOW}等待后端API启动... ($i/10)${NC}"
    sleep 5
done

# 前端连接测试
echo -e "${YELLOW}🎨 测试前端连接...${NC}"
for i in {1..10}; do
    if curl -s http://localhost:3009 > /dev/null 2>&1; then
        echo -e "${GREEN}✅ 前端连接成功${NC}"
        break
    fi
    echo -e "${YELLOW}等待前端启动... ($i/10)${NC}"
    sleep 5
done

echo ""
echo -e "${GREEN}🎉 部署完成！${NC}"
echo ""
echo -e "${GREEN}📊 服务访问地址：${NC}"
echo -e "  前端应用: http://localhost:3009"
echo -e "  后端API: http://localhost:8007"
echo -e "  API文档: http://localhost:8007/docs"
echo -e "  Neo4j浏览器: http://localhost:7476 (neo4j/uitest123456)"
echo -e ""
echo -e "${GREEN}📝 登录信息：${NC}"
echo -e "  MySQL: root/123456"
echo -e "  Neo4j: neo4j/uitest123456"
echo -e "  Redis: redis123456"
echo ""
echo -e "${YELLOW}💡 管理命令：${NC}"
echo -e "  查看日志: docker-compose -f docker-compose.simple.yml logs [service_name]"
echo -e "  重启服务: docker-compose -f docker-compose.simple.yml restart [service_name]"
echo -e "  停止服务: docker-compose -f docker-compose.simple.yml down"
echo ""
echo -e "${YELLOW}🔧 故障排除：${NC}"
echo -e "  如果服务无法启动，请检查:"
echo -e "   1. Docker和系统资源是否足够"
echo -e "   2. 端口是否被占用"
echo -e "  3. 防火墙是否阻止了端口访问"
echo -e "   运行: ./deploy.sh 重新部署"
echo ""