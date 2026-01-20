"""
截图分析 Celery 任务

职责：
- 异步处理截图分析（OCR + Vision分析）
- 检查Redis/Neo4j缓存，避免重复分析
- 存储分析结果到Redis、Neo4j、ChromaDB（并发执行，不阻塞）
- 更新数据库中的截图元数据（异步，不阻塞）
- 批量分析截图，支持多线程并发处理
- 所有存储操作采用异步多线程方式，不阻塞前端页面操作和数据加载
"""
import asyncio
import json
import hashlib
from typing import Dict, Any, Optional, List
from datetime import datetime
from pathlib import Path

from loguru import logger
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.tasks.celery_app import celery_app
from app.core.database import AsyncSessionLocal
from app.models.screenshot import Screenshot
from app.services.enhanced_ui_analysis import EnhancedUIAnalysisService
from app.utils.graph_store import graph_store
from app.utils.chromadb_vector_store import chromadb_vector_store
from app.utils.log_highlight import (
    log_screenshot_analysis_complete,
    log_error_highlight,
    log_database_operation
)
import redis.asyncio as redis
from app.core.config import settings
from sqlalchemy.orm.attributes import flag_modified


async def calculate_screenshot_md5(local_path: str) -> str:
    """
    计算截图文件的MD5值

    Args:
        local_path: 本地文件路径

    Returns:
        MD5 hash string
    """
    try:
        with open(local_path, 'rb') as f:
            file_hash = hashlib.md5()
            while chunk := f.read(8192):
                file_hash.update(chunk)
            return file_hash.hexdigest()
    except Exception as e:
        logger.error(f"Failed to calculate MD5 for {local_path}: {e}")
        # 如果无法计算MD5，使用路径作为fallback
        return hashlib.md5(local_path.encode()).hexdigest()


async def check_duplicate_screenshot(md5_hash: str, project_id: int) -> Optional[Dict[str, Any]]:
    """
    检查是否存在重复的截图（通过MD5）
    只返回有完整vision分析结果的重复截图

    Args:
        md5_hash: 截图MD5值
        project_id: 项目ID

    Returns:
        如果存在有完整分析结果的重复，返回重复截图的信息；否则返回None
    """
    # 检查Redis缓存
    redis_client = None
    try:
        redis_client = redis.from_url(settings.REDIS_URL, decode_responses=True)
        cache_key = f"screenshot_md5:{project_id}:{md5_hash}"
        cached_data = await redis_client.get(cache_key)
        if cached_data:
            cached_info = json.loads(cached_data)
            # 验证缓存数据是否包含完整的vision分析结果
            if cached_info.get("has_vision_analysis"):
                return cached_info
    except Exception as e:
        logger.warning(f"Failed to check Redis cache for MD5 {md5_hash}: {e}")
    finally:
        if redis_client:
            await redis_client.close()

    # 检查MySQL数据库
    try:
        async with AsyncSessionLocal() as db:
            # 查询相同项目下相同MD5的截图
            result = await db.execute(
                select(Screenshot).where(
                    Screenshot.project_id == project_id,
                    Screenshot.file_hash == md5_hash
                ).limit(1)
            )
            duplicate_screenshot = result.scalar_one_or_none()

            if duplicate_screenshot and duplicate_screenshot.meta_data:
                analysis_result = duplicate_screenshot.meta_data.get("analysis_result")
                # 严格验证：必须有完整的vision分析结果
                if analysis_result and isinstance(analysis_result, dict):
                    vision_result = analysis_result.get("vision_result")
                    # 检查是否有components（UI元素）
                    if vision_result and isinstance(vision_result, dict):
                        components = vision_result.get("components")
                        if components and isinstance(components, list) and len(components) > 0:
                            duplicate_info = {
                                "duplicate": True,
                                "original_screenshot_id": duplicate_screenshot.id,
                                "original_file_path": duplicate_screenshot.file_path,
                                "original_minio_path": duplicate_screenshot.minio_path,
                                "original_page_title": duplicate_screenshot.page_title,
                                "analysis_result": analysis_result,
                                "created_at": duplicate_screenshot.created_at.isoformat() if duplicate_screenshot.created_at else None,
                                "has_vision_analysis": True  # 标记有完整分析
                            }

                            # 将重复信息缓存到Redis
                            try:
                                if redis_client:
                                    await redis_client.setex(
                                        cache_key,
                                        3600 * 24 * 7,  # 7天缓存
                                        json.dumps(duplicate_info, ensure_ascii=False)
                                    )
                            except Exception as cache_error:
                                logger.warning(f"Failed to cache duplicate info to Redis: {cache_error}")

                            logger.info(f"Found valid duplicate screenshot {duplicate_screenshot.id} with {len(components)} components")
                            return duplicate_info
                        else:
                            logger.info(f"Duplicate screenshot {duplicate_screenshot.id} found but has no components, skipping cache")
                    else:
                        logger.info(f"Duplicate screenshot {duplicate_screenshot.id} found but has no vision_result, skipping cache")

    except Exception as e:
        logger.error(f"Failed to check duplicate in database for MD5 {md5_hash}: {e}")

    return None


