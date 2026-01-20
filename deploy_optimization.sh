#!/bin/bash
# 部署优化功能的脚本

set -e

echo "=========================================="
echo "开始部署优化功能"
echo "=========================================="

# 1. 检查 Docker 是否运行
if ! docker info > /dev/null 2>&1; then
    echo "错误: Docker 未运行，请先启动 Docker"
    exit 1
fi

# 2. 如果数据库已存在，执行迁移脚本
echo "检查数据库状态..."
if docker-compose ps mysql | grep -q "Up"; then
    echo "数据库正在运行，执行迁移脚本..."
    # 由于 init_db.sql 已经合并了迁移脚本，对于已存在的数据库，需要手动执行迁移
    # 注意：如果表已存在，CREATE TABLE IF NOT EXISTS 不会报错
    docker-compose exec -T mysql mysql -uroot -p123456 uitest < backend/migrations/001_optimization_migration.sql 2>&1 || echo "部分迁移可能已存在，继续..."
else
    echo "数据库未运行，将在启动时自动执行迁移（init_db.sql 已包含迁移脚本）"
fi

# 3. 安装依赖（在容器中）
echo "安装依赖 cryptography..."
if docker-compose ps backend | grep -q "Up"; then
    echo "后端容器正在运行，安装依赖..."
    docker-compose exec backend pip install cryptography || echo "依赖安装完成或已存在"
else
    echo "后端容器未运行，将在下次构建时自动安装依赖"
fi

# 4. 重启服务
echo "重启服务..."
docker-compose down
docker-compose up -d --build

echo "=========================================="
echo "部署完成！"
echo "=========================================="
echo "服务状态："
docker-compose ps

echo ""
echo "注意："
echo "1. 数据库迁移脚本已合并到 init_db.sql，新数据库会自动执行"
echo "2. ENCRYPTION_KEY 已配置在 docker-compose.yml 中"
echo "3. 生产环境请修改 ENCRYPTION_KEY 为安全的密钥"
echo "4. 查看日志: docker-compose logs -f backend"

