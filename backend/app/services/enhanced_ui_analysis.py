"""
增强的UI分析流程服务
实现：截图 → OCR识别 → 多模态分析 → 存储到Redis/Neo4j
"""
import json
import hashlib
import base64
import asyncio
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta
from loguru import logger
from openai import OpenAI

import redis.asyncio as redis
from app.core.config import settings
from app.utils.ai_models import (
    gemini_vision_client,
    gpt4_vision_client
)
from app.utils.log_highlight import (
    log_ai_agent_output,
    log_info_highlight
)

# 创建 qwen-vl-ocr 客户端
class QwenVLPlusOCR:
    def __init__(self):
        """初始化 qwen-vl-ocr 客户端"""
        self.client = OpenAI(
            api_key=settings.QWEN_API_KEY,
            base_url=settings.QWEN_BASE_URL,
            timeout=180.0
        )
        self.model = settings.OCR_MODEL

    def extract_text(self, image_path: str) -> Dict[str, Any]:
        """提取图片中的文字"""
        try:
            import base64
            with open(image_path, "rb") as f:
                image_data = base64.b64encode(f.read()).decode("utf-8")

            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "image_url",
                                "image_url": {
                                    "url": f"data:image/png;base64,{image_data}"
                                }
                            },
                            {
                                "type": "text",
                                "text": "请识别图片中的所有文字内容，包括按钮文字、输入框标签、标题、说明文字等。请返回完整的文字内容，保持原文格式。"
                            }
                        ]
                    }
                ],
                max_tokens=4000,
                temperature=0.1
            )

            text_content = response.choices[0].message.content.strip()

            return {
                "success": True,
                "full_text": text_content,
                "error": None,
                "timestamp": datetime.utcnow().isoformat()
            }

        except Exception as e:
            logger.error(f"qwen-vl-ocr extraction failed: {e}")
            return {
                "success": False,
                "full_text": "",
                "error": str(e),
                "timestamp": datetime.utcnow().isoformat()
            }

# 创建全局实例
qwen_vl_ocr_client = QwenVLPlusOCR()
from app.utils.graph_store import graph_store
from app.utils.embedding_client import embedding_client
from app.utils.rerank_client import rerank_client
from app.utils.chromadb_vector_store import chromadb_vector_store


