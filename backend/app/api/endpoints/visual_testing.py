"""
纯图形界面测试API端点
"""
from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
from datetime import datetime

from app.core.database import get_db
from app.models.user import User
from app.models.project import PlatformEnum
from app.core.visual_ui_tester import visual_ui_tester

router = APIRouter()


class VisualTestRequest(BaseModel):
    """视觉测试请求模型"""
    project_id: int
    platform: PlatformEnum
    test_config: Dict[str, Any]
    screenshot_id: Optional[int] = None


class VisualTestResponse(BaseModel):
    """视觉测试响应模型"""
    test_id: str
    test_name: str
    success: bool
    overall_score: float
    layout_validation: Dict[str, Any]
    color_validation: Dict[str, Any]
    icon_validation: Dict[str, Any]
    visual_consistency: Dict[str, Any]
    responsive_design: Dict[str, Any]
    errors: List[str]
    warnings: List[str]
    timestamp: str


@router.post("/test", response_model=VisualTestResponse)
async def run_visual_test(
    request: VisualTestRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db)
):
    """
    执行纯图形界面测试
    """
    from app.services.web_automation import web_automation_service
    from app.services.android_automation import android_automation_service
    from playwright.async_api import async_playwright
    
    test_id = f"visual_test_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    
    # 创建平台处理器
    platform_handler = None
    browser = None
    page = None
    
    try:
        if request.platform == PlatformEnum.WEB:
            # 使用 Playwright 创建浏览器和页面
            playwright = await async_playwright().start()
            browser = await playwright.chromium.launch(headless=True)
            context = await browser.new_context(viewport={"width": 1920, "height": 1080})
            page = await context.new_page()
            
            # 如果有URL配置，导航到该URL
            if request.test_config.get('url'):
                await page.goto(request.test_config['url'])
                await page.wait_for_load_state("networkidle")
            
            platform_handler = type('PlatformHandler', (), {
                'page': page,
                'platform': 'web'
            })()
        elif request.platform == PlatformEnum.ANDROID:
            # Android平台需要设备连接，这里创建一个模拟的处理器
            # 实际使用时需要连接真实的Android设备
            platform_handler = type('PlatformHandler', (), {
                'driver': None,  # 需要实际的Appium driver
                'platform': 'android'
            })()
            raise HTTPException(
                status_code=status.HTTP_501_NOT_IMPLEMENTED,
                detail="Android平台视觉测试需要设备连接，暂未实现"
            )
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"不支持的平台: {request.platform}"
            )
        
        # 执行视觉测试
        test_result = await visual_ui_tester.test_graphical_interface(
            platform_handler,
            request.test_config
        )
        
        return VisualTestResponse(
            test_id=test_id,
            test_name=test_result.get('test_name', '图形界面测试'),
            success=test_result.get('success', False),
            overall_score=test_result.get('overall_score', 0),
            layout_validation=test_result.get('layout_validation', {}),
            color_validation=test_result.get('color_validation', {}),
            icon_validation=test_result.get('icon_validation', {}),
            visual_consistency=test_result.get('visual_consistency', {}),
            responsive_design=test_result.get('responsive_design', {}),
            errors=test_result.get('errors', []),
            warnings=test_result.get('warnings', []),
            timestamp=test_result.get('timestamp', datetime.now().isoformat())
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"视觉测试执行失败: {str(e)}"
        )
    finally:
        # 清理资源
        if page:
            await page.close()
        if browser:
            await browser.close()


@router.get("/history")
async def get_visual_test_history(
    limit: int = 10
):
    """
    获取视觉测试历史
    """
    history = visual_ui_tester.test_history[-limit:]
    return {
        'history': history,
        'total': len(visual_ui_tester.test_history)
    }


