# 项目大模型配置总结

## 📊 大模型统计

项目共使用 **6个大模型**，所有配置都已支持从 `.env` 文件读取。

## 🤖 大模型列表

### 1. Qwen Vision（视觉分析）
- **模型名称**: `qwen-vl-plus`
- **用途**: 分析截图中的UI元素、布局结构、组件识别
- **配置文件**: `backend/app/core/config.py`
- **环境变量**:
  - `QWEN_API_KEY` - API密钥
  - `QWEN_BASE_URL` - API地址
  - `VISION_MODEL` - 模型名称

### 2. Qwen OCR（文字识别）
- **模型名称**: `qwen-vl-ocr`
- **用途**: 从截图中提取文本内容
- **配置文件**: `backend/app/core/config.py`
- **环境变量**:
  - `QWEN_API_KEY` - API密钥（与Vision共用）
  - `QWEN_BASE_URL` - API地址
  - `OCR_MODEL` - 模型名称

### 3. DeepSeek（脚本生成）
- **模型名称**: `deepseek-chat`
- **用途**: 生成自动化测试脚本
- **配置文件**: `backend/app/core/config.py`
- **环境变量**:
  - `DEEPSEEK_API_KEY` - API密钥
  - `DEEPSEEK_BASE_URL` - API地址

### 4. Qwen Embedding（向量嵌入）
- **模型名称**: `qwen2.5-vl-embedding`
- **用途**: 生成截图的向量表示，用于相似度搜索
- **配置文件**: `backend/app/core/config.py`
- **环境变量**:
  - `QWEN_API_KEY` - API密钥（与Vision共用）
  - `QWEN_BASE_URL` - API地址
  - `EMBEDDING_MODEL` - 模型名称

### 5. Qwen Rerank（重排序）
- **模型名称**: `qwen3-rerank`
- **用途**: 对相似截图搜索结果进行重排序
- **配置文件**: `backend/app/core/config.py`
- **环境变量**:
  - `QWEN_API_KEY` - API密钥（与Vision共用）
  - `QWEN_BASE_URL` - API地址
  - `RERANK_MODEL` - 模型名称

### 6. Midscene（场景执行）
- **模型名称**: `qwen-vl-plus`（可通过配置修改）
- **用途**: 执行自动化测试场景
- **配置文件**: `backend/app/core/config.py`
- **环境变量**:
  - `OPENAI_API_KEY` - API密钥
  - `OPENAI_BASE_URL` - API地址
  - `MIDSCENE_MODEL_NAME` - 模型名称
  - `MIDSCENE_USE_QWEN3_VL` - 是否使用Qwen3 VL

## 🔧 配置方式

### 方式1: 使用.env文件（推荐）

1. 复制示例文件：
```bash
cd backend
cp .env.example .env
```

2. 编辑 `.env` 文件，填入你的API密钥：
```bash
# Qwen配置（Vision、OCR、Embedding、Rerank共用）
QWEN_API_KEY=sk-your-qwen-api-key-here
QWEN_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
VISION_MODEL=qwen-vl-plus
OCR_MODEL=qwen-vl-ocr
EMBEDDING_MODEL=qwen2.5-vl-embedding
RERANK_MODEL=qwen3-rerank

# DeepSeek配置
DEEPSEEK_API_KEY=sk-your-deepseek-api-key-here
DEEPSEEK_BASE_URL=https://api.deepseek.com/v1

# Midscene配置
OPENAI_API_KEY=sk-your-api-key-here
OPENAI_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
MIDSCENE_MODEL_NAME=qwen-vl-plus
MIDSCENE_USE_QWEN3_VL=1
```

### 方式2: 系统环境变量

直接在系统环境变量中设置（优先级最高）。

### 方式3: 修改代码默认值（不推荐）

直接修改 `backend/app/core/config.py` 中的默认值。

## ✅ 修复记录

已将所有硬编码的API key修复为从settings读取：

1. ✅ `backend/app/services/enhanced_ui_analysis.py` - `QwenVLPlusOCR` 类
2. ✅ `backend/app/utils/ai_models.py` - `VisionModelClient` 类

所有大模型配置现在都通过 `backend/app/core/config.py` 统一管理，支持从 `.env` 文件读取。

## 📁 相关文件

- **主配置文件**: `backend/app/core/config.py`
- **环境变量示例**: `backend/.env.example`
- **AI模型客户端**: `backend/app/utils/ai_models.py`
- **增强UI分析**: `backend/app/services/enhanced_ui_analysis.py`
- **Embedding客户端**: `backend/app/utils/embedding_client.py`
- **Rerank客户端**: `backend/app/utils/rerank_client.py`

## 🔒 安全建议

1. **不要将 `.env` 文件提交到Git仓库**
   - 确保 `.env` 在 `.gitignore` 中
   - 只提交 `.env.example` 作为模板

2. **生产环境使用环境变量或密钥管理服务**
   - 避免在代码中硬编码API key
   - 使用密钥管理服务（如AWS Secrets Manager、HashiCorp Vault等）

3. **定期轮换API密钥**
   - 定期更换API密钥以提高安全性

## 📝 配置优先级

配置读取优先级（从高到低）：
1. 系统环境变量
2. `.env` 文件
3. `config.py` 中的默认值