async def cache_screenshot_md5(
    md5_hash: str,
    project_id: int,
    screenshot_id: int,
    screenshot_info: Dict[str, Any]
) -> bool:
    """
    缓存截图MD5信息

    Args:
        md5_hash: 截图MD5值
        project_id: 项目ID
        screenshot_id: 截图ID
        screenshot_info: 截图信息

    Returns:
        是否缓存成功
    """
    try:
        redis_client = redis.from_url(settings.REDIS_URL, decode_responses=True)
        cache_key = f"screenshot_md5:{project_id}:{md5_hash}"

        cache_data = {
            "duplicate": False,
            "screenshot_id": screenshot_id,
            **screenshot_info
        }

        await redis_client.setex(
            cache_key,
            3600 * 24 * 7,  # 7天缓存
            json.dumps(cache_data, ensure_ascii=False)
        )
        await redis_client.close()
        return True
    except Exception as e:
        logger.error(f"Failed to cache MD5 {md5_hash}: {e}")
        return False


async def analyze_screenshot_async(
    screenshot_id: int,
    local_path: str,
    platform: str,
    project_id: int,
    minio_path: str,
    page_title: Optional[str] = None
) -> Dict[str, Any]:
    """
    异步分析截图的实际逻辑

    Args:
        screenshot_id: 截图ID
        local_path: 本地文件路径
        platform: 平台类型 (web, android, ios)
        project_id: 项目ID
        minio_path: MinIO路径
        page_title: 页面标题

        Returns:
            分析结果字典
    """
    # 1. 计算截图MD5值
    md5_hash = await calculate_screenshot_md5(local_path)
    logger.info(f"Calculated MD5 for screenshot {screenshot_id}: {md5_hash}")

    # 2. 检查是否存在重复截图
    duplicate_info = await check_duplicate_screenshot(md5_hash, project_id)
    if duplicate_info:
        logger.info(f"Found duplicate screenshot for MD5 {md5_hash}, using cached analysis")
        # 更新当前截图记录，标记为重复
        try:
            async with AsyncSessionLocal() as db:
                result = await db.execute(
                    select(Screenshot).where(Screenshot.id == screenshot_id)
                )
                screenshot = result.scalar_one_or_none()

                if screenshot:
                    enriched_meta = screenshot.meta_data or {}
                    enriched_meta.update({
                        "file_hash": md5_hash,
                        "is_duplicate": True,
                        "duplicate_info": duplicate_info,
                        "analysis_status": "completed",
                        "analysis_timestamp": datetime.utcnow().isoformat(),
                        "analysis_type": "duplicate"
                    })
                    screenshot.meta_data = enriched_meta
                    flag_modified(screenshot, "meta_data")
                    screenshot.file_hash = md5_hash  # 更新数据库中的hash字段
                    await db.commit()
                    logger.info(f"Updated screenshot {screenshot_id} as duplicate")
        except Exception as e:
            logger.error(f"Failed to update duplicate screenshot info: {e}")

        return {
            "success": True,
            "screenshot_id": screenshot_id,
            "analysis_result": duplicate_info.get("analysis_result"),
            "is_duplicate": True,
            "duplicate_info": duplicate_info,
            "from_cache": "duplicate"
        }

    # 使用全局的AsyncSessionLocal，不创建新引擎（避免多线程下的连接问题）
    async with AsyncSessionLocal() as db:
        try:
            # 3. 获取截图记录
            result = await db.execute(
                select(Screenshot).where(Screenshot.id == screenshot_id)
            )
            screenshot = result.scalar_one_or_none()

            if not screenshot:
                logger.error(f"Screenshot {screenshot_id} not found")
                return {"success": False, "error": "Screenshot not found"}

            # 更新文件MD5
            screenshot.file_hash = md5_hash
            await db.commit()
            
            # 2. 初始化增强分析服务
            enhanced_service = EnhancedUIAnalysisService()
            await enhanced_service.init_redis()
            
            try:
                # 3. 检查Redis缓存
                screenshot_paths = [local_path]
                analysis_result = None  # 初始化变量
                cached_result = await enhanced_service.get_analysis_from_cache(
                    screenshot_paths,
                    vision_model="gpt-4-vision-preview"  # 使用gpt-4-vision-preview
                )
                
                if cached_result and isinstance(cached_result, dict):
                    # 检查缓存结果是否有效
                    cache_success = cached_result.get("success", False)
                    cache_results = cached_result.get("results", [])

                    # 只要有结果就使用缓存，即使部分截图分析失败
                    if cache_success and cache_results:
                        logger.info(f"Using cached analysis result for screenshot {screenshot_id}")
                        analysis_result = cached_result
                    else:
                        logger.warning(f"Cache result for screenshot {screenshot_id} is invalid (success={cache_success}, results_count={len(cache_results)})")
                else:
                    # 4. 检查Neo4j缓存
                    graph_result = await enhanced_service.get_analysis_from_neo4j(
                        str(screenshot_id)
                    )
                    
                    if graph_result:
                        logger.info(f"Using Neo4j cached result for screenshot {screenshot_id}")
                        analysis_result = {
                            "success": True,
                            "results": [{
                                "screenshot_path": local_path,
                                "platform": platform,
                                "vision_result": graph_result,
                                "analysis_timestamp": datetime.utcnow().isoformat()
                            }],
                            "from_cache": "neo4j"
                        }
                    else:
                        # 5. 通过ChromaDB查找相似截图，复用其分析结果
                        logger.info(f"Searching for similar screenshots in ChromaDB for screenshot {screenshot_id}")
                        similar_result = await enhanced_service.find_similar_screenshot_analysis(
                            screenshot_path=local_path,
                            platform=platform,
                            project_id=project_id,
                            similarity_threshold=0.85  # 相似度阈值85%
                        )
                        
                        if similar_result:
                            similar_analysis = similar_result.get("analysis_result", {})
                            similar_screenshot_id = similar_result.get("similar_screenshot_id")
                            similarity = similar_result.get("similarity", 0.0)
                            
                            logger.info(
                                f"Using analysis result from similar screenshot {similar_screenshot_id} "
                                f"(similarity: {similarity:.3f}) for screenshot {screenshot_id}"
                            )
                            
                            # 构建分析结果，复用相似截图的分析
                            if similar_analysis.get("from_cache") == "neo4j":
                                # 从Neo4j获取的结果
                                analysis_result = {
                                    "success": True,
                                    "results": [{
                                        "screenshot_path": local_path,
                                        "platform": platform,
                                        "vision_result": similar_analysis.get("vision_result"),
                                        "analysis_timestamp": datetime.utcnow().isoformat(),
                                        "similar_screenshot_id": similar_screenshot_id,
                                        "similarity": similarity
                                    }],
                                    "from_cache": "similar_screenshot"
                                }
                            else:
                                # 从Redis获取的结果
                                redis_analysis = similar_analysis.get("analysis_result", {})
                                analysis_result = {
                                    "success": True,
                                    "results": [{
                                        "screenshot_path": local_path,
                                        "platform": platform,
                                        "ocr_result": redis_analysis.get("ocr_result"),
                                        "vision_result": redis_analysis.get("vision_result"),
                                        "analysis_timestamp": datetime.utcnow().isoformat(),
                                        "similar_screenshot_id": similar_screenshot_id,
                                        "similarity": similarity
                                    }],
                                    "from_cache": "similar_screenshot"
                                }
                        else:
                            # 6. 执行新分析（OCR + Vision）
                            logger.info(f"Performing new analysis for screenshot {screenshot_id}")
                            analysis_result = await enhanced_service.analyze_screenshot_collection(
                                screenshot_paths=[local_path],
                                platform=platform,
                                vision_model=settings.VISION_MODEL,  # 使用 qwen-vl-plus
                                use_cache=True
                            )
                
                # 6. 提取分析结果
                if analysis_result and analysis_result.get("success"):
                    results = analysis_result.get("results", [])
                    if results:
                        screenshot_analysis = results[0]
                        
                        # 7. 更新数据库元数据
                        enriched_meta = screenshot.meta_data or {}
                        enriched_meta.update({
                            "analysis_summary": analysis_result.get("summary", {}),
                            "ocr_result": screenshot_analysis.get("ocr_result"),
                            "vision_result": screenshot_analysis.get("vision_result"),
                            "analysis_timestamp": datetime.utcnow().isoformat(),
                            "storage_targets": ["redis", "neo4j"]
                        })
                        screenshot.meta_data = enriched_meta
                        # 标记JSON字段为已修改，确保SQLAlchemy会更新数据库
                        flag_modified(screenshot, "meta_data")
                        
                        # 8-10. 并发保存到Redis、Neo4j、ChromaDB（异步多线程，不阻塞）
                        async def save_to_redis():
                            """保存到Redis"""
                            if enhanced_service.redis_client:
                                try:
                                    redis_key = f"screenshot:{screenshot_id}"
                                    redis_data = {
                                        "id": screenshot_id,
                                        "project_id": project_id,
                                        "platform": platform,
                                        "minio_path": minio_path,
                                        "page_title": page_title or screenshot.page_title,
                                        "created_at": screenshot.created_at.isoformat() if screenshot.created_at else datetime.utcnow().isoformat(),
                                        "meta_data": enriched_meta,
                                        "analysis_result": screenshot_analysis
                                    }
                                    await enhanced_service.redis_client.setex(
                                        redis_key,
                                        3600 * 24 * 30,  # 30天过期
                                        json.dumps(redis_data, ensure_ascii=False)
                                    )
                                    logger.info(f"Stored screenshot {screenshot_id} to Redis")
                                    return True
                                except Exception as e:
                                    logger.error(f"Failed to store to Redis: {e}")
                                    return False
                            return False
                        
                        async def save_to_neo4j():
                            """保存到Neo4j"""
                            try:
                                await graph_store.upsert_screen_node({
                                    "screenshot_id": str(screenshot_id),
                                    "project_id": project_id,
                                    "platform": platform,
                                    "page_title": page_title or screenshot.page_title or Path(local_path).stem,
                                    "minio_path": minio_path,
                                    "local_path": local_path
                                })
                                logger.info(f"Stored screenshot {screenshot_id} to Neo4j")
                                return True
                            except Exception as e:
                                logger.error(f"Failed to store to Neo4j: {e}")
                                return False
                        
                        async def save_to_chromadb():
                            """保存embedding到ChromaDB（用于相似度搜索）"""
                            try:
                                # 获取OCR embedding（优先使用OCR embedding，因为它更适合相似度搜索）
                                ocr_embedding = screenshot_analysis.get("ocr_embedding")
                                if not ocr_embedding:
                                    # 如果没有OCR embedding，尝试从vision_embedding获取
                                    ocr_embedding = screenshot_analysis.get("vision_embedding")

                                # 记录embedding状态
                                logger.info(f"Screenshot {screenshot_id} - ocr_embedding: {bool(ocr_embedding)}, vision_embedding: {bool(screenshot_analysis.get('vision_embedding'))}")

                                if ocr_embedding:
                                    stored = await chromadb_vector_store.upsert_embedding(
                                        screenshot_id=screenshot_id,
                                        project_id=project_id,
                                        platform=platform,
                                        embedding=ocr_embedding,
                                        metadata={
                                            "page_title": page_title or screenshot.page_title or Path(local_path).stem,
                                            "minio_path": minio_path,
                                            "local_path": local_path,
                                            "created_at": datetime.utcnow().isoformat()
                                        }
                                    )
                                    if stored:
                                        logger.info(f"Stored embedding for screenshot {screenshot_id} to ChromaDB")
                                        enriched_meta["storage_targets"] = enriched_meta.get("storage_targets", [])
                                        if "chromadb" not in enriched_meta["storage_targets"]:
                                            enriched_meta["storage_targets"].append("chromadb")
                                        return True
                                else:
                                    logger.warning(f"No embedding available to store in ChromaDB for screenshot {screenshot_id}")
                                    return False
                            except Exception as e:
                                logger.error(f"Failed to store embedding to ChromaDB: {e}")
                                return False
                        
                        # 并发执行所有存储操作（不阻塞，异步多线程）
                        storage_tasks = [
                            save_to_redis(),
                            save_to_neo4j(),
                            save_to_chromadb()
                        ]
                        
                        # 使用 asyncio.gather 并发执行，return_exceptions=True 确保一个失败不影响其他
                        storage_results = await asyncio.gather(*storage_tasks, return_exceptions=True)
                        
                        # 记录存储结果
                        storage_success = {
                            "redis": storage_results[0] if not isinstance(storage_results[0], Exception) else False,
                            "neo4j": storage_results[1] if not isinstance(storage_results[1], Exception) else False,
                            "chromadb": storage_results[2] if not isinstance(storage_results[2], Exception) else False
                        }
                        logger.info(f"Storage results for screenshot {screenshot_id}: {storage_success}")
                        
                        # 11. 缓存截图MD5信息，避免重复分析
                        screenshot_info = {
                            "platform": platform,
                            "minio_path": minio_path,
                            "page_title": page_title or screenshot.page_title,
                            "created_at": screenshot.created_at.isoformat() if screenshot.created_at else datetime.utcnow().isoformat()
                        }
                        await cache_screenshot_md5(md5_hash, project_id, screenshot_id, screenshot_info)

                        # 12. 提交数据库更改（异步，不阻塞）
                        try:
                            await db.commit()
                            await db.refresh(screenshot)
                            log_database_operation("UPDATE", "Screenshot", screenshot_id, success=True)
                        except Exception as db_error:
                            log_database_operation("UPDATE", "Screenshot", screenshot_id, success=False, error=str(db_error))
                            logger.error(f"Failed to commit database changes for screenshot {screenshot_id}: {db_error}", exc_info=True)
                            # 即使数据库提交失败，也返回分析结果
                        
                        log_screenshot_analysis_complete(screenshot_id, success=True)
                        logger.info(f"Successfully analyzed screenshot {screenshot_id}")
                        return {
                            "success": True,
                            "screenshot_id": screenshot_id,
                            "analysis_result": screenshot_analysis,
                            "from_cache": analysis_result.get("from_cache", False)
                        }
                    else:
                        error_msg = "No analysis results"
                        log_screenshot_analysis_complete(screenshot_id, success=False, error=error_msg)
                        logger.warning(f"No analysis results for screenshot {screenshot_id}")
                        return {"success": False, "error": error_msg}
                else:
                    error_msg = "Analysis result is empty or invalid"
                    if analysis_result and isinstance(analysis_result, dict):
                        error_msg = analysis_result.get('error', "Unknown error")
                    log_screenshot_analysis_complete(screenshot_id, success=False, error=error_msg)
                    logger.error(f"Analysis failed for screenshot {screenshot_id}: {error_msg}")
                    return {"success": False, "error": error_msg}
                    
            finally:
                await enhanced_service.close_redis()

        except Exception as e:
            error_msg = str(e)
            log_screenshot_analysis_complete(screenshot_id, success=False, error=error_msg)
            log_error_highlight(f"截图分析异常 | Screenshot ID: {screenshot_id} | 异常类型: {type(e).__name__} | 错误详情: {error_msg}")
            logger.error(f"Error analyzing screenshot {screenshot_id}: {e}", exc_info=True)
            return {"success": False, "error": error_msg}


