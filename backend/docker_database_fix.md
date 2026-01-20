# Docker 数据库连接问题修复指南

## 问题描述
马来西亚用户通过Docker部署后，后端服务在创建测试任务时出现数据库提交错误：
```
File "/app/app/api/endpoints/test_tasks.py", line 144, in create_test_task await db.commit()
```

## 修复方案

### 1. 立即修复 - 使用修复补丁

将以下文件替换原有的API端点：

```bash
# 备份原文件
cp backend/app/api/endpoints/test_tasks.py backend/app/api/endpoints/test_tasks.py.backup

# 使用修复版本
cp backend/app/api/endpoints/test_tasks_patched.py backend/app/api/endpoints/test_tasks.py
```

### 2. Docker 环境变量配置

确保Docker容器中正确配置数据库连接参数：

```yaml
# docker-compose.yml
version: '3.8'
services:
  backend:
    image: uitest-backend:latest
    environment:
      # 数据库连接 - 使用容器内部网络
      - DATABASE_URL=mysql+aiomysql://root:123456@mysql:3306/uitest?charset=utf8mb4

      # 其他配置
      - REDIS_URL=redis://redis:6379/0
      - DEBUG=false

      # 连接池配置
      - DB_POOL_SIZE=10
      - DB_MAX_OVERFLOW=20
      - DB_POOL_TIMEOUT=30

    depends_on:
      - mysql
      - redis

  mysql:
    image: mysql:8.0
    environment:
      - MYSQL_ROOT_PASSWORD=123456
      - MYSQL_DATABASE=uitest
      - MYSQL_CHARACTER_SET_SERVER=utf8mb4
      - MYSQL_COLLATION_SERVER=utf8mb4_unicode_ci
    ports:
      - "3306:3306"
    volumes:
      - mysql_data:/var/lib/mysql
      - ./mysql.cnf:/etc/mysql/conf.d/mysql.cnf

  redis:
    image: redis:7-alpine
    ports:
      - "6379:6379"
```

### 3. MySQL配置文件优化

创建 `mysql.cnf` 文件：

```ini
[mysqld]
# 字符集配置
character-set-server=utf8mb4
collation-server=utf8mb4_unicode_ci
init-connect='SET NAMES utf8mb4'

# 连接配置
max_connections=200
max_connect_errors=1000
wait_timeout=28800
interactive_timeout=28800

# 缓冲区配置
innodb_buffer_pool_size=256M
key_buffer_size=32M

# 日志配置
log_error=/var/log/mysql/error.log
slow_query_log=1
slow_query_log_file=/var/log/mysql/slow.log
long_query_time=2

[client]
default-character-set=utf8mb4

[mysql]
default-character-set=utf8mb4
```

### 4. 应用配置调整

修改 `app/core/config.py` 中的数据库连接配置：

```python
class Settings(BaseSettings):
    # 数据库配置
    DATABASE_URL: str = Field(
        default="mysql+aiomysql://root:123456@mysql:3306/uitest?charset=utf8mb4",
        description="数据库连接URL"
    )

    # 数据库连接池配置
    DB_POOL_SIZE: int = Field(default=10, description="数据库连接池大小")
    DB_MAX_OVERFLOW: int = Field(default=20, description="最大溢出连接数")
    DB_POOL_TIMEOUT: int = Field(default=30, description="连接池超时时间")
```

### 5. 数据库会话管理优化

修改 `app/core/database.py`：

```python
# 创建异步引擎
engine = create_async_engine(
    settings.DATABASE_URL,
    echo=settings.DEBUG,
    pool_pre_ping=True,
    pool_size=settings.DB_POOL_SIZE,
    max_overflow=settings.DB_MAX_OVERFLOW,
    pool_recycle=3600,
    pool_timeout=settings.DB_POOL_TIMEOUT,
    # aiomysql 连接参数
    connect_args={
        "connect_timeout": 10,
        "autocommit": False,
        "charset": "utf8mb4",
        "use_unicode": True,
    },
)
```

### 6. 部署命令

```bash
# 构建并启动服务
docker-compose down
docker-compose build --no-cache
docker-compose up -d

# 查看日志
docker-compose logs -f backend

# 检查数据库连接
docker-compose exec backend python -c "
from app.core.database import engine
async def test():
    async with engine.begin() as conn:
        print('数据库连接成功')
import asyncio
asyncio.run(test())
"
```

### 7. 故障排除步骤

1. **检查网络连接**
   ```bash
   docker-compose exec backend ping mysql
   docker-compose exec backend ping redis
   ```

2. **检查数据库状态**
   ```bash
   docker-compose exec mysql mysql -uroot -p123456 -e "SHOW DATABASES;"
   ```

3. **检查字符集**
   ```bash
   docker-compose exec mysql mysql -uroot -p123456 -e "
   SHOW VARIABLES LIKE 'character_set%';
   SHOW VARIABLES LIKE 'collation%';
   "
   ```

4. **查看应用日志**
   ```bash
   docker-compose logs backend | grep -i error
   docker-compose logs backend | grep -i database
   ```

### 8. 常见问题解决

**问题1：连接超时**
- 增加连接超时时间
- 检查防火墙设置
- 确保容器间网络互通

**问题2：字符编码错误**
- 确保所有组件使用utf8mb4
- 检查MySQL配置文件
- 验证数据库名称和表字符集

**问题3：权限错误**
- 确保MySQL用户有足够权限
- 检查数据库和表是否正确创建
- 验证表结构完整性

### 9. 监控建议

1. **添加健康检查端点**
2. **监控数据库连接池状态**
3. **记录慢查询日志**
4. **设置错误报警**

这些修复应该能解决马来西亚用户遇到的数据库提交错误问题。