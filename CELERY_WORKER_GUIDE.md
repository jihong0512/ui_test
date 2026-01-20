# Celery Worker 启动和管理指南

## 📋 重要说明

**Celery Worker 不会自动启动**。当你启动后端项目（FastAPI服务器）时，Celery Worker 需要**单独手动启动**。

## ❓ 为什么需要单独启动？

- **FastAPI服务器** (`uvicorn app.main:app`) 负责处理HTTP请求
- **Celery Worker** 负责处理异步任务（截图分析、脚本生成、测试执行等）
- 它们是两个独立的进程，需要分别启动

如果只启动FastAPI而没有启动Celery Worker：
- ✅ API接口可以正常访问
- ❌ 异步任务会一直处于 `pending` 状态，无法执行
- ❌ 截图分析、脚本生成等功能无法工作

---

## 🚀 启动方式

### 方式1：一键启动所有服务（推荐）

使用 `start_dev.sh` 脚本，会同时启动：
- 后端服务（FastAPI）
- Celery Worker
- 前端服务

```bash
./start_dev.sh
```

### 方式2：只启动 Celery Worker

#### 后台运行（推荐用于生产环境）

```bash
./start_celery_background.sh
```

**特点**：
- Worker在后台运行
- 日志保存到 `logs/celery_worker.log`
- 即使关闭终端，Worker也会继续运行
- 按 `Ctrl+C` **不会停止** Worker

#### 前台运行（推荐用于调试）

```bash
./start_celery_foreground.sh
```

或者直接运行：

```bash
cd backend
celery -A app.tasks.celery_app worker \
    --loglevel=info \
    --concurrency=4 \
    --queues=execution,generation,analysis,default,crawl
```

**特点**：
- Worker在前台运行
- 日志实时显示在终端
- 方便查看和分析日志
- 按 `Ctrl+C` **会停止** Worker

### 方式3：手动启动

```bash
cd backend
source venv/bin/activate  # 激活虚拟环境（如果使用）
celery -A app.tasks.celery_app worker \
    --loglevel=info \
    --concurrency=4 \
    --queues=execution,generation,analysis,default,crawl
```

---

## ⏹️ 停止 Celery Worker

### 如果Worker在前台运行

直接按 `Ctrl+C` 即可停止。

### 如果Worker在后台运行

#### 方法1：使用PID文件（推荐）

```bash
# 查看PID
cat logs/celery_worker.pid

# 停止Worker
kill $(cat logs/celery_worker.pid)
```

#### 方法2：使用进程名

```bash
pkill -f "celery.*worker.*celery_app"
```

#### 方法3：使用停止脚本（如果有）

```bash
./stop_dev.sh  # 停止所有服务
```

---

## 🔍 检查 Worker 状态

### 检查Worker是否在运行

```bash
# 查看进程
ps aux | grep "celery.*worker.*celery_app" | grep -v grep

# 或者使用Celery命令
cd backend
celery -A app.tasks.celery_app inspect active_queues
```

### 查看Worker日志

```bash
# 后台运行的日志
tail -f logs/celery_worker.log

# 实时查看日志
tail -f logs/celery_worker.log | grep -E "✅|❌|ℹ️|ERROR|WARNING"
```

### 查看活跃的任务

```bash
cd backend
celery -A app.tasks.celery_app inspect active
```

### 查看队列状态

```bash
cd backend
celery -A app.tasks.celery_app inspect reserved
```

---

## ⚠️ 常见问题

### Q1: 后端启动后，Celery Worker会自动启动吗？

**A: 不会**。Celery Worker 需要单独启动。

### Q2: 如果我按了 Ctrl+C，Celery Worker 会停止吗？

**A: 取决于运行方式**：
- **前台运行**：按 `Ctrl+C` 会停止 Worker
- **后台运行**：按 `Ctrl+C` **不会停止** Worker（因为Worker在另一个进程中）

### Q3: 如何确认 Worker 是否在运行？

```bash
# 方法1：查看进程
ps aux | grep "celery.*worker" | grep -v grep

# 方法2：查看日志文件
tail -f logs/celery_worker.log

# 方法3：使用Celery inspect命令
cd backend
celery -A app.tasks.celery_app inspect active_queues
```

### Q4: Worker 启动失败怎么办？

1. 检查Redis是否运行：
   ```bash
   redis-cli ping
   ```

2. 检查Python虚拟环境是否激活：
   ```bash
   cd backend
   source venv/bin/activate  # 或 .venv/bin/activate
   ```

3. 检查依赖是否安装：
   ```bash
   pip list | grep celery
   ```

4. 查看详细错误信息：
   ```bash
   tail -f logs/celery_worker.log
   ```

### Q5: 有多个 Worker 在运行怎么办？

如果发现多个Worker进程，建议：
1. 停止所有Worker：
   ```bash
   pkill -f "celery.*worker.*celery_app"
   ```
2. 重新启动一个Worker：
   ```bash
   ./start_celery_background.sh
   ```

---

## 📝 推荐的工作流程

### 开发环境

1. 启动所有服务：
   ```bash
   ./start_dev.sh
   ```

2. 如果需要查看实时日志，使用前台运行：
   ```bash
   ./start_celery_foreground.sh
   ```

### 生产环境

1. 使用后台运行：
   ```bash
   ./start_celery_background.sh
   ```

2. 使用进程管理工具（如systemd、supervisord）确保Worker自动重启

---

## 🔧 重启 Worker

如果修改了代码，需要重启Worker才能生效：

```bash
# 方法1：使用重启脚本
./restart_celery_worker.sh

# 方法2：手动重启
pkill -f "celery.*worker.*celery_app"
sleep 2
./start_celery_background.sh
```

---

## 📚 相关文件

- `start_celery_background.sh` - 后台启动Worker
- `start_celery_foreground.sh` - 前台启动Worker
- `restart_celery_worker.sh` - 重启Worker
- `start_dev.sh` - 启动所有服务（包括Worker）
- `stop_dev.sh` - 停止所有服务
- `logs/celery_worker.log` - Worker日志文件
- `logs/celery_worker.pid` - Worker进程ID文件