@celery_app.task(
    name="app.tasks.screenshot_analysis.analyze_screenshot",
    bind=True,
    max_retries=3,  # 增加重试次数
    default_retry_delay=60,  # 增加到1分钟
    soft_time_limit=300,  # 增加到5分钟软超时
    time_limit=360,  # 增加到6分钟硬超时
)
def analyze_screenshot_task(
    self,
    screenshot_id: int,
    local_path: str,
    platform: str,
    project_id: int,
    minio_path: str,
    page_title: Optional[str] = None
):
    """
    Celery任务：分析截图（带超时保护）

    超时配置：
    - 单张截图分析最多2分钟
    - 失败后30秒重试，最多重试2次

    Args:
        screenshot_id: 截图ID
        local_path: 本地文件路径
        platform: 平台类型 (web, android, ios)
        project_id: 项目ID
        minio_path: MinIO路径
        page_title: 页面标题（可选）
    """
    try:
        logger.info(f"Starting screenshot analysis task for screenshot {screenshot_id}")

        # 运行异步函数
        try:
            loop = asyncio.get_event_loop()
            if loop.is_closed():
                raise RuntimeError("Event loop is closed")
        except RuntimeError:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)

        from app.utils.log_highlight import log_info_highlight
        log_info_highlight(f"开始执行截图分析任务 | Screenshot ID: {screenshot_id} | Celery Task ID: {self.request.id}")
        logger.info(f"Starting screenshot analysis task for screenshot {screenshot_id}, Celery task ID: {self.request.id}")
        result = loop.run_until_complete(
            analyze_screenshot_async(
                screenshot_id=screenshot_id,
                local_path=local_path,
                platform=platform,
                project_id=project_id,
                minio_path=minio_path,
                page_title=page_title
            )
        )

        if not result.get("success"):
            error_msg = result.get("error", "Unknown error")
            log_screenshot_analysis_complete(screenshot_id, success=False, error=error_msg)
            logger.error(f"Screenshot analysis failed for {screenshot_id}: {error_msg}")
            # 如果失败，重试
            raise Exception(error_msg)

        logger.info(f"Completed screenshot analysis task for screenshot {screenshot_id}")
        return result

    except Exception as e:
        logger.error(f"Error in screenshot analysis task for {screenshot_id}: {e}", exc_info=True)
        # 重试逻辑
        try:
            raise self.retry(exc=e, countdown=30)
        except self.MaxRetriesExceededError:
            logger.error(f"Max retries exceeded for screenshot {screenshot_id}")
            return {"success": False, "error": str(e), "max_retries_exceeded": True}


