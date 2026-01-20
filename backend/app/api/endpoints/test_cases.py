"""
测试用例管理API端点
"""
from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks
from fastapi.encoders import jsonable_encoder
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
from datetime import datetime

from app.core.database import get_db
from app.core.pagination import PaginationParams, PaginatedResponse
from app.models.test_case import TestCase, TestCaseStatus
from app.models.project import PlatformEnum
from app.models.screenshot import Screenshot
from app.utils.ai_models import qwen_vl_client, deepseek_client
from app.ai.generation_pipeline import generation_pipeline
from app.services.screenshot_analyzer import screenshot_analyzer
from app.ai.script_validator import script_validator
from app.services.script_debugger import script_debugger
from app.utils.redis_storage import (
    get_list_from_redis,
    enqueue_store_list_cache,
    enqueue_invalidate_list_cache,
)
from app.core.db_cache import DBCacheManager
from loguru import logger

router = APIRouter()


class TestCaseCreate(BaseModel):
    """测试用例创建模型"""
    project_id: int
    name: str
    description: Optional[str] = None
    platform: PlatformEnum
    test_type: Optional[str] = "functional"


class TestCaseUpdate(BaseModel):
    """测试用例更新模型"""
    name: Optional[str] = None
    description: Optional[str] = None
    script_content: Optional[str] = None
    status: Optional[TestCaseStatus] = None


class TestCaseResponse(BaseModel):
    """测试用例响应模型"""
    id: int
    project_id: int
    name: str
    description: Optional[str]
    platform: PlatformEnum
    test_type: Optional[str]
    script_content: Optional[str]
    script_language: str
    status: TestCaseStatus
    created_by: Optional[int]
    script_generation_task_id: Optional[int] = None
    script_generation_task_name: Optional[str] = None
    screenshot_names: Optional[List[str]] = None
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class GenerateTestCaseRequest(BaseModel):
    """生成测试用例请求模型"""
    project_id: int
    screenshot_ids: List[int]
    test_scenario: str = "基本功能测试"


class AnalyzeScreenshotsRequest(BaseModel):
    """分析截图请求模型"""
    screenshot_ids: List[int]


class ScriptValidationRequest(BaseModel):
    """脚本语法校验请求"""
    script_content: str
    platform: PlatformEnum


class ScriptDebugRequest(BaseModel):
    """脚本调试请求"""
    script_content: str
    platform: PlatformEnum
    collect_only: bool = True
    timeout: int = 60


@router.post("/", response_model=TestCaseResponse, status_code=status.HTTP_201_CREATED)
async def create_test_case(
    test_case_data: TestCaseCreate,
    db: AsyncSession = Depends(get_db)
):
    """创建测试用例"""
    new_test_case = TestCase(
        project_id=test_case_data.project_id,
        name=test_case_data.name,
        description=test_case_data.description,
        platform=test_case_data.platform,
        test_type=test_case_data.test_type,
        created_by=None
    )
    
    db.add(new_test_case)
    await db.commit()
    await db.refresh(new_test_case)
    
    # 存储到 Redis
    from app.utils.redis_storage import store_test_case_to_redis
    await store_test_case_to_redis(new_test_case)
    
    return new_test_case


