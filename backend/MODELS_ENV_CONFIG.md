# 6个大模型的.env配置说明

## 📋 配置清单

所有6个大模型的配置都统一在 `backend/.env` 文件中配置。

## 🔧 配置步骤

1. **复制配置文件**
   ```bash
   cd backend
   cp .env.example .env
   ```

2. **编辑.env文件，填入你的API密钥**

3. **重启服务生效**

## 🤖 各模型配置项

### 1. Qwen Vision (视觉分析) - qwen-vl-plus

**配置项**：
```bash
QWEN_API_KEY=sk-your-qwen-api-key-here
QWEN_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
VISION_MODEL=qwen-vl-plus
```

**配置文件位置**：`backend/app/core/config.py` (第85-108行)

### 2. Qwen OCR (文字识别) - qwen-vl-ocr

**配置项**：
```bash
QWEN_API_KEY=sk-your-qwen-api-key-here  # 与Vision共用
QWEN_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1  # 与Vision共用
OCR_MODEL=qwen-vl-ocr
```

**配置文件位置**：`backend/app/core/config.py` (第109-112行)

### 3. DeepSeek (脚本生成) - deepseek-chat

**配置项**：
```bash
DEEPSEEK_API_KEY=sk-your-deepseek-api-key-here
DEEPSEEK_BASE_URL=https://api.deepseek.com/v1
```

**配置文件位置**：`backend/app/core/config.py` (第94-102行)

### 4. Qwen Embedding (向量嵌入) - qwen2.5-vl-embedding

**配置项**：
```bash
QWEN_API_KEY=sk-your-qwen-api-key-here  # 与Vision共用
QWEN_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1  # 与Vision共用
EMBEDDING_MODEL=qwen2.5-vl-embedding
```

**配置文件位置**：`backend/app/core/config.py` (第114-118行)

### 5. Qwen Rerank (重排序) - qwen3-rerank

**配置项**：
```bash
QWEN_API_KEY=sk-your-qwen-api-key-here  # 与Vision共用
QWEN_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1  # 与Vision共用
RERANK_MODEL=qwen3-rerank
```

**配置文件位置**：`backend/app/core/config.py` (第120-124行)

### 6. Midscene (场景执行) - qwen-vl-plus

**配置项**：
```bash
OPENAI_API_KEY=sk-your-openai-compatible-api-key-here
OPENAI_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
MIDSCENE_MODEL_NAME=qwen-vl-plus
MIDSCENE_USE_QWEN3_VL=1
```

**配置文件位置**：`backend/app/core/config.py` (第126-139行)

## 📝 完整的.env配置模板

所有配置项已整理在 `backend/.env.example` 文件中，包含：

- ✅ 6个大模型的所有配置项
- ✅ 数据库、Redis、MinIO、Neo4j等基础设施配置
- ✅ 应用配置

## 🔍 配置项说明

### 共用的配置

以下模型共用 `QWEN_API_KEY` 和 `QWEN_BASE_URL`：
- Qwen Vision
- Qwen OCR
- Qwen Embedding
- Qwen Rerank

只需要配置一次 `QWEN_API_KEY` 和 `QWEN_BASE_URL`，这四个模型都能使用。

### 独立配置

- **DeepSeek**: 需要独立的 `DEEPSEEK_API_KEY`
- **Midscene**: 使用 `OPENAI_API_KEY`（可配置为与Qwen相同）

## ✅ 验证配置

配置完成后，可以通过以下方式验证：

```python
from app.core.config import settings

print(f"Vision Model: {settings.VISION_MODEL}")
print(f"OCR Model: {settings.OCR_MODEL}")
print(f"Embedding Model: {settings.EMBEDDING_MODEL}")
print(f"Rerank Model: {settings.RERANK_MODEL}")
print(f"Midscene Model: {settings.MIDSCENE_MODEL_NAME}")
```

## 📁 相关文件

- **配置定义**: `backend/app/core/config.py`
- **环境变量模板**: `backend/.env.example`
- **实际配置**: `backend/.env` (需要创建，不要提交到Git)

