#!/bin/bash

# 本地开发环境启动脚本
# 用于启动后端、前端和 Celery worker

echo "========================================="
echo "UI智能自动化测试平台 - 本地开发环境"
echo "========================================="
echo ""

# 检查是否在项目根目录
if [ ! -d "backend" ] || [ ! -d "frontend" ]; then
    echo "错误: 请在项目根目录运行此脚本"
    exit 1
fi

# 颜色定义
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

# 检查 Python 虚拟环境
# 优先检查是否有已激活的虚拟环境，然后检查 backend/venv 或 backend/.venv
HAS_VENV=false
USE_BACKEND_VENV=false

if [ -n "$VIRTUAL_ENV" ]; then
    # 检测到已激活的虚拟环境
    echo -e "${GREEN}✓ 检测到已激活的虚拟环境: $VIRTUAL_ENV${NC}"
    HAS_VENV=true
elif [ -n "$CONDA_DEFAULT_ENV" ]; then
    # 检测到 Conda 环境
    echo -e "${GREEN}✓ 检测到 Conda 环境: $CONDA_DEFAULT_ENV${NC}"
    HAS_VENV=true
elif [ -d "backend/venv" ]; then
    echo -e "${GREEN}✓ 找到 backend/venv 虚拟环境${NC}"
    HAS_VENV=true
    USE_BACKEND_VENV=true
elif [ -d "backend/.venv" ]; then
    echo -e "${GREEN}✓ 找到 backend/.venv 虚拟环境${NC}"
    HAS_VENV=true
    USE_BACKEND_VENV=true
else
    echo -e "${YELLOW}⚠️  未找到标准的 Python 虚拟环境${NC}"
    echo -e "${YELLOW}   将使用当前 Python 环境: $(which python)${NC}"
    echo -e "${YELLOW}   请确保已安装所有依赖（pip install -r backend/requirements.txt）${NC}"
    HAS_VENV=true  # 允许继续，但给出警告
fi

# 检查 Node.js 依赖
if [ ! -d "frontend/node_modules" ]; then
    echo -e "${YELLOW}警告: 前端依赖未安装，请先安装：${NC}"
    echo "  cd frontend && npm install"
    exit 1
fi

# 检查 Redis 是否运行
# 尝试多种方式检查Redis连接
REDIS_OK=false

# 方式1: 尝试从Docker容器内检查（如果Redis在Docker中）
REDIS_CONTAINER=$(docker ps --format '{{.Names}}' | grep -i redis | head -1)
if [ -n "$REDIS_CONTAINER" ]; then
    # 尝试无密码
    if docker exec "$REDIS_CONTAINER" redis-cli ping &>/dev/null 2>&1; then
        echo -e "${GREEN}✓ Redis 在 Docker 中运行 (容器: $REDIS_CONTAINER)${NC}"
        REDIS_OK=true
    # 尝试常见密码
    elif docker exec "$REDIS_CONTAINER" redis-cli -a Qq204700 ping &>/dev/null 2>&1; then
        echo -e "${GREEN}✓ Redis 在 Docker 中运行 (容器: $REDIS_CONTAINER, 密码: Qq204700)${NC}"
        REDIS_OK=true
    elif docker exec "$REDIS_CONTAINER" redis-cli -a redis123456 ping &>/dev/null 2>&1; then
        echo -e "${GREEN}✓ Redis 在 Docker 中运行 (容器: $REDIS_CONTAINER, 密码: redis123456)${NC}"
        REDIS_OK=true
    else
        # 即使无法ping，如果容器在运行，也认为Redis可用
        echo -e "${GREEN}✓ Redis 容器在运行 (容器: $REDIS_CONTAINER)${NC}"
        echo -e "${YELLOW}   注意: 无法验证Redis连接，请确保密码配置正确${NC}"
        REDIS_OK=true
    fi
fi