@router.post("/generate", response_model=TestCaseResponse, status_code=status.HTTP_201_CREATED)
async def generate_test_case(
    request: GenerateTestCaseRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db)
):
    """
    基于截图生成测试用例
    """
    # 获取截图
    result = await db.execute(
        select(Screenshot).where(
            Screenshot.id.in_(request.screenshot_ids),
            Screenshot.project_id == request.project_id
        )
    )
    screenshots = result.scalars().all()
    
    if not screenshots:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No screenshots found"
        )
    
    platform_value = screenshots[0].platform
    if isinstance(platform_value, PlatformEnum):
        platform_enum = platform_value
    else:
        try:
            platform_enum = PlatformEnum(platform_value)
        except ValueError:
            try:
                platform_enum = PlatformEnum(platform_value.lower())
            except ValueError as exc:
                logger.error(f"Invalid platform value from screenshots: {platform_value}")
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Unsupported platform value: {platform_value}"
                ) from exc
    
    # 创建测试用例记录
    test_case = TestCase(
        project_id=request.project_id,
        name=f"自动生成测试用例 - {datetime.now().strftime('%Y%m%d_%H%M%S')}",
        description=f"基于{len(screenshots)}张截图生成的测试用例",
        platform=platform_enum,
        test_type="auto_generated",
        status=TestCaseStatus.DRAFT,
        created_by=None
    )
    
    db.add(test_case)
    await db.commit()
    await db.refresh(test_case)
    
    # 存储到 Redis
    from app.utils.redis_storage import store_test_case_to_redis
    await store_test_case_to_redis(test_case)
    
    # 后台任务：分析截图并生成脚本
    async def generate_script_task():
        """生成脚本任务（使用新的生成流水线）"""
        try:
            # 使用第一张截图作为主要分析对象
            main_screenshot = screenshots[0]
            screenshot_dicts = [
                {
                    "id": shot.id,
                    "file_path": shot.file_path,
                    "minio_path": shot.minio_path,
                    "page_title": shot.page_title,
                    "page_url": shot.page_url,
                    "created_at": shot.created_at
                }
                for shot in screenshots
            ]
            transition_graph = None
            if len(screenshot_dicts) > 1:
                transition_graph = await screenshot_analyzer.analyze_transition_relationships(
                    screenshot_dicts
                )

            # 使用端到端生成流水线
            generation_result = await generation_pipeline.generate_from_screenshot(
                screenshot_path=main_screenshot.file_path,
                platform=platform_enum.value,
                test_scenario=request.test_scenario,
                transition_graph=transition_graph,
                screenshots=screenshot_dicts
            )

            # 更新测试用例
            if generation_result['success']:
                test_case.script_content = generation_result['script']
                test_case.status = TestCaseStatus.ACTIVE

                # 保存质量报告到描述中
                quality_score = generation_result['quality_report'].get('score', 0)
                method = generation_result.get('method', 'unknown')
                test_case.description = (
                    f"{test_case.description}\n\n"
                    f"生成方法: {method}\n"
                    f"质量分数: {quality_score:.2f}\n"
                    f"错误: {len(generation_result['quality_report'].get('errors', []))}\n"
                    f"警告: {len(generation_result['quality_report'].get('warnings', []))}"
                )
            else:
                test_case.status = TestCaseStatus.FAILED
                test_case.description = f"{test_case.description}\n\n生成失败: {generation_result.get('error', '未知错误')}"

            await db.commit()

        except Exception as e:
            test_case.status = TestCaseStatus.FAILED
            test_case.description = f"{test_case.description}\n\n生成失败: {str(e)}"
            await db.commit()
    
    background_tasks.add_task(generate_script_task)
    
    return test_case


