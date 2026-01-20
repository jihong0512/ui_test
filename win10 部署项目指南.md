# Windows 10 Docker 一键部署指南

本文档详细介绍如何在 Windows 10 系统下使用 Docker 一键部署 UI智能自动化测试平台，并完成数据初始化。

---

## 📋 目录

- [环境准备](#环境准备)
- [快速开始](#快速开始)
- [详细步骤](#详细步骤)
- [验证部署](#验证部署)
- [数据初始化](#数据初始化)
- [常见问题](#常见问题)
- [服务管理](#服务管理)

---

## 🛠️ 环境准备

### 1. 系统要求

- **操作系统**: Windows 10 (64位) 版本 1903 或更高
- **内存**: 至少 8GB RAM（推荐 16GB+）
- **磁盘空间**: 至少 20GB 可用空间
- **CPU**: 支持虚拟化的 CPU（Intel VT-x 或 AMD-V）

### 2. 安装 Docker Desktop for Windows

#### 步骤 1: 下载 Docker Desktop

1. 访问 Docker 官网: https://www.docker.com/products/docker-desktop/
2. 点击 "Download for Windows" 下载安装包
3. 或直接访问: https://desktop.docker.com/win/main/amd64/Docker%20Desktop%20Installer.exe

#### 步骤 2: 安装 Docker Desktop

1. 双击下载的 `Docker Desktop Installer.exe`
2. 按照安装向导完成安装
3. **重要**: 安装过程中勾选 "Use WSL 2 instead of Hyper-V"（推荐）或 "Enable Hyper-V"
4. 安装完成后重启电脑

#### 步骤 3: 启动 Docker Desktop

1. 从开始菜单启动 "Docker Desktop"
2. 等待 Docker 引擎启动（系统托盘图标变为绿色）
3. 首次启动可能需要几分钟时间

#### 步骤 4: 验证 Docker 安装

打开 PowerShell 或 CMD，运行以下命令：

```powershell
# 检查 Docker 版本
docker --version

# 检查 Docker Compose 版本
docker compose version

# 测试 Docker 运行
docker run hello-world
```

如果看到 "Hello from Docker!" 消息，说明安装成功。

### 3. 配置 Docker Desktop

#### 内存和 CPU 配置

1. 右键点击系统托盘中的 Docker 图标
2. 选择 "Settings"（设置）
3. 进入 "Resources"（资源）选项卡
4. 推荐配置：
   - **Memory**: 至少 4GB（推荐 8GB）
   - **CPUs**: 至少 2 核（推荐 4 核）
   - **Disk image size**: 至少 60GB

#### 启用 WSL 2 

1. 在 Docker Desktop 设置中，进入 "General"（常规）
2. 勾选 "Use the WSL 2 based engine"
3. 如果未安装 WSL 2，Docker Desktop 会提示安装

#### 配置镜像加速

1. 在 Docker Desktop 设置中，进入 "Docker Engine"
2. 添加以下配置（使用阿里云镜像加速）：

```json
{
  "registry-mirrors": [
    "https://registry.cn-hangzhou.aliyuncs.com",
    "https://docker.mirrors.ustc.edu.cn"
  ],
  "insecure-registries": [],
  "debug": false,
  "experimental": false
}
```

3. 点击 "Apply & Restart" 应用并重启

---

## 🚀 快速开始

### 一键部署脚本

项目提供了 Windows 批处理脚本，可以一键完成所有部署步骤。

#### 使用一键部署脚本

1. **打开 PowerShell 或 CMD**（以管理员身份运行）

2. **进入项目目录**：
   ```powershell
   cd C:\path\to\uitest
   ```

3. **运行一键部署脚本**：
   ```powershell
   .\docker_deploy_windows.bat
   ```

脚本会自动完成：
- ✅ 检查 Docker 环境
- ✅ 停止旧容器
- ✅ 构建 Docker 镜像
- ✅ 启动所有服务
- ✅ 等待服务就绪
- ✅ 初始化数据库
- ✅ 创建测试数据

---

## 📝 详细步骤

如果不想使用一键脚本，可以按照以下步骤手动部署。

### 步骤 1: 克隆或下载项目

```powershell
# 如果使用 Git
git clone <repository-url>
cd uitest

# 或直接解压项目压缩包到指定目录
```

### 步骤 2: 配置环境变量（可选）

项目已包含默认配置，如需自定义，可以创建 `.env` 文件：

```powershell
# 复制环境变量示例文件（如果存在）
copy .env.example .env

# 使用文本编辑器编辑 .env 文件
notepad .env
```

主要配置项：
- `DATABASE_URL`: MySQL 连接地址（默认已配置）
- `REDIS_URL`: Redis 连接地址（默认已配置）
- `OPENAI_API_KEY`: OpenAI API 密钥（需要配置）
- `DEEPSEEK_API_KEY`: DeepSeek API 密钥（需要配置）

### 步骤 3: 检查 Docker 服务

```powershell
# 确保 Docker Desktop 正在运行
docker ps

# 如果报错，请启动 Docker Desktop
```

### 步骤 4: 停止旧容器（如果存在）

```powershell
docker compose down
```

### 步骤 5: 构建 Docker 镜像

```powershell
# 构建所有镜像（首次部署需要较长时间，约 10-30 分钟）
docker compose build

# 如果需要强制重新构建（不使用缓存）
docker compose build --no-cache
```

**注意**: 首次构建可能需要较长时间，因为需要：
- 下载基础镜像（Python、Node.js 等）
- 安装系统依赖
- 安装 Python 和 Node.js 依赖包

### 步骤 6: 启动所有服务

```powershell
# 启动所有服务（后台运行）
docker compose up -d

# 查看服务状态
docker compose ps
```

### 步骤 7: 查看服务日志

```powershell
# 查看所有服务日志
docker compose logs -f

# 查看特定服务日志
docker compose logs -f backend
docker compose logs -f frontend
docker compose logs -f mysql
```

### 步骤 8: 等待服务启动

等待所有服务启动完成（约 1-2 分钟）：

```powershell
# 检查后端服务是否就绪
curl http://localhost:8007/health

# 或使用浏览器访问
# http://localhost:8007/docs
```

---

## ✅ 验证部署

### 1. 检查容器状态

```powershell
docker compose ps
```

所有服务应该显示为 "Up" 状态：

```
NAME                          STATUS
uitest_backend                Up
uitest_frontend               Up
uitest_mysql                  Up
uitest_redis                  Up
uitest_neo4j                  Up
uitest_minio                  Up
uitest_celery_worker          Up
uitest_celery_beat            Up
```

### 2. 访问服务

打开浏览器，访问以下地址：

| 服务 | 地址 | 说明 |
|------|------|------|
| **前端界面** | http://localhost:3009 | 主应用界面 |
| **后端API文档** | http://localhost:8007/docs | Swagger API 文档 |
| **后端健康检查** | http://localhost:8007/health | 健康检查接口 |
| **MinIO控制台** | http://localhost:9001 | 对象存储管理界面 |
| **Neo4j Browser** | http://localhost:7474 | 图数据库管理界面 |

### 3. 测试数据库连接

```powershell
# 进入 MySQL 容器
docker exec -it uitest_mysql mysql -uroot -p123456

# 在 MySQL 中执行
USE uitest;
SHOW TABLES;
SELECT * FROM users;
```

### 4. 测试 Redis 连接

```powershell
# 进入 Redis 容器
docker exec -it uitest_redis redis-cli

# 在 Redis 中执行
PING
# 应该返回 PONG
```

---

## 📦 数据初始化

### 自动初始化

数据库表结构会在 MySQL 容器首次启动时自动创建（通过 `init_db.sql` 脚本）。

默认会创建：
- ✅ 所有数据表（users, projects, screenshots, elements, test_cases, test_tasks, test_reports）
- ✅ 默认管理员账号：
  - 用户名: `admin`
  - 密码: `admin123`

### 手动初始化（可选）

如果需要创建额外的测试数据，可以运行初始化脚本：

```powershell
# 方法 1: 使用批处理脚本（推荐）
.\init_data_windows.bat

# 方法 2: 手动执行 Python 脚本
docker exec -it uitest_backend python create_test_data.py
```

### 验证数据初始化

1. **访问前端界面**: http://localhost:3009
2. **使用默认账号登录**:
   - 用户名: `admin`
   - 密码: `admin123`
3. **检查数据**: 登录后应该能看到项目列表、测试用例等数据

---

## 🔧 常见问题

### 问题 1: Docker Desktop 启动失败

**症状**: Docker Desktop 无法启动，显示错误信息

**解决方案**:
1. 确保已启用虚拟化（在 BIOS 中启用 Intel VT-x 或 AMD-V）
2. 确保已启用 Hyper-V 或 WSL 2
3. 以管理员身份运行 Docker Desktop
4. 重启电脑后重试

### 问题 2: 端口被占用

**症状**: 启动服务时提示端口已被占用

**解决方案**:
```powershell
# 查看端口占用情况
netstat -ano | findstr :8007
netstat -ano | findstr :3009

# 修改 docker-compose.yml 中的端口映射
# 例如将 8007:8000 改为 8008:8000
```

### 问题 3: 构建镜像失败

**症状**: `docker compose build` 失败

**解决方案**:
1. **网络问题**: 配置 Docker 镜像加速（见环境准备部分）
2. **内存不足**: 增加 Docker Desktop 内存分配
3. **磁盘空间不足**: 清理 Docker 镜像和容器
   ```powershell
   docker system prune -a
   ```
4. **重新构建**: 使用 `--no-cache` 参数
   ```powershell
   docker compose build --no-cache
   ```

### 问题 4: 服务启动失败

**症状**: 容器启动后立即退出

**解决方案**:
1. **查看日志**:
   ```powershell
   docker compose logs [service_name]
   ```
2. **检查环境变量**: 确保所有必需的环境变量已配置
3. **检查依赖**: 确保依赖服务（MySQL、Redis）已启动
4. **重启服务**:
   ```powershell
   docker compose restart [service_name]
   ```

### 问题 5: 数据库连接失败

**症状**: 后端无法连接数据库

**解决方案**:
1. **检查 MySQL 容器状态**:
   ```powershell
   docker compose ps mysql
   ```
2. **查看 MySQL 日志**:
   ```powershell
   docker compose logs mysql
   ```
3. **检查连接字符串**: 确保 `docker-compose.yml` 中的数据库连接配置正确
4. **等待数据库就绪**: MySQL 首次启动需要时间初始化

### 问题 6: 前端无法访问后端 API

**症状**: 前端页面显示 API 请求失败

**解决方案**:
1. **检查后端服务**: 访问 http://localhost:8007/docs
2. **检查 CORS 配置**: 确保后端允许前端域名访问
3. **检查网络**: 确保前端容器能访问后端容器
4. **查看日志**:
   ```powershell
   docker compose logs backend
   docker compose logs frontend
   ```

### 问题 7: Windows 路径问题

**症状**: 卷挂载失败，提示路径不存在

**解决方案**:
1. **使用绝对路径**: 在 `docker-compose.yml` 中使用绝对路径
2. **路径格式**: Windows 路径使用正斜杠 `/` 或双反斜杠 `\\`
3. **共享驱动器**: 在 Docker Desktop 设置中，确保项目所在驱动器已共享

### 问题 8: 内存不足

**症状**: 容器频繁重启，系统卡顿

**解决方案**:
1. **增加 Docker 内存**: 在 Docker Desktop 设置中增加内存分配
2. **减少并发**: 减少 Celery Worker 的并发数
3. **关闭其他应用**: 释放系统内存

---

## 🎮 服务管理

### 启动服务

```powershell
# 启动所有服务
docker compose up -d

# 启动特定服务
docker compose up -d backend frontend
```

### 停止服务

```powershell
# 停止所有服务（保留容器）
docker compose stop

# 停止并删除容器
docker compose down

# 停止并删除容器、卷（会删除数据！）
docker compose down -v
```

### 重启服务

```powershell
# 重启所有服务
docker compose restart

# 重启特定服务
docker compose restart backend
```

### 查看日志

```powershell
# 查看所有服务日志
docker compose logs -f

# 查看特定服务日志
docker compose logs -f backend

# 查看最近 100 行日志
docker compose logs --tail=100 backend
```

### 进入容器

```powershell
# 进入后端容器
docker exec -it uitest_backend bash

# 进入 MySQL 容器
docker exec -it uitest_mysql bash

# 进入前端容器
docker exec -it uitest_frontend sh
```

### 更新代码

```powershell
# 1. 停止服务
docker compose down

# 2. 拉取最新代码（如果使用 Git）
git pull

# 3. 重新构建镜像
docker compose build

# 4. 启动服务
docker compose up -d
```

### 清理资源

```powershell
# 清理未使用的镜像、容器、网络
docker system prune

# 清理所有未使用的资源（包括卷，谨慎使用！）
docker system prune -a --volumes

# 查看磁盘使用情况
docker system df
```

---

## 📊 服务端口说明

| 服务 | 容器端口 | 主机端口 | 说明 |
|------|---------|---------|------|
| MySQL | 3306 | 3312 | 数据库服务 |
| Redis | 6379 | 6385 | 缓存和消息队列 |
| Neo4j Bolt | 7687 | 7687 | 图数据库 Bolt 协议 |
| Neo4j HTTP | 7474 | 7474 | 图数据库 HTTP 协议 |
| MinIO API | 9000 | 9008 | 对象存储 API |
| MinIO Console | 9001 | 9001 | 对象存储控制台 |
| Backend API | 8000 | 8007 | 后端 API 服务 |
| Frontend | 3000 | 3009 | 前端 Web 界面 |

---

## 🔐 默认账号信息

### 系统管理员

- **用户名**: `admin`
- **密码**: `admin123`
- **邮箱**: `admin@uitest.com`

### MinIO 控制台

- **用户名**: `minioadmin`
- **密码**: `minioadmin`

### Neo4j 数据库

- **用户名**: `neo4j`
- **密码**: `password`

### MySQL 数据库

- **用户名**: `root`
- **密码**: `123456`
- **数据库**: `uitest`

**⚠️ 重要**: 生产环境请务必修改这些默认密码！

---

## 📚 下一步

部署完成后，您可以：

1. **访问前端界面**: http://localhost:3009
2. **查看 API 文档**: http://localhost:8007/docs
3. **创建测试项目**: 登录后创建第一个测试项目
4. **上传截图**: 开始使用 AI 分析功能
5. **生成测试脚本**: 体验 AI 自动生成测试脚本
6. **执行测试任务**: 运行自动化测试

---

## 🆘 获取帮助

如果遇到问题：

1. **查看日志**: `docker compose logs -f [service_name]`
2. **检查文档**: 查看项目 README.md 和 ARCHITECTURE.md
3. **重启服务**: `docker compose restart`
4. **重新部署**: 按照本文档重新执行部署步骤

---

## 📝 附录：Windows 批处理脚本

### docker_deploy_windows.bat

创建 `docker_deploy_windows.bat` 文件：

```batch
@echo off
chcp 65001 >nul
echo ==========================================
echo 🐳 Docker 一键部署脚本 (Windows)
echo ==========================================
echo.

REM 检查 Docker
echo [1/6] 检查 Docker 环境...
docker --version >nul 2>&1
if errorlevel 1 (
    echo ❌ Docker 未安装，请先安装 Docker Desktop
    pause
    exit /b 1
)
echo ✅ Docker 环境检查通过
echo.

REM 停止旧容器
echo [2/6] 停止现有容器...
docker compose down
echo ✅ 容器已停止
echo.

REM 构建镜像
echo [3/6] 构建 Docker 镜像...
echo ⏳ 这可能需要 10-30 分钟，请耐心等待...
docker compose build
if errorlevel 1 (
    echo ❌ 镜像构建失败
    pause
    exit /b 1
)
echo ✅ 镜像构建完成
echo.

REM 启动服务
echo [4/6] 启动所有服务...
docker compose up -d
if errorlevel 1 (
    echo ❌ 服务启动失败
    pause
    exit /b 1
)
echo ✅ 服务已启动
echo.

REM 等待服务就绪
echo [5/6] 等待服务就绪...
timeout /t 30 /nobreak >nul
echo ✅ 服务已就绪
echo.

REM 显示服务状态
echo [6/6] 服务状态:
docker compose ps
echo.

echo ==========================================
echo ✅ 部署完成！
echo ==========================================
echo.
echo 📍 访问地址:
echo   - 前端界面: http://localhost:3009
echo   - 后端API文档: http://localhost:8007/docs
echo   - MinIO控制台: http://localhost:9001
echo.
echo 🔐 默认账号:
echo   - 用户名: admin
echo   - 密码: admin123
echo.
echo 📊 查看日志:
echo   docker compose logs -f [service_name]
echo.
echo 🛑 停止服务:
echo   docker compose down
echo.
pause
```

### init_data_windows.bat

创建 `init_data_windows.bat` 文件：

```batch
@echo off
chcp 65001 >nul
echo ==========================================
echo 🚀 数据初始化脚本 (Windows)
echo ==========================================
echo.

REM 等待后端服务启动
echo ⏳ 等待后端服务启动...
set MAX_RETRIES=30
set RETRY_COUNT=0

:wait_loop
curl -f -s http://localhost:8007/health >nul 2>&1
if not errorlevel 1 (
    echo ✅ 后端服务已启动
    goto :init_data
)

set /a RETRY_COUNT+=1
if %RETRY_COUNT% geq %MAX_RETRIES% (
    echo ❌ 后端服务启动超时
    pause
    exit /b 1
)

echo 等待中... (%RETRY_COUNT%/%MAX_RETRIES%)
timeout /t 2 /nobreak >nul
goto :wait_loop

:init_data
echo.
echo ⏳ 等待数据库初始化...
timeout /t 5 /nobreak >nul

REM 运行 Python 初始化脚本
echo 📦 创建测试数据...
if exist "create_test_data.py" (
    docker exec -it uitest_backend python create_test_data.py
) else (
    echo ⚠️  未找到 create_test_data.py，跳过测试数据创建
)

echo.
echo ==========================================
echo ✅ 数据初始化完成
echo ==========================================
echo.
echo 📍 访问地址:
echo   - 前端: http://localhost:3009
echo   - 后端API: http://localhost:8007
echo   - API文档: http://localhost:8007/docs
echo.
echo 🔐 默认账号:
echo   - 用户名: admin
echo   - 密码: admin123
echo.
pause
```
