# UI智能自动化测试平台

基于AI的智能UI自动化测试平台，支持Web、Android、iOS三端自动化测试。

## 技术栈

### 前端
- React 18
- TypeScript
- Ant Design
- Axios

### 后端
- FastAPI
- SQLAlchemy (异步)
- Celery + Redis
- MySQL
- Milvus (向量数据库)
- MinIO (对象存储)

### AI模型
- Qwen-VL-Plus (视觉理解和元素识别)
- DeepSeek (测试脚本生成)
- YOLOv8 (目标检测)
- PaddleOCR (文字识别)

### 自动化测试框架
- **Web**: Playwright + Midscene
- **Android**: Appium + ADB + Midscene
- **iOS**: Appium + WDA + Midscene（脚本生成已集成 midscene-python-ios SDK）
- **测试框架**: Pytest + Allure

## 端口配置

| 服务 | 端口 | 说明 |
|------|------|------|
| MySQL | 3312 | 数据库 |
| Redis | 6385 | 缓存和消息队列 |
| Milvus | 9008 | 向量数据库 |
| MinIO | 9007 | 对象存储 |
| MinIO Console | 9001 | MinIO管理界面 |
| Backend API | 8007 | 后端API服务 |
| Frontend | 3009 | 前端Web界面 |

## 快速开始

### Docker 部署（推荐）

使用 Docker 一键部署所有服务：

```bash
# 一键部署
./docker_deploy.sh

# 或手动部署
docker-compose up -d --build
```

详细部署说明请参考 [DOCKER_DEPLOYMENT.md](./DOCKER_DEPLOYMENT.md)

### 1. 环境准备

确保已安装：
- Docker & Docker Compose
- Node.js 18+
- Python 3.10+

### 2. 配置环境变量

```bash
cp .env.example .env
# 根据需要修改 .env 文件中的配置
```

### 3. 一键启动

```bash
# 启动所有服务
docker-compose up -d

# 查看服务状态
docker-compose ps

# 查看日志
docker-compose logs -f
```

### 4. 访问服务

- 前端界面: http://localhost:3009
- 后端API文档: http://localhost:8007/docs
- MinIO控制台: http://localhost:9001 (minioadmin/minioadmin)

## 功能特性

### 1. Web UI自动化测试 ⭐
- **智能遍历**: AI辅助的智能页面遍历
- **智能登录**: 自动识别登录表单并填写
- **链接优先级**: 智能排序，优先测试重要功能
- **去重机制**: 避免重复访问相同页面
- **全页截图**: 自动保存到MinIO对象存储
- **脚本生成**: 自动生成Playwright测试脚本

### 2. Android UI自动化测试 ⭐
- **智能遍历**: 基于UI层次结构的智能遍历
- **元素过滤**: 自动过滤广告、返回等无效元素
- **优先级排序**: 优先点击功能按钮和导航元素
- **屏幕识别**: 基于Activity和UI特征的屏幕识别
- **自动登录**: 智能识别并填写登录表单
- **脚本生成**: 自动生成Appium测试脚本

### 3. iOS UI自动化测试 🆕
- **WDA集成**: 支持WebDriverAgent自动化
- **设备检测**: 自动检测iOS设备连接
- **智能遍历**: 递归探索iOS应用界面
- **截图分析**: 支持手动上传或自动截图分析
- **脚本生成**: 自动生成WDA测试脚本

### 4. AI智能分析 🤖
- **Qwen-VL-Plus**: 视觉理解和UI元素识别
- **DeepSeek**: 智能生成测试脚本
- **YOLOv8**: 目标检测（已配置）
- **PaddleOCR**: 文字识别（已配置）
- **智能推荐**: AI辅助的测试策略推荐

### 5. 统一执行引擎 🚀
- **统一接口**: 支持Web/Android/iOS三端
- **进度跟踪**: 实时更新任务进度
- **错误处理**: 完善的异常处理机制
- **日志记录**: 详细的执行日志

### 6. 测试用例管理 📝
- **分类管理**: Web/Android/iOS测试用例分类
- **自动生成**: AI自动生成测试用例
- **脚本编辑**: 支持在线编辑测试脚本
- **版本管理**: 测试用例版本控制

### 7. 测试任务调度 ⏰
- **立即执行**: 创建后立即执行
- **定时执行**: 支持定时任务调度
- **任务控制**: 启动、暂停、取消、重试
- **状态管理**: 实时任务状态跟踪
- **Allure报告**: 自动生成测试报告

## 项目结构

```
uitest/
├── backend/                 # 后端服务
│   ├── app/
│   │   ├── api/            # API路由
│   │   ├── core/           # 核心配置
│   │   ├── models/         # 数据模型
│   │   ├── services/       # 业务逻辑
│   │   ├── tasks/          # Celery任务
│   │   └── utils/          # 工具函数
│   ├── tests/              # 测试文件
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/               # 前端应用
│   ├── src/
│   │   ├── components/    # React组件
│   │   ├── pages/         # 页面
│   │   ├── services/      # API服务
│   │   └── utils/         # 工具函数
│   ├── Dockerfile
│   └── package.json
├── docker-compose.yml     # Docker编排
├── .env.example          # 环境变量示例
└── README.md             # 项目文档
```

## 开发指南

### 快速启动（推荐）

使用一键启动脚本启动所有服务（后端、前端、Celery Worker）：

```bash
# 启动所有服务
./start_dev.sh

# 停止所有服务
./stop_dev.sh
```

### 手动启动

#### 1. 后端开发

```bash
cd backend
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8007
```

#### 2. Celery Worker（必需）

**重要**: Celery Worker 需要单独启动，用于处理异步任务（如脚本生成、测试执行等）。

```bash
cd backend
source venv/bin/activate  # Windows: venv\Scripts\activate
celery -A app.tasks.celery_app worker \
    --loglevel=info \
    --concurrency=4 \
    --queues=execution,generation,analysis,default,crawl
```

**注意**: 如果没有启动 Celery Worker，任务会一直处于 `pending` 状态。

#### 3. 前端开发

```bash
cd frontend
npm install
npm run dev  # 或 npm start
```

### 运行测试

```bash
# 后端测试
cd backend
pytest

# 前端测试
cd frontend
npm test
```

## API文档

启动服务后访问: http://localhost:8007/docs

## 许可证

MIT License