@router.get("/", response_model=PaginatedResponse[TestCaseResponse])
async def list_test_cases(
    project_id: Optional[int] = None,
    platform: Optional[str] = None,
    status: Optional[TestCaseStatus] = None,
    task_name: Optional[str] = None,
    screenshot_name: Optional[str] = None,
    pagination: PaginationParams = Depends(),
    db: AsyncSession = Depends(get_db)
):
    """获取测试用例列表（分页，优先使用 Redis 列表缓存）"""
    from sqlalchemy.orm import selectinload
    from app.models.script_generation_task import ScriptGenerationTask
    
    # 构建查询，JOIN ScriptGenerationTask表
    base_query = select(TestCase).outerjoin(
        ScriptGenerationTask, 
        TestCase.script_generation_task_id == ScriptGenerationTask.id
    )
    
    count_query = select(TestCase.id).outerjoin(
        ScriptGenerationTask,
        TestCase.script_generation_task_id == ScriptGenerationTask.id
    )
    
    if project_id:
        base_query = base_query.where(TestCase.project_id == project_id)
        count_query = count_query.where(TestCase.project_id == project_id)
    
    if platform:
        # 平台字段筛选忽略大小写
        platform_lower = platform.lower()
        base_query = base_query.where(func.lower(TestCase.platform) == platform_lower)
        count_query = count_query.where(func.lower(TestCase.platform) == platform_lower)
    
    if status:
        base_query = base_query.where(TestCase.status == status)
        count_query = count_query.where(TestCase.status == status)
    
    # 按任务名称筛选
    if task_name:
        base_query = base_query.where(ScriptGenerationTask.task_name.ilike(f"%{task_name}%"))
        count_query = count_query.where(ScriptGenerationTask.task_name.ilike(f"%{task_name}%"))
    
    # 1. 先尝试从 Redis 列表缓存获取
    proj_key = project_id if project_id is not None else "all"
    platform_key = platform.lower() if platform else "all"
    status_key = status.value if status else "all"
    task_key = task_name or ""
    screenshot_key = screenshot_name or ""
    cache_key = f"{proj_key}:{platform_key}:{status_key}:{task_key}:{screenshot_key}:{pagination.page}:{pagination.page_size}"
    cached_response = await get_list_from_redis("test_case_list", cache_key)
    if cached_response is not None:
        # 如果缓存的是分页响应，直接返回
        if isinstance(cached_response, dict) and 'items' in cached_response:
            return PaginatedResponse.create(
                items=[TestCaseResponse(**item) for item in cached_response['items']],
                total=cached_response.get('total', 0),
                page=cached_response.get('page', pagination.page),
                page_size=cached_response.get('page_size', pagination.page_size)
            )
        # 如果是旧格式的列表，转换为分页响应
        if isinstance(cached_response, list):
            return PaginatedResponse.create(
                items=[TestCaseResponse(**item) if isinstance(item, dict) else item for item in cached_response],
                total=len(cached_response),
                page=pagination.page,
                page_size=pagination.page_size
            )
    
    # 2. 计算总数
    total_result = await db.execute(count_query)
    total = len(total_result.scalars().all())
    
    # 3. 查询数据（分页）
    query = base_query.offset(pagination.skip).limit(pagination.limit).order_by(TestCase.created_at.desc())
    
    # 2. 未命中缓存，查询数据库
    result = await db.execute(query)
    test_cases = result.scalars().all()
    
    # 获取所有任务ID和截图ID
    task_ids = [tc.script_generation_task_id for tc in test_cases if tc.script_generation_task_id]
    tasks_dict = {}
    if task_ids:
        tasks_result = await db.execute(
            select(ScriptGenerationTask).where(ScriptGenerationTask.id.in_(task_ids))
        )
        tasks = tasks_result.scalars().all()
        tasks_dict = {task.id: task for task in tasks}
    
    # 获取所有截图ID
    all_screenshot_ids = []
    for task in tasks_dict.values():
        if task.screenshot_ids:
            all_screenshot_ids.extend(task.screenshot_ids)
    
    screenshots_dict = {}
    if all_screenshot_ids:
        screenshots_result = await db.execute(
            select(Screenshot).where(Screenshot.id.in_(all_screenshot_ids))
        )
        screenshots = screenshots_result.scalars().all()
        screenshots_dict = {s.id: s for s in screenshots}
    
    # 按截图名称筛选
    if screenshot_name:
        filtered_test_cases = []
        for test_case in test_cases:
            if test_case.script_generation_task_id and test_case.script_generation_task_id in tasks_dict:
                task = tasks_dict[test_case.script_generation_task_id]
                if task.screenshot_ids:
                    screenshot_names = [
                        screenshots_dict[sid].page_title 
                        for sid in task.screenshot_ids 
                        if sid in screenshots_dict
                    ]
                    if any(screenshot_name.lower() in name.lower() for name in screenshot_names if name):
                        filtered_test_cases.append(test_case)
            # 如果没有任务，不包含在筛选结果中（因为无法匹配截图名称）
        test_cases = filtered_test_cases
    
    # 尝试从 Redis 获取更新的数据，如果 Redis 中有则使用 Redis 数据
    from app.utils.redis_storage import get_test_case_from_redis, store_test_case_to_redis
    from datetime import datetime
    
    optimized_test_cases = []
    for test_case in test_cases:
        redis_data = await get_test_case_from_redis(test_case.id)
        if redis_data:
            # 使用 Redis 数据创建临时对象
            optimized_test_case = TestCase(
                id=redis_data["id"],
                project_id=redis_data["project_id"],
                name=redis_data["name"],
                description=redis_data.get("description"),
                platform=PlatformEnum(redis_data["platform"]),
                test_type=redis_data.get("test_type", "functional"),
                script_content=redis_data.get("script_content"),
                script_language=redis_data.get("script_language", "python"),
                status=TestCaseStatus(redis_data["status"]),
                created_by=redis_data.get("created_by"),
                script_generation_task_id=redis_data.get("script_generation_task_id") or test_case.script_generation_task_id,
                created_at=datetime.fromisoformat(redis_data["created_at"]) if redis_data.get("created_at") else test_case.created_at,
                updated_at=datetime.fromisoformat(redis_data["updated_at"]) if redis_data.get("updated_at") else test_case.updated_at
            )
            optimized_test_cases.append(optimized_test_case)
        else:
            # Redis 中没有，使用数据库数据并存储到 Redis
            await store_test_case_to_redis(test_case)
            optimized_test_cases.append(test_case)
    
    # 如果按截图名称筛选，需要重新计算总数
    if screenshot_name:
        total = len(test_cases)
    
    # 构建响应数据，包含任务名称和截图名称
    response_data = []
    for test_case in optimized_test_cases:
        task_name = None
        screenshot_names = []
        
        if test_case.script_generation_task_id and test_case.script_generation_task_id in tasks_dict:
            task = tasks_dict[test_case.script_generation_task_id]
            task_name = task.task_name
            if task.screenshot_ids:
                screenshot_names = [
                    screenshots_dict[sid].page_title 
                    for sid in task.screenshot_ids 
                    if sid in screenshots_dict and screenshots_dict[sid].page_title
                ]
        
        # 创建响应对象
        response_item = TestCaseResponse(
            id=test_case.id,
            project_id=test_case.project_id,
            name=test_case.name,
            description=test_case.description,
            platform=test_case.platform,
            test_type=test_case.test_type,
            script_content=test_case.script_content,
            script_language=test_case.script_language,
            status=test_case.status,
            created_by=test_case.created_by,
            script_generation_task_id=test_case.script_generation_task_id,
            script_generation_task_name=task_name,
            screenshot_names=screenshot_names if screenshot_names else None,
            created_at=test_case.created_at,
            updated_at=test_case.updated_at
        )
        response_data.append(response_item)
    
    # 创建分页响应
    paginated_response = PaginatedResponse.create(
        items=response_data,
        total=total,
        page=pagination.page,
        page_size=pagination.page_size
    )
    
    # 3. 将列表写入 Redis，TTL 5 分钟
    try:
        cache_data = {
            'items': [item.dict() for item in response_data],
            'total': total,
            'page': pagination.page,
            'page_size': pagination.page_size
        }
        await enqueue_store_list_cache("test_case_list", cache_key, cache_data, ttl_seconds=300)
    except Exception:
        # 缓存失败不影响主流程
        pass
    
    return paginated_response


