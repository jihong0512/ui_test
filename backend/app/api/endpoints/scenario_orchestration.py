"""
场景编排和执行API端点
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel
from typing import List, Optional, Dict, Any

from app.core.database import get_db
from app.models.user import User
from app.models.test_case import TestCase
from app.core.scenario_orchestration_engine import scenario_orchestration_engine

router = APIRouter()


class OrchestrateExecutionRequest(BaseModel):
    """编排执行请求模型"""
    scenario_names: List[str]
    execution_config: Dict[str, Any] = {
        'execution_mode': 'sequential',  # sequential, parallel, dependency_based
        'max_retries': 3
    }


class OrchestrateExecutionResponse(BaseModel):
    """编排执行响应模型"""
    success: bool
    execution_plan: Dict[str, Any]
    execution_results: List[Dict[str, Any]]
    consolidated_results: Dict[str, Any]
    execution_time: float
    timestamp: str


class CreateScenarioFromTestsRequest(BaseModel):
    """从测试用例创建场景请求模型"""
    name: str
    description: Optional[str] = None
    test_case_ids: List[int]
    scenario_config: Dict[str, Any] = {}


@router.post("/orchestrate", response_model=OrchestrateExecutionResponse)
async def orchestrate_execution(
    request: OrchestrateExecutionRequest,
):
    """
    编排和执行测试场景
    """
    from app.core.test_case_organizer import scenario_manager
    
    # 获取场景
    scenarios = []
    for scenario_name in request.scenario_names:
        scenario = await scenario_manager.get_scenario(scenario_name)
        if not scenario:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"场景不存在: {scenario_name}"
            )
        scenarios.append(scenario)
    
    if not scenarios:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="没有可执行的场景"
        )
    
    # 定义场景执行函数
    async def scenario_executor(scenario, execution_config):
        """场景执行函数"""
        # 这里应该调用实际的场景执行逻辑
        # 简化实现
        return {
            'scenario_name': scenario.get('name', '未知'),
            'success': True,
            'execution_time': 1.0,
            'test_results': []
        }
    
    # 执行编排
    result = await scenario_orchestration_engine.orchestrate_test_execution(
        scenarios,
        request.execution_config,
        scenario_executor
    )
    
    return OrchestrateExecutionResponse(
        success=result.get('success', False),
        execution_plan=result.get('execution_plan', {}),
        execution_results=result.get('execution_results', []),
        consolidated_results=result.get('consolidated_results', {}),
        execution_time=result.get('execution_time', 0),
        timestamp=result.get('timestamp', '')
    )


@router.post("/scenarios/create", response_model=Dict[str, Any])
async def create_scenario_from_tests(
    request: CreateScenarioFromTestsRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    从测试用例创建场景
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
            'platform': tc.platform.value
        }
        for tc in test_cases
    ]
    
    # 创建场景
    scenario_config = {
        **request.scenario_config,
        'name': request.name,
        'description': request.description
    }
    
    scenario = await scenario_orchestration_engine.create_scenario_from_test_cases(
        test_case_dicts,
        scenario_config
    )
    
    return scenario


@router.get("/history")
async def get_execution_history(
    limit: int = 10,
):
    """
    获取执行历史
    """
    history = await scenario_orchestration_engine.get_execution_history(limit)
    return {
        'history': history,
        'total': len(scenario_orchestration_engine.execution_history)
    }