# 方式2: 尝试本地连接（如果redis-cli可用）
if [ "$REDIS_OK" = false ] && command -v redis-cli &>/dev/null; then
    # 尝试无密码连接（默认端口6379）
    if redis-cli -h localhost -p 6379 ping &>/dev/null 2>&1; then
        echo -e "${GREEN}✓ Redis 运行正常（无密码，端口6379）${NC}"
        REDIS_OK=true
    # 尝试带密码连接（端口6379，密码Qq204700）
    elif redis-cli -h localhost -p 6379 -a Qq204700 ping &>/dev/null 2>&1; then
        echo -e "${GREEN}✓ Redis 运行正常（端口6379，密码: Qq204700）${NC}"
        REDIS_OK=true
    # 尝试配置文件中的Redis连接（端口6385，密码redis123456）
    elif redis-cli -h localhost -p 6385 -a redis123456 ping &>/dev/null 2>&1; then
        echo -e "${GREEN}✓ Redis 运行正常（端口6385，密码: redis123456）${NC}"
        REDIS_OK=true
    fi
fi

# 如果所有方式都失败，给出警告但允许继续（Redis可能在运行但配置不同）
if [ "$REDIS_OK" = false ]; then
    echo -e "${YELLOW}⚠️  无法通过标准方式检测Redis连接${NC}"
    echo -e "${YELLOW}   但Redis可能在运行（配置不同或需要特殊连接方式）${NC}"
    echo -e "${YELLOW}   如果后续出现Redis连接错误，请检查Redis配置${NC}"
    echo -e "${YELLOW}   请确保 backend/.env 中的 REDIS_URL 配置正确${NC}"
    # 不退出，允许继续运行
fi

# 检查 MySQL 是否运行
# 尝试多种方式检查MySQL连接
MYSQL_OK=false

# 方式1: 尝试从Docker容器内检查（如果MySQL在Docker中）
MYSQL_CONTAINER=$(docker ps --format '{{.Names}}' | grep -iE "mysql|mariadb" | head -1)
if [ -n "$MYSQL_CONTAINER" ]; then
    # 尝试常见密码
    if docker exec "$MYSQL_CONTAINER" mysql -uroot -pQq204700 -e "SELECT 1;" &>/dev/null 2>&1; then
        echo -e "${GREEN}✓ MySQL 在 Docker 中运行 (容器: $MYSQL_CONTAINER, 密码: Qq204700)${NC}"
        MYSQL_OK=true
    elif docker exec "$MYSQL_CONTAINER" mysql -uroot -p123456 -e "SELECT 1;" &>/dev/null 2>&1; then
        echo -e "${GREEN}✓ MySQL 在 Docker 中运行 (容器: $MYSQL_CONTAINER, 密码: 123456)${NC}"
        MYSQL_OK=true
    elif docker exec "$MYSQL_CONTAINER" mysql -uroot -e "SELECT 1;" &>/dev/null 2>&1; then
        echo -e "${GREEN}✓ MySQL 在 Docker 中运行 (容器: $MYSQL_CONTAINER, 无密码)${NC}"
        MYSQL_OK=true
    else
        # 即使无法连接，如果容器在运行，也认为MySQL可用
        echo -e "${GREEN}✓ MySQL 容器在运行 (容器: $MYSQL_CONTAINER)${NC}"
        echo -e "${YELLOW}   注意: 无法验证MySQL连接，请确保密码配置正确${NC}"
        MYSQL_OK=true
    fi
fi

# 方式2: 尝试本地连接（如果mysqladmin可用）
if [ "$MYSQL_OK" = false ] && command -v mysqladmin &>/dev/null; then
    # 尝试默认端口3306，密码Qq204700
    if mysqladmin -h localhost -P 3306 -u root -pQq204700 ping &>/dev/null 2>&1; then
        echo -e "${GREEN}✓ MySQL 运行正常（端口3306，密码: Qq204700）${NC}"
        MYSQL_OK=true
    # 尝试配置文件中的端口3312，密码123456
    elif mysqladmin -h localhost -P 3312 -u root -p123456 ping &>/dev/null 2>&1; then
        echo -e "${GREEN}✓ MySQL 运行正常（端口3312，密码: 123456）${NC}"
        MYSQL_OK=true
    # 尝试默认端口3306，密码123456
    elif mysqladmin -h localhost -P 3306 -u root -p123456 ping &>/dev/null 2>&1; then
        echo -e "${GREEN}✓ MySQL 运行正常（端口3306，密码: 123456）${NC}"
        MYSQL_OK=true
    # 尝试无密码
    elif mysqladmin -h localhost -P 3306 -u root ping &>/dev/null 2>&1; then
        echo -e "${GREEN}✓ MySQL 运行正常（端口3306，无密码）${NC}"
        MYSQL_OK=true
    fi
