"""
测试用例组织和编排API端点
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel
from typing import List, Optional, Dict, Any

from app.core.database import get_db
from app.models.user import User
from app.models.test_case import TestCase
from app.models.project import PlatformEnum
from app.core.test_case_organizer import (
    test_case_organizer,
    scenario_manager,
    dependency_analyzer
)

router = APIRouter()


class OrganizeTestCasesRequest(BaseModel):
    """组织测试用例请求模型"""
    test_case_ids: List[int]
    organization_strategy: str = "functional"  # functional, user_flow, risk, page, llm_smart


class OrganizeTestCasesResponse(BaseModel):
    """组织测试用例响应模型"""
    organization_strategy: str
    organized_groups: Dict[str, List[Dict[str, Any]]]
    dependency_analysis: Dict[str, Any]
    total_tests: int
    group_count: int


class CreateScenarioRequest(BaseModel):
    """创建场景请求模型"""
    name: str
    description: Optional[str] = None
    test_case_ids: List[int]
    scenario_config: Dict[str, Any] = {}


class ScenarioResponse(BaseModel):
    """场景响应模型"""
    name: str
    description: Optional[str]
    test_cases: List[Dict[str, Any]]
    execution_order: List[Dict[str, Any]]
    created_at: str
    config: Dict[str, Any]


@router.post("/organize", response_model=OrganizeTestCasesResponse)
async def organize_test_cases(
    request: OrganizeTestCasesRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    组织测试用例
    """
    # 获取测试用例
    result = await db.execute(
        select(TestCase).where(TestCase.id.in_(request.test_case_ids))
    )
    test_cases = result.scalars().all()
    
    if not test_cases:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="未找到测试用例"
        )
    
    # 转换为字典格式
    test_case_dicts = [
        {
            'id': tc.id,
            'name': tc.name,
            'description': tc.description,
            'script_content': tc.script_content,
            'platform': tc.platform.value,
            'test_type': tc.test_type,
            'metadata': {}
        }
        for tc in test_cases
    ]
    
    # 组织测试用例
    organization_result = await test_case_organizer.organize_generated_test_cases(
        test_case_dicts,
        request.organization_strategy
    )
    
    return OrganizeTestCasesResponse(
        organization_strategy=organization_result.get('organization_strategy', 'functional'),
        organized_groups=organization_result.get('organized_groups', {}),
        dependency_analysis=organization_result.get('dependency_analysis', {}),
        total_tests=organization_result.get('total_tests', 0),
        group_count=organization_result.get('group_count', 0)
    )


@router.post("/scenarios", response_model=ScenarioResponse)
async def create_scenario(
    request: CreateScenarioRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    创建端到端场景
    """
    # 获取测试用例
    result = await db.execute(
        select(TestCase).where(TestCase.id.in_(request.test_case_ids))
    )
    test_cases = result.scalars().all()
    
    if not test_cases:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="未找到测试用例"
        )
    
    # 转换为字典格式
    test_case_dicts = [
        {
            'id': tc.id,
            'name': tc.name,
            'description': tc.description,
            'script_content': tc.script_content,
            'platform': tc.platform.value,
            'test_type': tc.test_type
        }
        for tc in test_cases
    ]
    
    # 创建场景
    scenario_config = {
        **request.scenario_config,
        'name': request.name,
        'description': request.description
    }
    
    scenario = await scenario_manager.create_end_to_end_scenario(
        test_case_dicts,
        scenario_config
    )
    
    return ScenarioResponse(
        name=scenario.get('name', ''),
        description=scenario.get('description'),
        test_cases=scenario.get('test_cases', []),
        execution_order=scenario.get('execution_order', []),
        created_at=scenario.get('created_at', ''),
        config=scenario.get('config', {})
    )


@router.get("/scenarios", response_model=List[ScenarioResponse])
async def list_scenarios(
):
    """
    列出所有场景
    """
    scenarios = await scenario_manager.list_scenarios()
    
    return [
        ScenarioResponse(
            name=s.get('name', ''),
            description=s.get('description'),
            test_cases=s.get('test_cases', []),
            execution_order=s.get('execution_order', []),
            created_at=s.get('created_at', ''),
            config=s.get('config', {})
        )
        for s in scenarios
    ]


@router.get("/scenarios/{scenario_name}", response_model=ScenarioResponse)
async def get_scenario(
    scenario_name: str,
):
    """
    获取场景详情
    """
    scenario = await scenario_manager.get_scenario(scenario_name)
    
    if not scenario:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="场景不存在"
        )
    
    return ScenarioResponse(
        name=scenario.get('name', ''),
        description=scenario.get('description'),
        test_cases=scenario.get('test_cases', []),
        execution_order=scenario.get('execution_order', []),
        created_at=scenario.get('created_at', ''),
        config=scenario.get('config', {})
    )


@router.post("/analyze-dependencies")
async def analyze_dependencies(
    test_case_ids: List[int],
    db: AsyncSession = Depends(get_db)
):
    """
    分析测试用例依赖关系
    """
    # 获取测试用例
    result = await db.execute(
        select(TestCase).where(TestCase.id.in_(test_case_ids))
    )
    test_cases = result.scalars().all()
    
    if not test_cases:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="未找到测试用例"
        )
    
    # 转换为字典格式
    test_case_dicts = [
        {
            'id': tc.id,
            'name': tc.name,
            'description': tc.description,
            'script_content': tc.script_content,
            'platform': tc.platform.value
        }
        for tc in test_cases
    ]
    
    # 分析依赖
    dep_analysis = await dependency_analyzer.analyze_dependencies(test_case_dicts)
    
    return dep_analysis













