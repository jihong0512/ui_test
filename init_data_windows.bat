@echo off
chcp 65001 >nul
echo ==========================================
echo 🚀 数据初始化脚本 (Windows)
echo ==========================================
echo.

REM 检查 Docker 服务是否运行
docker ps >nul 2>&1
if errorlevel 1 (
    echo ❌ Docker 服务未运行，请先启动 Docker Desktop
    pause
    exit /b 1
)

REM 检查后端容器是否存在
docker ps --filter "name=uitest_backend" --format "{{.Names}}" | findstr /C:"uitest_backend" >nul
if errorlevel 1 (
    echo ❌ 后端容器未运行，请先运行 docker_deploy_windows.bat
    pause
    exit /b 1
)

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

curl -f -s http://localhost:8007/docs >nul 2>&1
if not errorlevel 1 (
    echo ✅ 后端服务已启动
    goto :init_data
)

set /a RETRY_COUNT+=1
if %RETRY_COUNT% geq %MAX_RETRIES% (
    echo ❌ 后端服务启动超时（已等待 %MAX_RETRIES% 次）
    echo 请检查后端服务日志: docker compose logs backend
    pause
    exit /b 1
)

echo 等待中... (%RETRY_COUNT%/%MAX_RETRIES%)
timeout /t 2 /nobreak >nul
goto :wait_loop

:init_data
echo.
echo ⏳ 等待数据库初始化完成...
timeout /t 5 /nobreak >nul

REM 检查数据库表是否已创建
echo 📊 检查数据库状态...
docker exec uitest_mysql mysql -uroot -p123456 -e "USE uitest; SHOW TABLES;" >nul 2>&1
if errorlevel 1 (
    echo ⚠️  数据库连接失败，请检查 MySQL 容器状态
    echo 查看日志: docker compose logs mysql
    pause
    exit /b 1
)
echo ✅ 数据库连接正常
echo.

REM 运行 Python 初始化脚本
echo 📦 创建测试数据...
if exist "create_test_data.py" (
    echo 执行 create_test_data.py...
    docker exec -it uitest_backend python create_test_data.py
    if errorlevel 1 (
        echo ⚠️  测试数据创建失败，但系统仍可使用
    ) else (
        echo ✅ 测试数据创建成功
    )
) else (
    echo ⚠️  未找到 create_test_data.py，跳过测试数据创建
    echo 数据库表结构已通过 init_db.sql 自动创建
)

echo.
echo ==========================================
echo ✅ 数据初始化完成
echo ==========================================
echo.
echo 📍 访问地址:
echo   - 前端界面: http://localhost:3009
echo   - 后端API: http://localhost:8007
echo   - API文档: http://localhost:8007/docs
echo   - MinIO控制台: http://localhost:9001
echo.
echo 🔐 默认账号:
echo   - 系统管理员: admin / admin123
echo   - MinIO控制台: minioadmin / minioadmin
echo.
echo 💡 提示:
echo   - 数据库表结构已自动创建
echo   - 默认管理员账号已创建
echo   - 可以登录系统开始使用
echo.
pause

