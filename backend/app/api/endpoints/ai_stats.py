"""
AI模型使用统计API端点
"""
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from typing import Dict, Any
from datetime import datetime

from app.models.user import User
from app.ai.cost_controller import cost_controller
from app.ai.templates import get_available_templates

router = APIRouter()


class UsageStatsResponse(BaseModel):
    """使用统计响应模型"""
    qwen_vl_daily: int
    qwen_vl_hourly: int
    deepseek_tokens_daily: int
    deepseek_tokens_hourly: int
    limits: Dict[str, int]
    timestamp: str


class TemplatesResponse(BaseModel):
    """模板列表响应模型"""
    templates: Dict[str, Dict[str, str]]


@router.get("/usage", response_model=UsageStatsResponse)
async def get_ai_usage_stats(
):
    """
    获取AI模型使用统计
    """
    stats = await cost_controller.get_usage_stats()
    
    return UsageStatsResponse(
        qwen_vl_daily=stats.get('qwen_vl_daily', 0),
        qwen_vl_hourly=stats.get('qwen_vl_hourly', 0),
        deepseek_tokens_daily=stats.get('deepseek_tokens_daily', 0),
        deepseek_tokens_hourly=stats.get('deepseek_tokens_hourly', 0),
        limits=stats.get('limits', {}),
        timestamp=datetime.now().isoformat()
    )


@router.post("/usage/reset")
async def reset_ai_usage(
    scope: str = "all",
):
    """
    重置AI模型使用统计
    
    Args:
        scope: 重置范围 (all/daily/hourly)
    """
    if scope not in ["all", "daily", "hourly"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid scope. Must be 'all', 'daily', or 'hourly'"
        )
    
    await cost_controller.reset_usage(scope)
    
    return {
        "message": f"Usage stats reset successfully: {scope}",
        "timestamp": datetime.now().isoformat()
    }


@router.get("/templates", response_model=TemplatesResponse)
async def get_test_templates(
):
    """
    获取可用的测试模板列表
    """
    templates = get_available_templates()
    
    return TemplatesResponse(templates=templates)


@router.get("/health")
async def check_ai_health(
):
    """
    检查AI服务健康状态
    """
    health_status = {
        "qwen_vl_available": await cost_controller.can_use_qwen_vl(),
        "deepseek_available": await cost_controller.can_use_deepseek(1000),
        "timestamp": datetime.now().isoformat()
    }
    
    return health_status