@celery_app.task(
    name="app.tasks.screenshot_analysis.process_screenshot_batch",
    bind=True,
    max_retries=1,
    default_retry_delay=30,
    soft_time_limit=300,  # 单批：5分钟软超时
    time_limit=360,  # 6分钟硬超时
)
def process_screenshot_batch_task(
    self,
    screenshot_ids: List[int],
    max_workers: int = 4,
    batch_number: int = 1,
    total_batches: int = 1
):
    """
    Celery任务：处理单批截图（最多10张，使用async并发处理）

    Args:
        screenshot_ids: 截图ID列表（单批最多10张）
        max_workers: 最大并发数（默认4）
        batch_number: 当前批次号
        total_batches: 总批次数

    Returns:
        批量分析结果字典
    """
    async def _process_batch_async():
        """异步处理批次中的所有截图"""
        logger.info(
            f"Starting batch [{batch_number}/{total_batches}] analysis for "
            f"{len(screenshot_ids)} screenshots with {max_workers} concurrent workers"
        )

        # 获取所有截图的信息
        screenshots_info = await _get_screenshots_info(screenshot_ids)

        if not screenshots_info:
            logger.warning(f"Batch [{batch_number}/{total_batches}]: No valid screenshots found")
            return {
                "success": False,
                "error": "No valid screenshots found",
                "batch_number": batch_number,
                "total": len(screenshot_ids),
                "processed": 0
            }

        # 更新所有截图状态为 processing
        await _update_screenshots_status(screenshot_ids, "processing")

        # 使用Semaphore控制并发数量
        semaphore = asyncio.Semaphore(max_workers)

        async def analyze_with_semaphore(screenshot_info: Dict[str, Any]) -> Dict[str, Any]:
            """使用信号量控制并发分析"""
            async with semaphore:
                try:
                    result = await analyze_screenshot_async(
                        screenshot_id=screenshot_info["id"],
                        local_path=screenshot_info["local_path"],
                        platform=screenshot_info["platform"],
                        project_id=screenshot_info["project_id"],
                        minio_path=screenshot_info["minio_path"],
                        page_title=screenshot_info.get("page_title")
                    )
                    return result
                except Exception as e:
                    logger.error(f"Error analyzing screenshot {screenshot_info['id']}: {e}", exc_info=True)
                    return {
                        "success": False,
                        "screenshot_id": screenshot_info["id"],
                        "error": str(e)
                    }

        # 并发分析所有截图
        logger.info(f"Batch [{batch_number}/{total_batches}]: Analyzing {len(screenshots_info)} screenshots with {max_workers} concurrent workers...")
        tasks = [analyze_with_semaphore(info) for info in screenshots_info]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        # 处理结果
        succeeded = 0
        failed = 0
        screenshot_ids_failed = []
        screenshot_ids_succeeded = []

        for i, result in enumerate(results):
            if isinstance(result, Exception):
                failed += 1
                screenshot_ids_failed.append(screenshots_info[i]["id"])
                logger.error(f"Batch [{batch_number}/{total_batches}]: Exception for screenshot {screenshots_info[i]['id']}: {result}")
            elif result.get("success"):
                succeeded += 1
                screenshot_ids_succeeded.append(screenshots_info[i]["id"])
            else:
                failed += 1
                screenshot_ids_failed.append(screenshots_info[i]["id"])
                logger.warning(f"Batch [{batch_number}/{total_batches}]: Failed to analyze screenshot {screenshots_info[i]['id']}: {result.get('error')}")

        # 更新成功和失败的状态
        if screenshot_ids_succeeded:
            await _update_screenshots_status(screenshot_ids_succeeded, "completed")
        if screenshot_ids_failed:
            await _update_screenshots_status(screenshot_ids_failed, "failed")

        logger.info(
            f"Batch [{batch_number}/{total_batches}] completed: "
            f"{succeeded} succeeded, {failed} failed out of {len(screenshots_info)} total"
        )

        return {
            "success": True,
            "batch_number": batch_number,
            "total_batches": total_batches,
            "total": len(screenshots_info),
            "processed": len(screenshots_info),
            "succeeded": succeeded,
            "failed": failed,
            "results": results
        }

    try:
        # 使用 asyncio.run() 自动管理事件循环，避免事件循环冲突
        # asyncio.run() 会创建新的事件循环，并在完成后正确清理
        return asyncio.run(_process_batch_async())

    except Exception as e:
        logger.error(f"Error in batch [{batch_number}/{total_batches}] analysis: {e}", exc_info=True)
        # 重试逻辑
        try:
            raise self.retry(exc=e, countdown=60)
        except self.MaxRetriesExceededError:
            logger.error(f"Max retries exceeded for batch [{batch_number}/{total_batches}]")
            return {
                "success": False,
                "batch_number": batch_number,
                "total_batches": total_batches,
                "error": str(e),
                "max_retries_exceeded": True,
                "total": len(screenshot_ids),
                "processed": 0
            }


