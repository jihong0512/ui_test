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
    echo 下载地址: https://www.docker.com/products/docker-desktop/
    pause
    exit /b 1
)

docker compose version >nul 2>&1
if errorlevel 1 (
    echo ❌ Docker Compose 未安装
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
echo    首次构建需要下载基础镜像和安装依赖...
docker compose build
if errorlevel 1 (
    echo ❌ 镜像构建失败，请检查错误信息
    echo 常见问题:
    echo   1. 网络连接问题 - 请配置 Docker 镜像加速
    echo   2. 内存不足 - 请在 Docker Desktop 中增加内存分配
    echo   3. 磁盘空间不足 - 请清理磁盘空间
    pause
    exit /b 1
)
echo ✅ 镜像构建完成
echo.

REM 启动服务
echo [4/6] 启动所有服务...
docker compose up -d
if errorlevel 1 (
    echo ❌ 服务启动失败，请检查错误信息
    pause
    exit /b 1
)
echo ✅ 服务已启动
echo.

REM 等待服务就绪
echo [5/6] 等待服务就绪...
echo ⏳ 等待数据库和服务初始化（约 30 秒）...
timeout /t 30 /nobreak >nul

REM 检查服务状态
echo 检查服务状态...
docker compose ps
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
echo   - 后端健康检查: http://localhost:8007/health
echo   - MinIO控制台: http://localhost:9001
echo   - Neo4j Browser: http://localhost:7474
echo.
echo 🔐 默认账号:
echo   - 系统管理员: admin / admin123
echo   - MinIO控制台: minioadmin / minioadmin
echo   - Neo4j: neo4j / password
echo   - MySQL: root / 123456
echo.
echo 📊 常用命令:
echo   查看日志: docker compose logs -f [service_name]
echo   停止服务: docker compose down
echo   重启服务: docker compose restart
echo   查看状态: docker compose ps
echo.
echo 💡 提示:
echo   - 数据库表结构已自动创建
echo   - 默认管理员账号已创建（admin/admin123）
echo   - 如需初始化测试数据，请运行: init_data_windows.bat
echo.
pause