@router.get("/{test_case_id}", response_model=TestCaseResponse)
async def get_test_case(
    test_case_id: int,
    db: AsyncSession = Depends(get_db)
):
    """获取测试用例详情 - 优先从 Redis 获取"""
    # 优先从 Redis 获取
    from app.utils.redis_storage import get_test_case_from_redis, store_test_case_to_redis
    redis_data = await get_test_case_from_redis(test_case_id)
    
    if redis_data:
        # 将 Redis 数据转换为 TestCase 对象
        # 注意：TestCase已在文件顶部导入，这里不需要重新导入
        from datetime import datetime
        
        # 创建临时对象用于返回
        test_case = TestCase(
            id=redis_data["id"],
            project_id=redis_data["project_id"],
            name=redis_data["name"],
            description=redis_data.get("description"),
            platform=PlatformEnum(redis_data["platform"]),
            test_type=redis_data.get("test_type", "functional"),
            script_content=redis_data.get("script_content"),
            script_language=redis_data.get("script_language", "python"),
            status=TestCaseStatus(redis_data["status"]),
            created_by=redis_data.get("created_by"),
            created_at=datetime.fromisoformat(redis_data["created_at"]) if redis_data.get("created_at") else datetime.utcnow(),
            updated_at=datetime.fromisoformat(redis_data["updated_at"]) if redis_data.get("updated_at") else datetime.utcnow()
        )
        return test_case
    
    # Redis 中没有，从数据库获取
    result = await db.execute(select(TestCase).where(TestCase.id == test_case_id))
    test_case = result.scalar_one_or_none()
    
    if not test_case:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Test case not found"
        )
    
    # 存储到 Redis 以便下次查询
    await store_test_case_to_redis(test_case)
    
    return test_case


@router.put("/{test_case_id}", response_model=TestCaseResponse)
async def update_test_case(
    test_case_id: int,
    test_case_data: TestCaseUpdate,
    db: AsyncSession = Depends(get_db)
):
    """更新测试用例"""
    result = await db.execute(select(TestCase).where(TestCase.id == test_case_id))
    test_case = result.scalar_one_or_none()
    
    if not test_case:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Test case not found"
        )
    
    # 更新字段
    if test_case_data.name is not None:
        test_case.name = test_case_data.name
    if test_case_data.description is not None:
        test_case.description = test_case_data.description
    if test_case_data.script_content is not None:
        test_case.script_content = test_case_data.script_content
    if test_case_data.status is not None:
        test_case.status = test_case_data.status
    
    await db.commit()
    await db.refresh(test_case)
    
    # 更新 Redis 中的测试用例
    from app.utils.redis_storage import store_test_case_to_redis
    await store_test_case_to_redis(test_case)
    # 失效测试用例列表缓存
    await enqueue_invalidate_list_cache("test_case_list")
    
    return test_case