@celery_app.task(
    name="app.tasks.screenshot_analysis.batch_analyze_screenshots",
    bind=True,
    max_retries=1,
    default_retry_delay=30,
)
def batch_analyze_screenshots_task(
    self,
    screenshot_ids: List[int],
    max_workers: int = 4,
    batch_size: int = 10
):
    """
    Celery任务：批量分析截图（分批处理，每批10张）

    将截图列表分成多个批次，每批最多10张，使用Celery chain串行处理各批次。
    每个批次内部使用多线程并发处理。

    Args:
        screenshot_ids: 截图ID列表
        max_workers: 每批次最大并发线程数（默认4）
        batch_size: 每批处理的截图数量（默认10）

    Returns:
        批量分析结果字典
    """
    from celery import chord, chain, group

    try:
        if not screenshot_ids:
            logger.warning("No screenshot IDs provided for batch analysis")
            return {
                "success": False,
                "error": "No screenshot IDs provided",
                "total": 0,
                "processed": 0
            }

        # 将截图ID列表分成多个批次，每批最多 batch_size 张（默认10张）
        batch_chunks = []
        for i in range(0, len(screenshot_ids), batch_size):
            batch_chunks.append(screenshot_ids[i:i + batch_size])

        total_batches = len(batch_chunks)
        logger.info(
            f"Splitting {len(screenshot_ids)} screenshots into {total_batches} batches "
            f"({batch_size} screenshots per batch)"
        )

        # 创建Celery chain来串行处理各批次
        # 每个批次内部使用多线程并发处理

        # 为每个批次创建任务签名
        batch_tasks = []
        for batch_num, batch_ids in enumerate(batch_chunks, start=1):
            task_signature = process_screenshot_batch_task.signature(
                kwargs={
                    "screenshot_ids": batch_ids,
                    "max_workers": max_workers,
                    "batch_number": batch_num,
                    "total_batches": total_batches
                },
                queue="analysis",
                immutable=True  # 任务结果不会传递给下一个任务
            )
            batch_tasks.append(task_signature)

        # 使用 chain 串行执行各批次
        # 每个批次完成后才开始下一批次
        job = chain(*batch_tasks)()

        logger.info(f"Started Celery chain with {total_batches} batch tasks")
        logger.info(f"Celery task ID: {job.id}")

        return {
            "success": True,
            "total": len(screenshot_ids),
            "batch_size": batch_size,
            "total_batches": total_batches,
            "celery_task_id": job.id,
            "message": f"Started batch analysis with {total_batches} batches of {batch_size} screenshots each"
        }

    except Exception as e:
        logger.error(f"Error in batch analysis task: {e}", exc_info=True)
        # 重试逻辑
        try:
            raise self.retry(exc=e, countdown=60)
        except self.MaxRetriesExceededError:
            logger.error("Max retries exceeded for batch analysis task")
            return {
                "success": False,
                "error": str(e),
                "max_retries_exceeded": True,
                "total": len(screenshot_ids),
                "processed": 0
            }


