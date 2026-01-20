"""
Async multi-threaded screenshot analysis system
Handles concurrent screenshot processing with MD5 deduplication and storage integration
"""
import asyncio
import hashlib
import json
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Dict, Any, List, Optional, Callable
from dataclasses import dataclass, asdict
from datetime import datetime
import uuid
from pathlib import Path
import aiofiles
import aiofiles.os
from loguru import logger

from app.core.config import settings
from app.ai.enhanced_script_generator import ElementInfo, ScreenshotAnalysis, PlatformType
from app.services.enhanced_ui_analysis import enhanced_ui_analysis_service


@dataclass
class ScreenshotTask:
    """Screenshot analysis task"""
    task_id: str
    screenshot_path: str
    platform: PlatformType
    priority: int = 1
    created_at: str = None
    status: str = "pending"  # pending, processing, completed, failed
    md5_hash: str = None
    result: Optional[ScreenshotAnalysis] = None
    error: Optional[str] = None

    def __post_init__(self):
        if self.created_at is None:
            self.created_at = datetime.now().isoformat()


@dataclass
class AnalysisTask:
    """Analysis task for batch processing"""
    batch_id: str
    screenshot_tasks: List[ScreenshotTask]
    total_count: int
    completed_count: int = 0
    failed_count: int = 0
    start_time: str = None
    end_time: str = None

    def __post_init__(self):
        if self.start_time is None:
            self.start_time = datetime.now().isoformat()