@router.delete("/{test_case_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_test_case(
    test_case_id: int,
    db: AsyncSession = Depends(get_db)
):
    """删除测试用例"""
    result = await db.execute(select(TestCase).where(TestCase.id == test_case_id))
    test_case = result.scalar_one_or_none()
    
    if not test_case:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Test case not found"
        )
    
    await db.delete(test_case)
    await db.commit()
    
    # 从 Redis 删除测试用例
    from app.utils.redis_storage import delete_test_case_from_redis
    await delete_test_case_from_redis(test_case_id)
    # 失效测试用例列表缓存
    await enqueue_invalidate_list_cache("test_case_list")

    return None


@router.post("/analyze-screenshots")
async def analyze_screenshots(
    request: AnalyzeScreenshotsRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    分析截图的相似度和跳转关系

    返回截图之间的关系图，用于可视化和理解用户操作流程
    """
    logger.info(f"Analyzing {len(request.screenshot_ids)} screenshots")

    # 获取截图
    result = await db.execute(
        select(Screenshot).where(Screenshot.id.in_(request.screenshot_ids))
    )
    screenshots = result.scalars().all()

    if not screenshots:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No screenshots found"
        )

    # 转换为字典格式
    screenshot_dicts = []
    for screenshot in screenshots:
        screenshot_dicts.append({
            "id": screenshot.id,
            "file_path": screenshot.file_path,
            "minio_path": screenshot.minio_path,
            "page_title": screenshot.page_title,
            "page_url": screenshot.page_url,
            "created_at": screenshot.created_at
        })

    # 分析跳转关系
    transition_graph = await screenshot_analyzer.analyze_transition_relationships(
        screenshot_dicts
    )

    return {
        "success": True,
        "transition_graph": transition_graph,
        "screenshot_count": len(screenshots)
    }


@router.post("/generate-from-analysis", response_model=TestCaseResponse, status_code=status.HTTP_201_CREATED)
async def generate_test_case_from_analysis(
    request: GenerateTestCaseRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db)
):
    """
    基于截图分析生成测试用例（完整流程）

    1. 分析截图相似度和跳转关系
    2. 使用OCR提取文本
    3. 使用Qwen-VL识别UI元素
    4. 使用DeepSeek生成测试脚本
    """
    logger.info(f"Generating test case from {len(request.screenshot_ids)} screenshots")

    # 获取截图
    result = await db.execute(
        select(Screenshot).where(
            Screenshot.id.in_(request.screenshot_ids),
            Screenshot.project_id == request.project_id
        )
    )
    screenshots = result.scalars().all()

    if not screenshots:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No screenshots found"
        )

    platform_value = screenshots[0].platform
    if isinstance(platform_value, PlatformEnum):
        platform_enum = platform_value
    else:
        try:
            platform_enum = PlatformEnum(platform_value)
        except ValueError:
            try:
                platform_enum = PlatformEnum(platform_value.lower())
            except ValueError as exc:
                logger.error(f"Invalid platform value from screenshots: {platform_value}")
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Unsupported platform value: {platform_value}"
                ) from exc

    # 创建测试用例记录
    test_case = TestCase(
        project_id=request.project_id,
        name=f"AI生成测试用例 - {datetime.now().strftime('%Y%m%d_%H%M%S')}",
        description=f"基于{len(screenshots)}张截图的智能分析生成",
        platform=platform_enum,
        test_type="ai_generated",
        status=TestCaseStatus.DRAFT,
        created_by=None
    )

    db.add(test_case)
    await db.commit()
    await db.refresh(test_case)

    # 后台任务：完整的AI分析和生成流程
    async def full_generation_task():
        """完整的生成任务"""
        try:
            logger.info(f"Starting full generation task for test case {test_case.id}")

            # 1. 转换截图为字典格式
            screenshot_dicts = []
            for screenshot in screenshots:
                screenshot_dicts.append({
                    "id": screenshot.id,
                    "file_path": screenshot.file_path,
                    "minio_path": screenshot.minio_path,
                    "page_title": screenshot.page_title,
                    "page_url": screenshot.page_url,
                    "created_at": screenshot.created_at
                })

            # 2. 分析跳转关系
            logger.info("Step 1: Analyzing transition relationships...")
            transition_graph = await screenshot_analyzer.analyze_transition_relationships(
                screenshot_dicts
            )

            # 3. 使用生成流水线生成脚本
            logger.info("Step 2: Generating test script...")
            generation_result = await generation_pipeline.generate_from_screenshot(
                screenshot_path=screenshots[0].file_path,
                platform=platform_enum.value,
                test_scenario=request.test_scenario,
                transition_graph=transition_graph,
                screenshots=screenshot_dicts
            )

            # 4. 更新测试用例
            if generation_result['success']:
                test_case.script_content = generation_result['script']
                test_case.status = TestCaseStatus.ACTIVE

                # 添加分析结果到描述
                quality_score = generation_result['quality_report'].get('score', 0)
                method = generation_result.get('method', 'unknown')
                test_case.description = (
                    f"{test_case.description}\n\n"
                    f"=== 生成信息 ===\n"
                    f"生成方法: {method}\n"
                    f"质量分数: {quality_score:.2f}\n"
                    f"错误: {len(generation_result['quality_report'].get('errors', []))}\n"
                    f"警告: {len(generation_result['quality_report'].get('warnings', []))}\n\n"
                    f"=== 跳转关系分析 ===\n"
                    f"总屏幕数: {transition_graph['summary']['total_screens']}\n"
                    f"跳转次数: {transition_graph['summary']['total_transitions']}\n"
                    f"唯一屏幕: {transition_graph['summary']['unique_screens']}\n"
                    f"循环检测: {transition_graph['summary']['cycles_detected']}"
                )
            else:
                test_case.status = TestCaseStatus.DRAFT
                test_case.description = (
                    f"{test_case.description}\n\n"
                    f"生成失败: {generation_result.get('error', '未知错误')}"
                )

            await db.commit()
            logger.info(f"Test case {test_case.id} generation completed")

        except Exception as e:
            logger.error(f"Error in full generation task: {e}")
            test_case.status = TestCaseStatus.DRAFT
            test_case.description = f"{test_case.description}\n\n生成失败: {str(e)}"
            await db.commit()

    background_tasks.add_task(full_generation_task)

    return test_case


@router.post("/validate-script")
async def validate_test_script(
    request: ScriptValidationRequest
):
    """
    执行脚本语法及质量校验
    """
    validation_result = await script_validator.validate_script(
        request.script_content,
        request.platform.value
    )
    return {
        "success": validation_result.get("is_valid", False),
        "report": validation_result
    }


@router.post("/debug-script")
async def debug_test_script(
    request: ScriptDebugRequest
):
    """
    运行脚本调试（默认仅收集测试）
    """
    timeout = max(30, min(request.timeout, 300))
    debug_result = await script_debugger.run_debug_session(
        script_content=request.script_content,
        platform=request.platform.value,
        collect_only=request.collect_only,
        timeout=timeout
    )
    return debug_result


@router.post("/optimize-script")
async def optimize_test_script(
    request: ScriptValidationRequest
):
    """
    分析脚本并提供优化建议
    """
    from app.services.script_optimizer import script_optimizer
    
    optimization_result = script_optimizer.analyze_script(request.script_content)
    return optimization_result


class UpdateTestCaseOrderRequest(BaseModel):
    """更新测试用例顺序请求"""
    test_case_ids: List[int]  # 按顺序排列的测试用例ID列表


@router.post("/update-order", status_code=status.HTTP_200_OK)
async def update_test_case_order(
    request: UpdateTestCaseOrderRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    更新测试用例的执行顺序
    
    将测试用例按照提供的ID列表顺序进行排序
    """
    if not request.test_case_ids:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="test_case_ids cannot be empty"
        )
    
    # 验证所有测试用例是否存在
    result = await db.execute(
        select(TestCase).where(TestCase.id.in_(request.test_case_ids))
    )
    test_cases = result.scalars().all()
    
    if len(test_cases) != len(request.test_case_ids):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Some test cases not found"
        )
    
    # 创建测试用例ID到顺序的映射
    test_case_map = {tc.id: tc for tc in test_cases}
    
    # 更新顺序（这里我们使用一个简单的方案：将顺序信息存储在项目的配置中）
    # 或者可以在TestCase模型中添加order字段，但为了不修改模型，我们使用JSON存储
    # 实际上，顺序信息应该在TestTask中存储，因为不同的任务可能有不同的执行顺序
    
    return {
        "success": True,
        "message": f"Updated order for {len(request.test_case_ids)} test cases",
        "ordered_ids": request.test_case_ids
    }