async def _get_screenshots_info(screenshot_ids: List[int]) -> List[Dict[str, Any]]:
    """
    获取截图信息列表
    
    Args:
        screenshot_ids: 截图ID列表
        
    Returns:
        截图信息列表
    """
    from app.core.config import settings
    
    async with AsyncSessionLocal() as db:
        try:
            result = await db.execute(
                select(Screenshot).where(Screenshot.id.in_(screenshot_ids))
            )
            screenshots = result.scalars().all()
            
            screenshots_info = []
            for screenshot in screenshots:
                # 将相对路径转换为绝对路径（基于backend目录）
                file_path_str = screenshot.file_path
                if not file_path_str:
                    logger.warning(f"Screenshot {screenshot.id} has no file_path")
                    continue
                
                local_path = Path(file_path_str)
                
                # 如果是相对路径，转换为绝对路径（基于backend目录）
                if not local_path.is_absolute():
                    # 获取backend目录的绝对路径
                    backend_dir = Path(__file__).parent.parent.parent  # 从 app/tasks/screenshot_analysis.py 向上三级到项目根目录
                    local_path = backend_dir / local_path
                
                if not local_path.exists():
                    logger.warning(f"Local file not found for screenshot {screenshot.id}: {local_path} (original: {file_path_str})")
                    continue
                
                screenshots_info.append({
                    "id": screenshot.id,
                    "local_path": str(local_path),
                    "platform": screenshot.platform.value if hasattr(screenshot.platform, "value") else str(screenshot.platform),
                    "project_id": screenshot.project_id,
                    "minio_path": screenshot.minio_path,
                    "page_title": screenshot.page_title
                })
            
            return screenshots_info
            
        except Exception as e:
            logger.error(f"Error getting screenshots info: {e}", exc_info=True)
            return []


async def _update_screenshots_status(
    screenshot_ids: List[int],
    status: str,
    error_message: Optional[str] = None
):
    """
    批量更新截图状态
    
    Args:
        screenshot_ids: 截图ID列表
        status: 状态 (pending, processing, completed, failed)
        error_message: 错误消息（可选）
    """
    async with AsyncSessionLocal() as db:
        try:
            result = await db.execute(
                select(Screenshot).where(Screenshot.id.in_(screenshot_ids))
            )
            screenshots = result.scalars().all()
            
            for screenshot in screenshots:
                enriched_meta = screenshot.meta_data or {}
                enriched_meta.update({
                    "analysis_status": status,
                    "analysis_updated_at": datetime.utcnow().isoformat()
                })
                if error_message:
                    enriched_meta["analysis_error"] = error_message
                screenshot.meta_data = enriched_meta
                flag_modified(screenshot, "meta_data")
            
            await db.commit()
            logger.info(f"Updated {len(screenshots)} screenshots status to {status}")
            
        except Exception as e:
            logger.error(f"Error updating screenshots status: {e}")
            await db.rollback()
