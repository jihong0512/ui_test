"""
API路由模块
"""
from fastapi import APIRouter
from app.api.endpoints import (
    auth,
    projects,
    screenshots,
    test_cases,
    test_tasks,
    test_reports,
    ai_stats,
    visual_testing,
    distributed_execution,
    test_organization,
    scenario_orchestration,
    script_generation,
    scenario_script_generation,  # 新增：场景化脚本生成
    debug,
    automation,  # 新增：自动化遍历
    screenshot_recognition,  # 新增：截图识别
    websocket,  # 新增：WebSocket实时推送
    batch_operations,  # 新增：批量操作
    devices,
)

api_router = APIRouter()

# 注册各个端点路由
api_router.include_router(auth.router, prefix="/auth", tags=["认证"])
api_router.include_router(projects.router, prefix="/projects", tags=["项目"])
api_router.include_router(screenshots.router, prefix="/screenshots", tags=["截图"])
api_router.include_router(test_cases.router, prefix="/test-cases", tags=["测试用例"])
api_router.include_router(test_tasks.router, prefix="/test-tasks", tags=["测试任务"])
api_router.include_router(test_reports.router, prefix="/test-reports", tags=["测试报告"])
api_router.include_router(ai_stats.router, prefix="/ai", tags=["AI统计"])

# 新功能API路由
api_router.include_router(visual_testing.router, prefix="/visual-testing", tags=["纯图形界面测试"])
api_router.include_router(distributed_execution.router, prefix="/distributed-execution", tags=["多设备并行测试"])
api_router.include_router(test_organization.router, prefix="/test-organization", tags=["测试用例组织"])
api_router.include_router(scenario_orchestration.router, prefix="/scenario-orchestration", tags=["场景编排"])
api_router.include_router(script_generation.router, prefix="/script-generation", tags=["脚本生成任务"])
api_router.include_router(scenario_script_generation.router, prefix="/scenario-script-generation", tags=["场景化脚本生成"])
api_router.include_router(debug.router, prefix="/debug", tags=["调试"])
# 隐藏自动化遍历功能入口
# api_router.include_router(automation.router, prefix="/automation", tags=["自动化遍历"])
api_router.include_router(screenshot_recognition.router, prefix="/screenshot-recognition", tags=["截图识别"])
api_router.include_router(websocket.router, prefix="/ws", tags=["WebSocket"])
api_router.include_router(batch_operations.router, prefix="/batch", tags=["批量操作"])
api_router.include_router(devices.router, prefix="/devices", tags=["设备"])
