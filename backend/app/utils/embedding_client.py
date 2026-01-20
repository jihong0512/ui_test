"""
向量嵌入客户端 - 支持阿里云DashScope text-embedding-v4 和 qwen2.5-vl-embedding
"""
import asyncio
import json
from typing import List, Optional, Dict, Any
from loguru import logger
import aiohttp

from app.core.config import settings


class EmbeddingClient:
    """阿里云DashScope嵌入生成客户端"""

    def __init__(self):
        """初始化客户端"""
        self.api_key = settings.QWEN_API_KEY
        self.base_url = "https://dashscope.aliyuncs.com/api/v1/services/embeddings/text-embedding/text-embedding"
        self.multimodal_base_url = "https://dashscope.aliyuncs.com/api/v1/services/embeddings/multimodal-embedding/multimodal-embedding"
        self.model = settings.EMBEDDING_MODEL  # 默认使用 text-embedding-v4

    async def generate_embedding(self, text: str, model: Optional[str] = None) -> Optional[List[float]]:
        """
        生成文本嵌入向量 (支持 text-embedding-v4)

        Args:
            text: 输入文本
            model: 可选模型名称，如果不使用则使用默认模型

        Returns:
            嵌入向量
        """
        content = (text or "").strip()
        if not content:
            return None

        # 使用指定的模型或默认模型
        embedding_model = model or self.model

        try:
            # 构建请求体
            request_data = {
                "model": embedding_model,
                "input": {
                    "texts": [content]
                }
            }

            # 发送HTTP请求
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }

            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=60.0)) as session:
                async with session.post(self.base_url, headers=headers, json=request_data) as response:
                    if response.status == 200:
                        result = await response.json()

                        # 解析响应
                        if "output" in result and "embeddings" in result["output"]:
                            embeddings = result["output"]["embeddings"]
                            if embeddings and len(embeddings) > 0:
                                embedding = embeddings[0]["embedding"]
                                logger.debug(f"Text embedding generated with dimension {len(embedding)}")
                                return embedding
                        else:
                            logger.warning(f"Unexpected response format: {result}")
                            return None
                    else:
                        error_text = await response.text()
                        logger.error(f"Embedding API request failed with status {response.status}: {error_text}")
                        return None

        except Exception as e:
            logger.error(f"Failed to generate text embedding: {e}")
            return None

    async def generate_multimodal_embedding(self, text: str, images: Optional[List[str]] = None) -> Optional[List[float]]:
        """
        生成多模态嵌入向量 (支持 qwen2.5-vl-embedding)

        Args:
            text: 输入文本
            images: 可选的图片URL列表

        Returns:
            嵌入向量
        """
        content = (text or "").strip()
        if not content:
            return None

        try:
            # 构建输入 - 根据阿里云文档格式
            input_data = {"text": content}

            # 如果有图片，添加到输入中
            if images:
                input_data["images"] = images

            # 构建请求体 - 修正API格式
            request_data = {
                "model": "qwen2.5-vl-embedding",
                "input": input_data
            }

            # 发送HTTP请求
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }

            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=60.0)) as session:
                async with session.post(self.multimodal_base_url, headers=headers, json=request_data) as response:
                    if response.status == 200:
                        result = await response.json()

                        # 解析响应
                        if "output" in result and "embeddings" in result["output"]:
                            embeddings = result["output"]["embeddings"]
                            if embeddings and len(embeddings) > 0:
                                embedding = embeddings[0]["embedding"]
                                logger.debug(f"Multimodal embedding generated with dimension {len(embedding)}")
                                return embedding
                        else:
                            logger.warning(f"Unexpected response format: {result}")
                            return None
                    else:
                        error_text = await response.text()
                        logger.error(f"Multimodal embedding API request failed with status {response.status}: {error_text}")
                        return None

        except Exception as e:
            logger.error(f"Failed to generate multimodal embedding: {e}")
            return None

    async def generate_batch_embeddings(self, texts: List[str], model: Optional[str] = None) -> List[Optional[List[float]]]:
        """
        批量生成文本嵌入向量

        Args:
            texts: 输入文本列表
            model: 可选模型名称

        Returns:
            嵌入向量列表
        """
        if not texts:
            return []

        # 使用指定的模型或默认模型
        embedding_model = model or self.model

        try:
            # 构建请求体
            request_data = {
                "model": embedding_model,
                "input": {
                    "texts": texts
                }
            }

            # 发送HTTP请求
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }

            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=60.0)) as session:
                async with session.post(self.base_url, headers=headers, json=request_data) as response:
                    if response.status == 200:
                        result = await response.json()

                        # 解析响应
                        if "output" in result and "embeddings" in result["output"]:
                            embeddings = result["output"]["embeddings"]
                            return [emb["embedding"] for emb in embeddings]
                        else:
                            logger.warning(f"Unexpected response format: {result}")
                            return [None] * len(texts)
                    else:
                        error_text = await response.text()
                        logger.error(f"Batch embedding API request failed with status {response.status}: {error_text}")
                        return [None] * len(texts)

        except Exception as e:
            logger.error(f"Failed to generate batch embeddings: {e}")
            return [None] * len(texts)


# 全局实例
embedding_client = EmbeddingClient()
