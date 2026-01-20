# 6个大模型的配置位置说明

## 📍 配置位置总览

所有6个大模型的配置都统一在以下位置：

- **配置文件定义**: `backend/app/core/config.py`
- **环境变量配置**: `backend/.env` (需要创建)
- **配置模板**: `backend/.env.example`

## 🔧 配置映射表

| 序号 | 模型名称 | 模型标识 | 配置文件位置 | 环境变量 |
|------|---------|---------|-------------|---------|
| 1 | Qwen Vision (视觉分析) | qwen-vl-plus | config.py 85-108行 | `QWEN_API_KEY`<br>`QWEN_BASE_URL`<br>`VISION_MODEL` |
| 2 | Qwen OCR (文字识别) | qwen-vl-ocr | config.py 109-112行 | `QWEN_API_KEY` (共用)<br>`QWEN_BASE_URL` (共用)<br>`OCR_MODEL` |
| 3 | DeepSeek (脚本生成) | deepseek-chat | config.py 94-102行 | `DEEPSEEK_API_KEY`<br>`DEEPSEEK_BASE_URL` |
| 4 | Qwen Embedding (向量嵌入) | qwen2.5-vl-embedding | config.py 114-118行 | `QWEN_API_KEY` (共用)<br>`QWEN_BASE_URL` (共用)<br>`EMBEDDING_MODEL` |
| 5 | Qwen Rerank (重排序) | qwen3-rerank | config.py 120-124行 | `QWEN_API_KEY` (共用)<br>`QWEN_BASE_URL` (共用)<br>`RERANK_MODEL` |
| 6 | Midscene (场景执行) | qwen-vl-plus | config.py 126-139行 | `OPENAI_API_KEY`<br>`OPENAI_BASE_URL`<br>`MIDSCENE_MODEL_NAME`<br>`MIDSCENE_USE_QWEN3_VL` |

## 📝 .env 文件配置示例

在 `backend/.env` 文件中配置所有环境变量：

```bash
# ============================================
# 1. Qwen Vision (视觉分析) - qwen-vl-plus
# ============================================
QWEN_API_KEY=sk-your-qwen-api-key-here
QWEN_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
VISION_MODEL=qwen-vl-plus

# ============================================
# 2. Qwen OCR (文字识别) - qwen-vl-ocr
# ============================================
# 注意：与Vision共用QWEN_API_KEY和QWEN_BASE_URL
OCR_MODEL=qwen-vl-ocr

# ============================================
# 3. DeepSeek (脚本生成) - deepseek-chat
# ============================================
DEEPSEEK_API_KEY=sk-your-deepseek-api-key-here
DEEPSEEK_BASE_URL=https://api.deepseek.com/v1

# ============================================
# 4. Qwen Embedding (向量嵌入) - qwen2.5-vl-embedding
# ============================================
# 注意：与Vision共用QWEN_API_KEY和QWEN_BASE_URL
EMBEDDING_MODEL=qwen2.5-vl-embedding

# ============================================
# 5. Qwen Rerank (重排序) - qwen3-rerank
# ============================================
# 注意：与Vision共用QWEN_API_KEY和QWEN_BASE_URL
RERANK_MODEL=qwen3-rerank

# ============================================
# 6. Midscene (场景执行) - qwen-vl-plus
# ============================================
OPENAI_API_KEY=sk-your-openai-compatible-api-key-here
OPENAI_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
MIDSCENE_MODEL_NAME=qwen-vl-plus
MIDSCENE_USE_QWEN3_VL=1
```

## 🔍 配置说明

### 共用配置

以下模型共用 `QWEN_API_KEY` 和 `QWEN_BASE_URL`：
- Qwen Vision (视觉分析)
- Qwen OCR (文字识别)
- Qwen Embedding (向量嵌入)
- Qwen Rerank (重排序)

**因此只需要配置一次 `QWEN_API_KEY` 和 `QWEN_BASE_URL`，这四个模型都能使用。**

### 独立配置

- **DeepSeek**: 需要独立的 `DEEPSEEK_API_KEY` 和 `DEEPSEEK_BASE_URL`
- **Midscene**: 使用 `OPENAI_API_KEY` 和 `OPENAI_BASE_URL`（可以配置为与Qwen相同的值）

## 📂 相关文件位置

### 配置文件定义
- **主配置文件**: `backend/app/core/config.py`
  - 第85-108行: Qwen Vision配置
  - 第109-112行: Qwen OCR配置
  - 第94-102行: DeepSeek配置
  - 第114-118行: Qwen Embedding配置
  - 第120-124行: Qwen Rerank配置
  - 第126-139行: Midscene配置

### 使用配置的代码文件
- `backend/app/utils/ai_models.py` - AI模型客户端
- `backend/app/services/enhanced_ui_analysis.py` - 增强UI分析服务
- `backend/app/utils/embedding_client.py` - Embedding客户端
- `backend/app/utils/rerank_client.py` - Rerank客户端
- `backend/app/services/midscene_service.py` - Midscene服务

### 环境变量文件
- **配置模板**: `backend/.env.example` (已创建，可参考)
- **实际配置**: `backend/.env` (需要创建，不要提交到Git)

## ✅ 配置步骤

1. **复制配置模板**
   ```bash
   cd backend
   cp .env.example .env
   ```

2. **编辑 .env 文件**
   - 填入你的Qwen API密钥
   - 填入你的DeepSeek API密钥（如果使用）
   - 根据需要修改模型名称

3. **重启服务**
   ```bash
   # 重启后端服务
   # 重启Celery worker
   ```

4. **验证配置**
   ```python
   from app.core.config import settings
   
   print(f"Vision Model: {settings.VISION_MODEL}")
   print(f"OCR Model: {settings.OCR_MODEL}")
   print(f"Embedding Model: {settings.EMBEDDING_MODEL}")
   print(f"Rerank Model: {settings.RERANK_MODEL}")
   print(f"Midscene Model: {settings.MIDSCENE_MODEL_NAME}")
   ```

## 🎯 总结

- ✅ 所有6个大模型的配置都统一在 `backend/app/core/config.py` 中定义
- ✅ 所有配置都支持通过 `backend/.env` 文件配置
- ✅ 配置模板已创建在 `backend/.env.example`
- ✅ Qwen系列模型（Vision、OCR、Embedding、Rerank）共用API密钥
- ✅ DeepSeek和Midscene有独立的配置项

