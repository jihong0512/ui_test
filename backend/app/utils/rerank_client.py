"""
重排序客户端
用于对文档进行相关性重排序
"""
import asyncio
import json
from typing import List, Optional, Dict, Any, Tuple
from loguru import logger
import aiohttp

from app.core.config import settings


class RerankClient:
    """重排序客户端，使用阿里云DashScope qwen3-rerank API"""

    def __init__(self):
        """初始化客户端"""
        self.api_key = settings.QWEN_API_KEY
        self.base_url = "https://dashscope.aliyuncs.com/api/v1/services/rerank/text-rerank/text-rerank"
        self.model = settings.RERANK_MODEL  # 使用 qwen3-rerank
    
    async def rerank(
        self,
        query: str,
        documents: List[str],
        top_n: Optional[int] = None,
        instruct: Optional[str] = None
    ) -> List[Tuple[int, float]]:
        """
        对文档进行重排序

        Args:
            query: 查询文本
            documents: 文档列表
            top_n: 返回前N个结果，如果为None则返回全部
            instruct: 可选的重排序指令

        Returns:
            排序后的文档索引和分数列表 [(index, score), ...]
        """
        if not documents or not query:
            return []

        try:
            # 构建请求体
            request_data = {
                "model": self.model,
                "input": {
                    "query": query,
                    "documents": documents
                },
                "parameters": {
                    "return_documents": True,
                    "top_n": top_n if top_n else len(documents)
                }
            }

            # 如果提供了指令，添加到参数中
            if instruct:
                request_data["parameters"]["instruct"] = instruct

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
                        if "output" in result and "results" in result["output"]:
                            results = result["output"]["results"]
                            ranked_results = []

                            for item in results:
                                doc_index = item["index"]
                                relevance_score = item.get("relevance_score", 0.0)
                                ranked_results.append((doc_index, float(relevance_score)))

                            return ranked_results
                        else:
                            logger.warning(f"Unexpected response format: {result}")
                            return await self._rerank_with_embedding(query, documents, top_n)
                    else:
                        error_text = await response.text()
                        logger.warning(f"Rerank API request failed with status {response.status}: {error_text}")
                        return await self._rerank_with_embedding(query, documents, top_n)

        except Exception as e:
            logger.warning(f"Rerank API call failed, falling back to embedding-based rerank: {e}")
            return await self._rerank_with_embedding(query, documents, top_n)
    
    async def _rerank_with_embedding(
        self,
        query: str,
        documents: List[str],
        top_n: Optional[int] = None
    ) -> List[Tuple[int, float]]:
        """
        使用embedding进行重排序（fallback方法）
        
        Args:
            query: 查询文本
            documents: 文档列表
            top_n: 返回前N个结果
            
        Returns:
            排序后的文档索引和分数列表
        """
        try:
            from app.utils.embedding_client import embedding_client
            
            # 生成查询的embedding
            query_embedding = await embedding_client.generate_embedding(query)
            if not query_embedding:
                return []
            
            # 生成所有文档的embedding
            doc_embeddings = []
            for doc in documents:
                embedding = await embedding_client.generate_embedding(doc)
                if embedding:
                    doc_embeddings.append(embedding)
                else:
                    doc_embeddings.append(None)
            
            # 计算相似度分数（余弦相似度）
            scores = []
            for i, doc_emb in enumerate(doc_embeddings):
                if doc_emb:
                    # 计算余弦相似度
                    import numpy as np
                    similarity = np.dot(query_embedding, doc_emb) / (
                        np.linalg.norm(query_embedding) * np.linalg.norm(doc_emb)
                    )
                    scores.append((i, float(similarity)))
                else:
                    scores.append((i, 0.0))
            
            # 按分数降序排序
            scores.sort(key=lambda x: x[1], reverse=True)
            
            # 返回top_n结果
            if top_n:
                return scores[:top_n]
            return scores
            
        except Exception as e:
            logger.error(f"Failed to rerank with embedding: {e}")
            # 如果失败，返回原始顺序
            return [(i, 1.0) for i in range(len(documents))]
    
    async def rerank_documents(
        self,
        query: str,
        documents: List[Dict[str, Any]],
        text_field: str = "text",
        top_n: Optional[int] = None,
        instruct: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        对文档字典列表进行重排序

        Args:
            query: 查询文本
            documents: 文档字典列表，每个文档包含文本字段或data字段
            text_field: 文档中文本字段的名称，如果为"data"则从data字典中提取文本
            top_n: 返回前N个结果
            instruct: 可选的重排序指令

        Returns:
            排序后的文档列表，每个文档包含原始信息和rerank_score
        """
        if not documents:
            return []

        # 提取文本列表
        texts = []
        for doc in documents:
            if text_field == "data" and "data" in doc:
                # 从data字典中提取文本
                data = doc["data"]
                text_parts = []
                if isinstance(data, dict):
                    text_parts.append(f"{data.get('type', '')}")
                    text_parts.append(f"{data.get('text', '')}")
                    text_parts.append(f"{data.get('description', '')}")
                    text_parts.append(f"{data.get('target', '')}")
                text = " ".join(filter(None, text_parts))
                texts.append(text)
            else:
                texts.append(str(doc.get(text_field, "")))

        # 执行rerank
        ranked_indices = await self.rerank(query, texts, top_n, instruct)

        # 构建结果
        result = []
        for idx, score in ranked_indices:
            doc = documents[idx].copy()
            doc["rerank_score"] = score
            doc["rerank_rank"] = len(result) + 1
            result.append(doc)

        return result


# 全局实例
rerank_client = RerankClient()

