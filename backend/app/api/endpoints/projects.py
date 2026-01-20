"""
项目管理API端点
"""
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.encoders import jsonable_encoder
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, delete
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
from datetime import datetime

from app.core.database import get_db
from app.core.pagination import MAX_LIST_LIMIT
from app.models.user import User
from app.models.project import Project, PlatformEnum
from app.utils.redis_storage import (
    get_list_from_redis,
    enqueue_store_list_cache,
    enqueue_invalidate_list_cache,
)

router = APIRouter()


class ProjectCreate(BaseModel):
    """项目创建模型"""
    name: str
    description: Optional[str] = None
    platform: PlatformEnum
    config: Optional[Dict[str, Any]] = None


class ProjectUpdate(BaseModel):
    """项目更新模型"""
    name: Optional[str] = None
    description: Optional[str] = None
    config: Optional[Dict[str, Any]] = None


class ProjectResponse(BaseModel):
    """项目响应模型"""
    id: int
    name: str
    description: Optional[str]
    platform: PlatformEnum
    config: Optional[Dict[str, Any]]
    created_by: Optional[int]
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


@router.post("/", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
async def create_project(
    project_data: ProjectCreate,
    db: AsyncSession = Depends(get_db)
):
    """创建新项目"""
    try:
        # 检查项目名称是否已存在
        existing_project = await db.execute(
            select(Project).where(Project.name == project_data.name)
        )
        if existing_project.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"项目名称 '{project_data.name}' 已存在，请使用其他名称"
            )
        
        new_project = Project(
            name=project_data.name,
            description=project_data.description,
            platform=project_data.platform,
            config=project_data.config or {},
            created_by=None
        )
        
        db.add(new_project)
        await db.commit()
        await db.refresh(new_project)
        
        # 同步失效项目列表缓存，确保前端刷新时获取最新数据
        await enqueue_invalidate_list_cache("project_list", fire_and_forget=False)
        
        return new_project
    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"创建项目失败: {str(e)}"
        )


@router.get("/", response_model=List[ProjectResponse])
async def list_projects(
    platform: Optional[str] = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=MAX_LIST_LIMIT),
    db: AsyncSession = Depends(get_db)
):
    """获取项目列表（支持分页，优先使用 Redis 列表缓存）"""
    query = select(Project)
    
    if platform:
        # 平台字段筛选忽略大小写
        platform_lower = platform.lower()
        query = query.where(func.lower(Project.platform) == platform_lower)
    
    query = query.offset(skip).limit(limit).order_by(Project.created_at.desc())
    
    # 1. 先尝试从 Redis 列表缓存获取
    platform_key = platform.lower() if platform else "all"
    cache_key = f"{platform_key}:{skip}:{limit}"
    cached_projects = await get_list_from_redis("project_list", cache_key)
    if cached_projects is not None:
        return cached_projects
    
    # 2. 未命中缓存，查询数据库
    result = await db.execute(query)
    projects = result.scalars().all()
    
    # 3. 将结果序列化后写入 Redis，TTL 5 分钟
    projects_data = jsonable_encoder(projects)
    await enqueue_store_list_cache("project_list", cache_key, projects_data, ttl_seconds=300)
    
    return projects


@router.get("/{project_id}", response_model=ProjectResponse)
async def get_project(
    project_id: int,
    db: AsyncSession = Depends(get_db)
):
    """获取项目详情"""
    result = await db.execute(select(Project).where(Project.id == project_id))
    project = result.scalar_one_or_none()
    
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found"
        )
    
    return project


@router.put("/{project_id}", response_model=ProjectResponse)
async def update_project(
    project_id: int,
    project_data: ProjectUpdate,
    db: AsyncSession = Depends(get_db)
):
    """更新项目"""
    result = await db.execute(select(Project).where(Project.id == project_id))
    project = result.scalar_one_or_none()
    
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found"
        )
    
    # 更新字段
    if project_data.name is not None:
        project.name = project_data.name
    if project_data.description is not None:
        project.description = project_data.description
    if project_data.config is not None:
        project.config = project_data.config
    
    await db.commit()
    await db.refresh(project)
    
    # 同步失效项目列表缓存，确保前端刷新时获取最新数据
    await enqueue_invalidate_list_cache("project_list", fire_and_forget=False)
    
    return project


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_project(
    project_id: int,
    db: AsyncSession = Depends(get_db)
):
    """删除项目"""
    result = await db.execute(select(Project).where(Project.id == project_id))
    project = result.scalar_one_or_none()
    
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"项目不存在 (ID: {project_id})，可能已被删除"
        )
    
    # 使用 delete 语句删除
    await db.execute(delete(Project).where(Project.id == project_id))
    await db.commit()
    
    # 同步失效项目列表缓存，确保前端刷新时获取最新数据
    await enqueue_invalidate_list_cache("project_list", fire_and_forget=False)
    
    return None
