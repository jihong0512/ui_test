"""
FastAPI主应用
"""
from fastapi import FastAPI, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from contextlib import asynccontextmanager
from loguru import logger

from app.core.config import settings
from app.core.database import init_db
from app.api import api_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    # 启动时执行
    logger.info("Starting application...")
    try:
        await init_db()
        logger.info("Database initialized successfully")
    except Exception as e:
        logger.error(f"Failed to initialize database: {e}")
    
    yield
    
    # 关闭时执行
    logger.info("Shutting down application...")


# 创建FastAPI应用
app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="基于AI的智能UI自动化测试平台",
    lifespan=lifespan,
)

# 配置CORS
# 注意：当 allow_credentials=True 时，不能使用 allow_origins=["*"]
# 必须明确指定允许的源
cors_origins = settings.BACKEND_CORS_ORIGINS if settings.BACKEND_CORS_ORIGINS else [
    "http://localhost:3009",
    "http://localhost:3001",
    "http://localhost:3000",
    "http://127.0.0.1:3009",
    "http://127.0.0.1:3001",
    "http://127.0.0.1:3000",
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=True,  # 允许携带凭证
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["*"],
)


@app.get("/")
async def root():
    """根路径"""
    return {
        "message": "Welcome to UI Test Platform API",
        "version": settings.APP_VERSION,
        "docs": "/docs",
    }


@app.get("/health")
async def health_check():
    """健康检查"""
    return {"status": "healthy"}


# 注册API路由
app.include_router(api_router, prefix="/api/v1")


def get_cors_headers(request: Request) -> dict:
    """获取CORS响应头"""
    origin = request.headers.get("origin")
    cors_origins = settings.BACKEND_CORS_ORIGINS if settings.BACKEND_CORS_ORIGINS else [
        "http://localhost:3009",
        "http://localhost:3001",
        "http://localhost:3000",
        "http://127.0.0.1:3009",
        "http://127.0.0.1:3001",
        "http://127.0.0.1:3000",
    ]
    
    headers = {}
    if origin and origin in cors_origins:
        headers["Access-Control-Allow-Origin"] = origin
        headers["Access-Control-Allow-Credentials"] = "true"
        headers["Access-Control-Allow-Methods"] = "*"
        headers["Access-Control-Allow-Headers"] = "*"
    
    return headers


# HTTP异常处理（401, 404等）
@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    """HTTP异常处理器"""
    from app.services.user_friendly_error_handler import user_friendly_error_handler
    
    headers = get_cors_headers(request)
    
    # 如果detail是字典，直接使用；否则格式化为用户友好消息
    if isinstance(exc.detail, dict):
        content = exc.detail
    else:
        # 尝试格式化错误消息
        try:
            error_info = user_friendly_error_handler.format_error(
                exc,
                include_technical=settings.DEBUG
            )
            content = error_info
        except:
            content = {"detail": exc.detail}
    
    return JSONResponse(
        status_code=exc.status_code,
        content=content,
        headers=headers
    )


# 全局异常处理（使用用户友好的错误处理）
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """全局异常处理器"""
    from app.services.user_friendly_error_handler import user_friendly_error_handler
    from app.services.sensitive_data_manager import sensitive_data_manager
    
    # 记录错误（掩码敏感信息）
    error_message = str(exc)
    try:
        masked_message = sensitive_data_manager.mask_in_logs(error_message)
        logger.error(f"Global exception: {masked_message}")
    except Exception as log_error:
        # 如果日志格式化失败，使用安全的方式记录
        logger.error("Global exception: [Logging error - type: {}]".format(type(exc).__name__))
        logger.error("Original error details: " + repr(str(exc))[:100] + "...")
    
    if settings.DEBUG:
        import traceback
        logger.error(f"Traceback: {traceback.format_exc()}")
    
    headers = get_cors_headers(request)
    
    # 使用用户友好的错误处理
    error_info = user_friendly_error_handler.format_error(
        exc,
        include_technical=settings.DEBUG
    )
    
    return JSONResponse(
        status_code=500,
        content=error_info,
        headers=headers
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.DEBUG
    )