fi

# 如果所有方式都失败，给出警告但允许继续（MySQL可能在运行但配置不同）
if [ "$MYSQL_OK" = false ]; then
    echo -e "${YELLOW}⚠️  无法通过标准方式检测MySQL连接${NC}"
    echo -e "${YELLOW}   但MySQL可能在运行（配置不同或需要特殊连接方式）${NC}"
    echo -e "${YELLOW}   如果后续出现MySQL连接错误，请检查MySQL配置${NC}"
    echo -e "${YELLOW}   请确保 backend/.env 中的 DATABASE_URL 配置正确${NC}"
    # 不退出，允许继续运行
fi

echo -e "${GREEN}✓ 环境检查通过${NC}"
echo ""

# 创建日志目录
mkdir -p logs

# 启动 Celery Worker（后台运行）
echo -e "${YELLOW}🚀 启动 Celery Worker...${NC}"
cd backend
# 只有在没有已激活的虚拟环境时才激活 backend/venv
if [ -z "$VIRTUAL_ENV" ]; then
    if [ -d "venv" ]; then
        source venv/bin/activate
    elif [ -d ".venv" ]; then
        source .venv/bin/activate
    fi
fi

# 检查是否已有 Celery worker 在运行
if pgrep -f "celery.*worker.*celery_app" > /dev/null; then
    echo -e "${YELLOW}⚠️  Celery Worker 已在运行${NC}"
else
    nohup celery -A app.tasks.celery_app worker \
        --loglevel=info \
        --concurrency=4 \
        --queues=execution,generation,analysis,default,crawl \
        > ../logs/celery_worker.log 2>&1 &
    CELERY_PID=$!
    echo $CELERY_PID > ../logs/celery_worker.pid
    echo -e "${GREEN}✓ Celery Worker 已启动 (PID: $CELERY_PID)${NC}"
    echo "  日志文件: logs/celery_worker.log"
fi

cd ..

# 启动后端服务（后台运行）
echo -e "${YELLOW}🚀 启动后端服务...${NC}"
cd backend
# 只有在没有已激活的虚拟环境时才激活 backend/venv
if [ -z "$VIRTUAL_ENV" ]; then
    if [ -d "venv" ]; then
        source venv/bin/activate
    elif [ -d ".venv" ]; then
        source .venv/bin/activate
    fi
fi

if pgrep -f "uvicorn.*app.main:app" > /dev/null; then
    echo -e "${YELLOW}⚠️  后端服务已在运行${NC}"
else
    nohup uvicorn app.main:app --reload --port 8007 \
        > ../logs/backend.log 2>&1 &
    BACKEND_PID=$!
    echo $BACKEND_PID > ../logs/backend.pid
    echo -e "${GREEN}✓ 后端服务已启动 (PID: $BACKEND_PID)${NC}"
    echo "  日志文件: logs/backend.log"
    echo "  API 文档: http://localhost:8007/docs"
fi

cd ..

# 启动前端服务（后台运行）
echo -e "${YELLOW}🚀 启动前端服务...${NC}"
cd frontend

if pgrep -f "react-scripts.*start" > /dev/null; then
    echo -e "${YELLOW}⚠️  前端服务已在运行${NC}"
else
    export PORT=3001
    nohup npm run dev \
        > ../logs/frontend.log 2>&1 &
    FRONTEND_PID=$!
    echo $FRONTEND_PID > ../logs/frontend.pid
    echo -e "${GREEN}✓ 前端服务已启动 (PID: $FRONTEND_PID)${NC}"
    echo "  日志文件: logs/frontend.log"
    echo "  访问地址: http://localhost:3001"
fi

cd ..

echo ""
echo "========================================="
echo -e "${GREEN}✅ 所有服务已启动${NC}"
echo "========================================="
echo ""
echo "服务访问地址:"
echo "  前端界面: http://localhost:3001"
echo "  后端API:  http://localhost:8007"
echo "  API文档:  http://localhost:8007/docs"
echo ""
echo "查看日志:"
echo "  tail -f logs/backend.log"
echo "  tail -f logs/celery_worker.log"
echo "  tail -f logs/frontend.log"
echo ""
echo "停止服务:"
echo "  ./stop_dev.sh"
echo "  或: kill \$(cat logs/*.pid)"
echo "========================================="