class EnhancedUIAnalysisService:
    """增强的UI分析服务"""
    
    def __init__(self):
        """初始化服务"""
        self.redis_client = None
        self.redis_ttl = 30 * 24 * 3600  # 30天过期
    
    async def init_redis(self):
        """初始化Redis连接"""
        if not self.redis_client:
            try:
                self.redis_client = await redis.from_url(
                    settings.REDIS_URL,
                    encoding="utf-8",
                    decode_responses=True
                )
                logger.info("Redis connection initialized for UI analysis")
            except Exception as e:
                logger.error(f"Failed to connect to Redis: {e}")
                self.redis_client = None
    
    async def close_redis(self):
        """关闭Redis连接"""
        if self.redis_client:
            try:
                await self.redis_client.close()
            except Exception as e:
                logger.error(f"Error closing Redis connection: {e}")
    
    def _generate_cache_key(self, screenshot_path: str, analysis_type: str) -> str:
        """生成缓存键"""
        # 使用文件路径和类型生成唯一键
        key_str = f"{screenshot_path}:{analysis_type}"
        key_hash = hashlib.md5(key_str.encode()).hexdigest()
        return f"ui_analysis:{analysis_type}:{key_hash}"
    
    async def _get_from_cache(self, cache_key: str) -> Optional[Dict[str, Any]]:
        """从Redis缓存获取数据"""
        if not self.redis_client:
            await self.init_redis()
        
        if not self.redis_client:
            return None
        
        try:
            cached_data = await self.redis_client.get(cache_key)
            if cached_data:
                return json.loads(cached_data)
        except Exception as e:
            logger.warning(f"Failed to get from Redis cache: {e}")
        
        return None
    
    async def _save_to_cache(self, cache_key: str, data: Dict[str, Any]):
        """保存数据到Redis缓存"""
        if not self.redis_client:
            await self.init_redis()
        
        if not self.redis_client:
            return
        
        try:
            await self.redis_client.setex(
                cache_key,
                self.redis_ttl,
                json.dumps(data, ensure_ascii=False)
            )
            logger.info(f"Saved analysis result to Redis: {cache_key}")
        except Exception as e:
            logger.error(f"Failed to save to Redis cache: {e}")
    
    async def analyze_screenshot_collection(
        self,
        screenshot_paths: List[str],
        platform: str = "web",
        vision_model: str = "settings.VISION_MODEL",
        use_cache: bool = True
    ) -> Dict[str, Any]:
        """
        分析截图集合
        
        Args:
            screenshot_paths: 截图路径列表
            platform: 平台类型 (web, android, ios)
            vision_model: 视觉模型名称 (settings.VISION_MODEL 或 gemini-2.0-flash)
            use_cache: 是否使用缓存
            
        Returns:
            分析结果字典
        """
        await self.init_redis()
        
        results = []
        all_components = []
        all_interactions = []
        
        # 选择视觉模型
        vision_client = gemini_vision_client if vision_model == "gemini-2.0-flash" else gpt4_vision_client
        
        for screenshot_path in screenshot_paths:
            try:
                # 1. OCR识别（使用 qwen-vl-plus 同时进行OCR和视觉分析）
                ocr_cache_key = self._generate_cache_key(screenshot_path, "ocr")
                ocr_result = None

                if use_cache:
                    ocr_result = await self._get_from_cache(ocr_cache_key)

                if not ocr_result:
                    logger.info(f"Performing OCR on: {screenshot_path} using qwen-vl-ocr")

                    # 使用 qwen-vl-ocr 进行OCR识别
                    try:
                        ocr_text = qwen_vl_ocr_client.extract_text(screenshot_path)

                        if not ocr_text.get("success"):
                            raise Exception(f"OCR extraction failed: {ocr_text.get('error', 'Unknown error')}")

                        # 构建 OCR结果格式
                        ocr_result = {
                            "success": True,
                            "full_text": ocr_text.get("full_text", ""),
                            "error": None,
                            "timestamp": datetime.utcnow().isoformat()
                        }

                        text_length = len(ocr_result['full_text'])
                        logger.info(f"OCR extracted {text_length} characters from {screenshot_path}")
                        log_ai_agent_output("OCR (qwen-vl-ocr)", f"提取了 {text_length} 个字符", success=True)

                        if use_cache and ocr_result.get("success"):
                            await self._save_to_cache(ocr_cache_key, ocr_result)

                    except Exception as e:
                        log_ai_agent_output("OCR (qwen-vl-ocr)", str(e), success=False)
                        logger.error(f"OCR analysis failed for {screenshot_path}: {e}")
                        ocr_result = {
                            "success": False,
                            "full_text": "",
                            "error": str(e),
                            "timestamp": datetime.utcnow().isoformat()
                        }
                else:
                    logger.info(f"Using cached OCR result for: {screenshot_path}")
                
                # 2. 生成OCR结果的embedding
                ocr_embedding = None
                ocr_text = ""
                if ocr_result.get("success") and ocr_result.get("full_text"):
                    ocr_text = ocr_result.get("full_text", "")
                    try:
                        ocr_embedding = await embedding_client.generate_embedding(ocr_text)
                        logger.info(f"Generated OCR embedding for: {screenshot_path}")
                    except Exception as e:
                        logger.warning(f"Failed to generate OCR embedding: {e}")
                
                # 3. 多模态视觉分析（布局分析、组件识别、交互判断）
                vision_cache_key = self._generate_cache_key(screenshot_path, f"vision_{vision_model}")
                vision_result = None
                
                if use_cache:
                    vision_result = await self._get_from_cache(vision_cache_key)
                
                if not vision_result:
                    logger.info(f"Performing vision analysis on: {screenshot_path}")
                    vision_result = vision_client.analyze_layout(screenshot_path, platform)
                    if vision_result.get("success"):
                        components_count = len(vision_result.get("components", []))
                        log_ai_agent_output(f"Vision Analysis ({vision_model})", f"识别了 {components_count} 个UI组件", success=True)
                        if use_cache:
                            await self._save_to_cache(vision_cache_key, vision_result)
                    else:
                        error_msg = vision_result.get("error", "Unknown error")
                        log_ai_agent_output(f"Vision Analysis ({vision_model})", error_msg, success=False)
                else:
                    logger.info(f"Using cached vision result for: {screenshot_path}")
                
                # 4. 生成Vision结果的embedding和rerank
                vision_embedding = None
                vision_reranked = None
                if vision_result.get("success"):
                    try:
                        # 构建Vision结果的文本表示
                        vision_text_parts = []
                        
                        # 添加布局结构信息
                        layout = vision_result.get("layout_structure", {})
                        if layout:
                            vision_text_parts.append(f"布局类型: {layout.get('page_type', 'unknown')}")
                            vision_text_parts.append(f"布局描述: {layout.get('description', '')}")
                        
                        # 添加组件信息
                        components = vision_result.get("components", [])
                        for comp in components[:10]:  # 限制组件数量
                            comp_text = f"组件类型: {comp.get('type', 'unknown')}, "
                            comp_text += f"文本: {comp.get('text', '')}, "
                            comp_text += f"描述: {comp.get('description', '')}"
                            vision_text_parts.append(comp_text)
                        
                        # 添加交互信息
                        interactions = vision_result.get("interactions", [])
                        for inter in interactions[:5]:  # 限制交互数量
                            inter_text = f"交互类型: {inter.get('type', 'unknown')}, "
                            inter_text += f"目标: {inter.get('target', '')}, "
                            inter_text += f"描述: {inter.get('description', '')}"
                            vision_text_parts.append(inter_text)
                        
                        vision_text = "\n".join(vision_text_parts)
                        
                        # 生成Vision结果的embedding
                        if vision_text:
                            vision_embedding = await embedding_client.generate_embedding(vision_text)
                            logger.info(f"Generated Vision embedding for: {screenshot_path}")
                            
                            # 对组件和交互进行rerank（使用OCR文本作为query）
                            if ocr_text and components:
                                query_text = f"{ocr_text[:200]} {layout.get('description', '')[:100]}"
                                
                                # 构建文档列表（组件和交互）
                                documents = []
                                doc_metadata = []
                                
                                for comp in components:
                                    comp_doc = f"组件: {comp.get('type', '')} - {comp.get('text', '')} - {comp.get('description', '')}"
                                    documents.append(comp_doc)
                                    doc_metadata.append({"type": "component", "data": comp})
                                
                                for inter in interactions:
                                    inter_doc = f"交互: {inter.get('type', '')} - {inter.get('target', '')} - {inter.get('description', '')}"
                                    documents.append(inter_doc)
                                    doc_metadata.append({"type": "interaction", "data": inter})
                                
                                # 执行rerank
                                if documents:
                                    try:
                                        reranked_docs = await rerank_client.rerank_documents(
                                            query=query_text,
                                            documents=doc_metadata,
                                            text_field="data",
                                            top_n=min(20, len(documents))  # 返回前20个
                                        )
                                        vision_reranked = {
                                            "components": [d["data"] for d in reranked_docs if d.get("type") == "component"],
                                            "interactions": [d["data"] for d in reranked_docs if d.get("type") == "interaction"],
                                            "rerank_scores": {d["data"].get("id", i): d.get("rerank_score", 0.0) 
                                                            for i, d in enumerate(reranked_docs)}
                                        }
                                        logger.info(f"Completed rerank for: {screenshot_path}, top {len(reranked_docs)} items")
                                    except Exception as e:
                                        logger.warning(f"Failed to rerank vision results: {e}")
                                        vision_reranked = None
                        
                    except Exception as e:
                        logger.warning(f"Failed to generate Vision embedding/rerank: {e}")
                
                # 5. 合并结果
                screenshot_analysis = {
                    "screenshot_path": screenshot_path,
                    "platform": platform,
                    "ocr_result": ocr_result,
                    "ocr_embedding": ocr_embedding,
                    "vision_result": vision_result,
                    "vision_embedding": vision_embedding,
                    "vision_reranked": vision_reranked,
                    "analysis_timestamp": datetime.utcnow().isoformat()
                }
                
                results.append(screenshot_analysis)
                
                # 收集所有组件和交互
                if vision_result.get("success"):
                    components = vision_result.get("components", [])
                    interactions = vision_result.get("interactions", [])
                    all_components.extend(components)
                    all_interactions.extend(interactions)
                
            except Exception as e:
                logger.error(f"Error analyzing screenshot {screenshot_path}: {e}")
                results.append({
                    "screenshot_path": screenshot_path,
                    "error": str(e),
                    "analysis_timestamp": datetime.utcnow().isoformat()
                })
        
        # 5. 存储到Redis（完整分析结果，包含embedding和rerank结果）
        redis_key = f"ui_analysis:collection:{hashlib.md5(str(screenshot_paths).encode()).hexdigest()}"
        collection_data = {
            "success": True,
            "screenshot_paths": screenshot_paths,
            "platform": platform,
            "vision_model": vision_model,
            "results": results,
            "summary": {
                "total_screenshots": len(screenshot_paths),
                "total_components": len(all_components),
                "total_interactions": len(all_interactions),
                "analysis_timestamp": datetime.utcnow().isoformat()
            }
        }
        
        if self.redis_client:
            try:
                await self._save_to_cache(redis_key, collection_data)
                logger.info(f"Saved collection data to Redis: {redis_key}")
                
                # 单独存储每个截图的embedding和rerank结果到Redis
                for result in results:
                    if result.get("error"):
                        continue
                    
                    screenshot_path = result.get("screenshot_path")
                    screenshot_id = hashlib.md5(screenshot_path.encode()).hexdigest()
                    
                    # 存储embedding和rerank结果
                    embedding_key = f"ui_embedding:{screenshot_id}"
                    embedding_data = {
                        "screenshot_path": screenshot_path,
                        "ocr_embedding": result.get("ocr_embedding"),
                        "vision_embedding": result.get("vision_embedding"),
                        "vision_reranked": result.get("vision_reranked"),
                        "timestamp": datetime.utcnow().isoformat()
                    }
                    await self._save_to_cache(embedding_key, embedding_data)
                    
            except Exception as e:
                logger.error(f"Failed to save collection to Redis: {e}")
        
        # 6. 存储到Neo4j（图关系，包含embedding和rerank信息）
        try:
            await self._store_to_neo4j(results, platform)
        except Exception as e:
            logger.error(f"Failed to store to Neo4j: {e}")
        
        return {
            "success": True,
            "results": results,
            "summary": collection_data["summary"],
            "redis_key": redis_key
        }
    
    async def _store_to_neo4j(
        self,
        analysis_results: List[Dict[str, Any]],
        platform: str
    ):
        """将分析结果存储到Neo4j"""
        try:
            for result in analysis_results:
                screenshot_path = result.get("screenshot_path")
                if not screenshot_path or result.get("error"):
                    continue
                
                # 生成screenshot_id（使用路径hash）
                screenshot_id = hashlib.md5(screenshot_path.encode()).hexdigest()
                
                # 存储屏幕节点（包含embedding和rerank信息）
                screen_node_data = {
                    "screenshot_id": screenshot_id,
                    "project_id": 0,  # 可以从参数传入
                    "platform": platform,
                    "page_title": result.get("vision_result", {}).get("layout_structure", {}).get("page_type", "unknown"),
                    "minio_path": screenshot_path,
                    "local_path": screenshot_path
                }
                
                # 添加embedding和rerank信息（作为JSON字符串存储）
                if result.get("ocr_embedding"):
                    screen_node_data["has_ocr_embedding"] = True
                if result.get("vision_embedding"):
                    screen_node_data["has_vision_embedding"] = True
                if result.get("vision_reranked"):
                    screen_node_data["has_reranked"] = True
                    # 存储rerank的top组件和交互数量
                    reranked = result.get("vision_reranked", {})
                    screen_node_data["reranked_components_count"] = len(reranked.get("components", []))
                    screen_node_data["reranked_interactions_count"] = len(reranked.get("interactions", []))
                
                await graph_store.upsert_screen_node(screen_node_data)
                
                # 存储组件关系
                vision_result = result.get("vision_result", {})
                components = vision_result.get("components", [])
                
                # 为每个组件创建节点和关系
                for component in components:
                    component_id = component.get("id") or hashlib.md5(
                        f"{screenshot_id}:{component.get('type')}:{component.get('text', '')}".encode()
                    ).hexdigest()
                    
                    # 这里可以扩展为创建Component节点和关系
                    # 目前先存储基本信息到screen节点的属性中
                
                logger.info(f"Stored analysis result to Neo4j for: {screenshot_path}")
                
        except Exception as e:
            logger.error(f"Error storing to Neo4j: {e}")
            raise
    
    async def get_analysis_from_cache(
        self,
        screenshot_paths: List[str],
        vision_model: str = "settings.VISION_MODEL"
    ) -> Optional[Dict[str, Any]]:
        """从缓存获取分析结果"""
        await self.init_redis()
        
        redis_key = f"ui_analysis:collection:{hashlib.md5(str(screenshot_paths).encode()).hexdigest()}"
        
        if self.redis_client:
            try:
                cached_data = await self._get_from_cache(redis_key)
                if cached_data:
                    logger.info(f"Retrieved analysis from cache: {redis_key}")
                    return cached_data
            except Exception as e:
                logger.warning(f"Failed to get from cache: {e}")
        
        return None
    
    async def get_analysis_from_neo4j(
        self,
        screenshot_id: str
    ) -> Optional[Dict[str, Any]]:
        """从Neo4j获取分析结果"""
        try:
            return await graph_store.get_screen_node(screenshot_id)
        except Exception as e:
            logger.error(f"Error getting from Neo4j: {e}")
            return None
    
    async def find_similar_screenshot_analysis(
        self,
        screenshot_path: str,
        platform: str,
        project_id: Optional[int] = None,
        similarity_threshold: float = 0.85,
        top_k: int = 5
    ) -> Optional[Dict[str, Any]]:
        """
        通过ChromaDB查找相似截图，并返回其分析结果
        
        Args:
            screenshot_path: 当前截图路径
            platform: 平台类型
            project_id: 项目ID（可选，用于过滤）
            similarity_threshold: 相似度阈值（0-1），默认0.85
            top_k: 返回最相似的k个结果
            
        Returns:
            如果找到相似截图，返回其分析结果；否则返回None
        """
        try:
            # 1. 生成当前截图的embedding（使用OCR文本）
            # 先尝试快速OCR获取文本
            ocr_cache_key = self._generate_cache_key(screenshot_path, "ocr")
            ocr_result = await self._get_from_cache(ocr_cache_key)
            
            if not ocr_result:
                # 如果缓存中没有，先做一次快速OCR
                logger.info(f"Performing quick OCR for similarity search: {screenshot_path}")
                ocr_result = qwen_vl_ocr_client.extract_text(screenshot_path)
                if ocr_result.get("success"):
                    await self._save_to_cache(ocr_cache_key, ocr_result)
            
            if not ocr_result or not ocr_result.get("success"):
                logger.warning(f"Failed to get OCR result for similarity search: {screenshot_path}")
                return None
            
            ocr_text = ocr_result.get("full_text", "")
            if not ocr_text:
                logger.warning(f"No OCR text found for similarity search: {screenshot_path}")
                return None
            
            # 2. 生成embedding
            try:
                query_embedding = await embedding_client.generate_embedding(ocr_text)
                if not query_embedding:
                    logger.warning(f"Failed to generate embedding for similarity search: {screenshot_path}")
                    return None
            except Exception as e:
                logger.warning(f"Error generating embedding for similarity search: {e}")
                return None
            
            # 3. 在ChromaDB中搜索相似截图
            filter_dict = {"platform": platform}
            if project_id:
                filter_dict["project_id"] = project_id
            
            similar_results = await chromadb_vector_store.search_similar(
                query_embedding=query_embedding,
                top_k=top_k,
                filter_dict=filter_dict if filter_dict else None
            )
            
            if not similar_results:
                logger.info(f"No similar screenshots found in ChromaDB for: {screenshot_path}")
                return None
            
            # 4. 检查相似度（ChromaDB返回的是distance，需要转换为相似度）
            # ChromaDB使用余弦距离，相似度 = 1 - distance
            best_match = None
            best_similarity = 0.0
            
            for result in similar_results:
                distance = result.get("distance", 1.0)
                # 余弦距离转换为相似度
                similarity = 1.0 - distance
                
                if similarity > best_similarity and similarity >= similarity_threshold:
                    best_similarity = similarity
                    best_match = result
            
            if not best_match:
                logger.info(
                    f"Found similar screenshots but none above threshold {similarity_threshold}. "
                    f"Best similarity: {best_similarity:.3f}"
                )
                return None
            
            # 5. 从Redis/Neo4j获取最佳匹配的分析结果
            similar_screenshot_id = int(best_match["id"])
            logger.info(
                f"Found similar screenshot {similar_screenshot_id} with similarity {best_similarity:.3f} "
                f"for: {screenshot_path}"
            )
            
            # 从Redis获取分析结果
            await self.init_redis()
            redis_key = f"screenshot:{similar_screenshot_id}"
            similar_analysis = None
            
            if self.redis_client:
                similar_analysis = await self._get_from_cache(redis_key)
            
            # 如果Redis中没有，尝试从Neo4j获取
            if not similar_analysis:
                similar_analysis = await self.get_analysis_from_neo4j(str(similar_screenshot_id))
                if similar_analysis:
                    # 将Neo4j结果转换为标准格式
                    similar_analysis = {
                        "screenshot_id": similar_screenshot_id,
                        "vision_result": similar_analysis,
                        "from_cache": "neo4j"
                    }
            
            if similar_analysis:
                logger.info(
                    f"Retrieved analysis result from similar screenshot {similar_screenshot_id} "
                    f"(similarity: {best_similarity:.3f})"
                )
                return {
                    "similar_screenshot_id": similar_screenshot_id,
                    "similarity": best_similarity,
                    "analysis_result": similar_analysis,
                    "from_cache": "similar_screenshot"
                }
            else:
                logger.warning(
                    f"Found similar screenshot {similar_screenshot_id} but no analysis result in Redis/Neo4j"
                )
                return None
                
        except Exception as e:
            logger.error(f"Error finding similar screenshot analysis: {e}", exc_info=True)
            return None
    
    async def get_ui_info_by_screenshot_ids(
        self,
        screenshot_ids: List[int]
    ) -> Dict[str, Any]:
        """
        通过截图ID列表从Redis和Neo4j获取界面信息和关系信息
        - 使用并发获取，避免大量截图时阻塞调用方
        - 每个截图的Redis/Neo4j查询均设置超时

        Args:
            screenshot_ids: 截图ID列表（数据库ID）
            
        Returns:
            包含界面信息和关系信息的字典
        """
        await self.init_redis()
        
        ui_info_list = []
        relationship_info = []

        # 控制并发数量，防止大量并发占满Redis/Neo4j连接
        max_concurrent = 8
        semaphore = asyncio.Semaphore(max_concurrent)

        async def _fetch_single(screenshot_id: int) -> Dict[str, Any]:
            async with semaphore:
                try:
                    redis_key = f"screenshot:{screenshot_id}"
                    ui_info = None

                    if self.redis_client:
                        ui_info = await self._get_from_cache(redis_key)

                    graph_info = None
                    if graph_store.driver:
                        try:
                            graph_info = await asyncio.wait_for(
                                self.get_analysis_from_neo4j(str(screenshot_id)),
                                timeout=5.0,
                            )

                            if not graph_info:
                                query = """
                                MATCH (s:Screen)-[r]->(n)
                                WHERE s.screenshot_id = $screenshot_id
                                RETURN s, r, n
                                """
                                result = await asyncio.wait_for(
                                    graph_store._run_query(
                                        query,
                                        {"screenshot_id": str(screenshot_id)},
                                    ),
                                    timeout=5.0,
                                )
                                if result:
                                    graph_info = {
                                        "screenshot_id": str(screenshot_id),
                                        "relationships": result,
                                    }
                        except asyncio.TimeoutError:
                            logger.warning(f"Neo4j analysis timeout for screenshot {screenshot_id}")
                        except Exception as e:  # pragma: no cover - 运行时日志
                            logger.warning(
                                f"Failed to get Neo4j analysis for screenshot {screenshot_id}: {e}"
                            )

                    return {
                        "screenshot_id": screenshot_id,
                        "ui_info": ui_info,
                        "relationship_info": graph_info,
                    }
                except Exception as exc:  # pragma: no cover - 异常路径
                    logger.error(f"Error getting UI info for screenshot {screenshot_id}: {exc}")
                    return {
                        "screenshot_id": screenshot_id,
                        "error": str(exc),
                        "ui_info": None,
                        "relationship_info": None,
                    }

        fetch_tasks = [_fetch_single(sid) for sid in screenshot_ids]
        fetch_results = await asyncio.gather(*fetch_tasks, return_exceptions=True)

        for result in fetch_results:
            if isinstance(result, Exception):
                logger.error(f"Error getting UI info (gather): {result}")
                continue

            ui_info_list.append(result)
            if result.get("relationship_info"):
                relationship_info.append(result["relationship_info"])

        return {
            "success": True,
            "screenshot_count": len(screenshot_ids),
            "ui_info_list": ui_info_list,
            "relationship_info": relationship_info
        }


# 创建全局实例
enhanced_ui_analysis_service = EnhancedUIAnalysisService()