class AsyncScreenshotAnalyzer:
    """Async multi-threaded screenshot analyzer with storage integration"""

    def __init__(self, max_workers: int = 4, redis_client=None, mysql_client=None, chromadb_client=None):
        """
        Initialize the async screenshot analyzer

        Args:
            max_workers: Maximum number of worker threads
            redis_client: Redis client for caching
            mysql_client: MySQL client for persistent storage
            chromadb_client: ChromaDB client for vector storage
        """
        self.max_workers = max_workers
        self.redis_client = redis_client
        self.mysql_client = mysql_client
        self.chromadb_client = chromadb_client

        self.task_queue = asyncio.Queue()
        self.result_queue = asyncio.Queue()
        self.active_tasks: Dict[str, ScreenshotTask] = {}
        self.batch_tasks: Dict[str, AnalysisTask] = {}

        self.executor = ThreadPoolExecutor(max_workers=max_workers)
        self.is_running = False
        self.worker_threads: List[threading.Thread] = []

    async def start(self):
        """Start the async analyzer"""
        if self.is_running:
            return

        self.is_running = True

        # Start worker threads
        for i in range(self.max_workers):
            thread = threading.Thread(target=self._worker_loop, name=f"ScreenshotWorker-{i}")
            thread.daemon = True
            thread.start()
            self.worker_threads.append(thread)

        logger.info(f"Started async screenshot analyzer with {self.max_workers} workers")

    async def stop(self):
        """Stop the async analyzer"""
        self.is_running = False

        # Wait for worker threads to finish
        for thread in self.worker_threads:
            thread.join(timeout=5.0)

        self.executor.shutdown(wait=True)
        logger.info("Stopped async screenshot analyzer")

    def _worker_loop(self):
        """Worker thread loop"""
        while self.is_running:
            try:
                # Get task from queue (with timeout)
                task = asyncio.run_coroutine_threadsafe(
                    self.task_queue.get(), asyncio.new_event_loop()
                ).result(timeout=1.0)

                # Process the task
                asyncio.run_coroutine_threadsafe(
                    self._process_task(task), asyncio.new_event_loop()
                ).result()

            except Exception as e:
                logger.error(f"Worker thread error: {e}")

    async def submit_screenshot(
        self,
        screenshot_path: str,
        platform: PlatformType,
        priority: int = 1
    ) -> str:
        """
        Submit a screenshot for analysis

        Args:
            screenshot_path: Path to the screenshot file
            platform: Platform type
            priority: Task priority (higher = more important)

        Returns:
            Task ID for tracking
        """
        # Calculate MD5 hash
        md5_hash = await self._calculate_file_md5(screenshot_path)

        # Check if already processed
        existing_analysis = await self._get_cached_analysis(md5_hash)
        if existing_analysis:
            logger.info(f"Screenshot already processed, using cached result: {screenshot_path}")
            task_id = str(uuid.uuid4())
            task = ScreenshotTask(
                task_id=task_id,
                screenshot_path=screenshot_path,
                platform=platform,
                priority=priority,
                md5_hash=md5_hash,
                status="completed",
                result=existing_analysis
            )
            self.active_tasks[task_id] = task
            return task_id

        # Create new task
        task_id = str(uuid.uuid4())
        task = ScreenshotTask(
            task_id=task_id,
            screenshot_path=screenshot_path,
            platform=platform,
            priority=priority,
            md5_hash=md5_hash
        )

        self.active_tasks[task_id] = task

        # Add to queue
        await self.task_queue.put((priority, task_id, task))

        logger.info(f"Submitted screenshot analysis task: {task_id}")
        return task_id

    async def submit_batch(
        self,
        screenshot_paths: List[str],
        platform: PlatformType,
        priority: int = 1
    ) -> str:
        """
        Submit a batch of screenshots for analysis

        Args:
            screenshot_paths: List of screenshot file paths
            platform: Platform type
            priority: Task priority

        Returns:
            Batch ID for tracking
        """
        batch_id = str(uuid.uuid4())

        # Create tasks for each screenshot
        tasks = []
        for screenshot_path in screenshot_paths:
            task_id = str(uuid.uuid4())
            md5_hash = await self._calculate_file_md5(screenshot_path)

            # Check cache
            existing_analysis = await self._get_cached_analysis(md5_hash)
            if existing_analysis:
                task = ScreenshotTask(
                    task_id=task_id,
                    screenshot_path=screenshot_path,
                    platform=platform,
                    priority=priority,
                    md5_hash=md5_hash,
                    status="completed",
                    result=existing_analysis
                )
            else:
                task = ScreenshotTask(
                    task_id=task_id,
                    screenshot_path=screenshot_path,
                    platform=platform,
                    priority=priority,
                    md5_hash=md5_hash
                )

            tasks.append(task)
            self.active_tasks[task_id] = task

            # Add to queue if not cached
            if task.status == "pending":
                await self.task_queue.put((priority, task_id, task))

        # Create batch task
        batch_task = AnalysisTask(
            batch_id=batch_id,
            screenshot_tasks=tasks,
            total_count=len(screenshot_paths)
        )
        self.batch_tasks[batch_id] = batch_task

        logger.info(f"Submitted batch analysis: {batch_id} with {len(screenshot_paths)} screenshots")
        return batch_id

    async def get_task_status(self, task_id: str) -> Optional[Dict[str, Any]]:
        """Get status of a specific task"""
        task = self.active_tasks.get(task_id)
        if not task:
            return None

        return {
            "task_id": task.task_id,
            "status": task.status,
            "screenshot_path": task.screenshot_path,
            "platform": task.platform.value,
            "created_at": task.created_at,
            "md5_hash": task.md5_hash,
            "error": task.error
        }

    async def get_batch_status(self, batch_id: str) -> Optional[Dict[str, Any]]:
        """Get status of a batch task"""
        batch = self.batch_tasks.get(batch_id)
        if not batch:
            return None

        # Update counters
        completed = sum(1 for task in batch.screenshot_tasks if task.status == "completed")
        failed = sum(1 for task in batch.screenshot_tasks if task.status == "failed")

        return {
            "batch_id": batch.batch_id,
            "total_count": batch.total_count,
            "completed_count": completed,
            "failed_count": failed,
            "start_time": batch.start_time,
            "end_time": batch.end_time
        }

    async def get_task_result(self, task_id: str) -> Optional[ScreenshotAnalysis]:
        """Get result of a specific task"""
        task = self.active_tasks.get(task_id)
        if not task or task.status != "completed":
            return None

        return task.result

    async def get_batch_results(self, batch_id: str) -> List[ScreenshotAnalysis]:
        """Get results of a batch task"""
        batch = self.batch_tasks.get(batch_id)
        if not batch:
            return []

        results = []
        for task in batch.screenshot_tasks:
            if task.status == "completed" and task.result:
                results.append(task.result)

        return results

    async def _process_task(self, task: ScreenshotTask):
        """Process a single screenshot analysis task"""
        try:
            task.status = "processing"
            logger.info(f"Processing screenshot task: {task.task_id}")

            # Analyze screenshot
            analysis = await self._analyze_screenshot(task)

            # Cache and store result
            await self._cache_and_store_result(task.md5_hash, analysis)

            # Update task
            task.status = "completed"
            task.result = analysis

            logger.info(f"Completed screenshot task: {task.task_id}")

        except Exception as e:
            task.status = "failed"
            task.error = str(e)
            logger.error(f"Failed screenshot task {task.task_id}: {e}")

    async def _analyze_screenshot(self, task: ScreenshotTask) -> ScreenshotAnalysis:
        """Analyze a single screenshot"""
        # Use enhanced UI analysis service
        analysis_result = await enhanced_ui_analysis_service.analyze_screenshot_collection(
            screenshot_paths=[task.screenshot_path],
            platform=task.platform.value,
            use_cache=False  # We handle caching here
        )

        if not analysis_result.get("success"):
            raise Exception(f"Analysis failed: {analysis_result.get('error', 'Unknown error')}")

        # Convert result to ScreenshotAnalysis
        result = analysis_result.get("results", [])[0]
        ocr_result = result.get("ocr_result", {})
        vision_result = result.get("vision_result", {})

        # Extract elements
        elements = []
        components = vision_result.get("components", [])
        interactions = vision_result.get("interactions", [])

        # Process components
        for component in components:
            element = ElementInfo(
                element_id=str(uuid.uuid4()),
                type=component.get("type", "unknown"),
                text=component.get("text"),
                description=component.get("description"),
                selector=component.get("selector"),
                resource_id=component.get("resource_id"),
                xpath=component.get("xpath"),
                coordinates=component.get("coordinates"),
                attributes=component.get("attributes"),
                possible_actions=component.get("possible_actions", [])
            )
            elements.append(element)

        # Process interactions
        for interaction in interactions:
            element = ElementInfo(
                element_id=str(uuid.uuid4()),
                type=interaction.get("type", "unknown"),
                text=interaction.get("text"),
                description=interaction.get("description"),
                possible_actions=[interaction.get("action", "click")]
            )
            elements.append(element)

        # Create analysis
        screenshot_id = str(uuid.uuid4())
        analysis = ScreenshotAnalysis(
            screenshot_id=screenshot_id,
            md5_hash=task.md5_hash,
            platform=task.platform,
            elements=elements,
            page_context=vision_result.get("page_type"),
            business_context=ocr_result.get("business_context"),
            navigation_flow=vision_result.get("navigation_flow")
        )

        return analysis

    async def _calculate_file_md5(self, file_path: str) -> str:
        """Calculate MD5 hash of a file"""
        try:
            async with aiofiles.open(file_path, 'rb') as f:
                content = await f.read()
                return hashlib.md5(content).hexdigest()
        except Exception as e:
            logger.error(f"Failed to calculate MD5 for {file_path}: {e}")
            # Use path as fallback
            return hashlib.md5(file_path.encode()).hexdigest()

    async def _get_cached_analysis(self, md5_hash: str) -> Optional[ScreenshotAnalysis]:
        """Get cached analysis result"""
        # Try Redis first
        if self.redis_client:
            try:
                cache_key = f"screenshot_analysis:{md5_hash}"
                cached_data = await self.redis_client.get(cache_key)
                if cached_data:
                    data = json.loads(cached_data)
                    return ScreenshotAnalysis(**data)
            except Exception as e:
                logger.warning(f"Failed to get cached analysis from Redis: {e}")

        # Try MySQL
        if self.mysql_client:
            try:
                # Query MySQL for cached analysis
                query = "SELECT analysis_data FROM screenshot_analysis WHERE md5_hash = %s"
                result = await self.mysql_client.fetch_one(query, (md5_hash,))
                if result:
                    data = json.loads(result["analysis_data"])
                    return ScreenshotAnalysis(**data)
            except Exception as e:
                logger.warning(f"Failed to get cached analysis from MySQL: {e}")

        return None

    async def _cache_and_store_result(self, md5_hash: str, analysis: ScreenshotAnalysis):
        """Cache and store analysis result"""
        analysis_json = json.dumps(asdict(analysis), ensure_ascii=False, indent=2)

        # Store in Redis
        if self.redis_client:
            try:
                cache_key = f"screenshot_analysis:{md5_hash}"
                await self.redis_client.setex(cache_key, 3600, analysis_json)  # 1 hour TTL
            except Exception as e:
                logger.warning(f"Failed to cache analysis in Redis: {e}")

        # Store in MySQL
        if self.mysql_client:
            try:
                query = """
                    INSERT INTO screenshot_analysis (md5_hash, screenshot_id, platform, analysis_data, created_at)
                    VALUES (%s, %s, %s, %s, %s)
                    ON DUPLICATE KEY UPDATE analysis_data = VALUES(analysis_data)
                """
                await self.mysql_client.execute(
                    query,
                    (md5_hash, analysis.screenshot_id, analysis.platform.value, analysis_json, datetime.now())
                )
            except Exception as e:
                logger.warning(f"Failed to store analysis in MySQL: {e}")

        # Store in ChromaDB for vector search
        if self.chromadb_client:
            try:
                # Create collection if not exists
                collection_name = "screenshot_analyses"
                if collection_name not in self.chromadb_client.list_collections():
                    collection = self.chromadb_client.create_collection(collection_name)
                else:
                    collection = self.chromadb_client.get_collection(collection_name)

                # Add document
                collection.add(
                    documents=[analysis_json],
                    metadatas=[{
                        "md5_hash": md5_hash,
                        "screenshot_id": analysis.screenshot_id,
                        "platform": analysis.platform.value,
                        "element_count": len(analysis.elements),
                        "created_at": analysis.timestamp
                    }],
                    ids=[md5_hash]
                )
            except Exception as e:
                logger.warning(f"Failed to store analysis in ChromaDB: {e}")


# Global instance
async_screenshot_analyzer = AsyncScreenshotAnalyzer()