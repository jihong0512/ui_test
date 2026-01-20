"""
应用配置模块
"""
from typing import Optional, List
from pydantic_settings import BaseSettings
from pydantic import Field, field_validator


class Settings(BaseSettings):
    """应用配置"""
    
    # 应用基础配置
    APP_NAME: str = "UI智能自动化测试平台"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = True
    
    # 数据库配置
    DATABASE_URL: str = Field(
        default="mysql+aiomysql://root:123456@localhost:3312/uitest",
        description="数据库连接URL"
    )
    
    # Redis配置
    REDIS_URL: str = Field(
        default="redis://:redis123456@localhost:6385/0",
        description="Redis连接URL"
    )
    
    # ChromaDB配置
    CHROMADB_COLLECTION_NAME: str = Field(
        default="ui_screen_embeddings",
        description="ChromaDB集合名称"
    )
    CHROMADB_PERSIST_DIRECTORY: Optional[str] = Field(
        default="./storage/chromadb",
        description="ChromaDB持久化目录（None表示内存模式）"
    )
    
    # MinIO配置
    MINIO_ENDPOINT: str = Field(default="uitest_minio:9000", description="MinIO端点")
    MINIO_PUBLIC_ENDPOINT: Optional[str] = Field(
        default="http://localhost:9018",
        description="MinIO对外访问端点"
    )
    MINIO_ACCESS_KEY: str = Field(default="minioadmin", description="MinIO访问密钥")
    MINIO_SECRET_KEY: str = Field(default="minioadmin123456", description="MinIO密钥")
    MINIO_BUCKET: str = Field(default="uitest-screenshots", description="MinIO存储桶")
    MINIO_SECURE: bool = Field(default=False, description="是否使用HTTPS")
    LOCAL_SCREENSHOT_DIR: str = Field(
        default="./storage/uploads",
        description="本地截图存储目录"
    )
    
    # Neo4j配置
    NEO4J_URI: str = Field(
        default="bolt://localhost:7688",
        description="Neo4j连接URI"
    )
    NEO4J_USER: str = Field(
        default="neo4j",
        description="Neo4j用户名"
    )
    NEO4J_PASSWORD: str = Field(
        default="uitest123456",
        description="Neo4j密码"
    )
    
    # JWT配置
    SECRET_KEY: str = Field(
        default="your-secret-key-change-in-production",
        description="JWT密钥"
    )
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7  # 7天
    
    # CORS配置
    BACKEND_CORS_ORIGINS: List[str] = [
        "http://localhost:3009",
        "http://localhost:3001",
        "http://localhost:3000",
        "http://127.0.0.1:3009",
        "http://127.0.0.1:3001",
        "http://127.0.0.1:3000",
    ]
    
    # 阿里云DashScope配置 - Qwen模型
    QWEN_BASE_URL: str = Field(
        default="https://dashscope.aliyuncs.com/compatible-mode/v1",
        description="阿里云DashScope API基础URL"
    )
    QWEN_API_KEY: str = Field(
        default="sk-5233a3a4b1a24426b6846a432794bbe2",
        description="阿里云Qwen API密钥"
    )

    # AI模型配置 - DeepSeek（用于生成自动化测试脚本）
    DEEPSEEK_API_KEY: str = Field(
        default="sk-17b5e31edb184225bae35b89d22c2dca",
        description="DeepSeek API密钥"
    )
    DEEPSEEK_BASE_URL: str = Field(
        default="https://api.deepseek.com/v1",
        description="DeepSeek API基础URL"
    )

    # Vision模型配置
    VISION_MODEL: str = Field(
        default="qwen-vl-plus",
        description="视觉分析模型名称"
    )
    OCR_MODEL: str = Field(
        default="qwen-vl-ocr",
        description="OCR识别模型名称"
    )

    # 嵌入模型配置
    EMBEDDING_MODEL: str = Field(
        default="qwen2.5-vl-embedding",
        description="嵌入模型名称 (使用qwen2.5-vl-embedding支持多模态)"
    )

    # 重排序模型配置
    RERANK_MODEL: str = Field(
        default="qwen3-rerank",
        description="重排序模型名称"
    )

    # 兼容性配置
    OPENAI_BASE_URL: str = Field(
        default="https://dashscope.aliyuncs.com/compatible-mode/v1",
        description="OpenAI兼容API基础URL（指向阿里云）"
    )
    OPENAI_API_KEY: str = Field(
        default="sk-5233a3a4b1a24426b6846a432794bbe2",
        description="OpenAI API密钥（使用阿里云Qwen密钥）"
    )
    MIDSCENE_MODEL_NAME: str = Field(
        default="qwen-vl-plus",
        description="Midscene使用的模型名称"
    )
    MIDSCENE_USE_QWEN3_VL: int = Field(default=1, description="是否使用Qwen3 VL")
    
    # Celery配置
    CELERY_BROKER_URL: str = Field(
        default="redis://:redis123456@localhost:6385/0",
        description="Celery broker URL"
    )
    CELERY_RESULT_BACKEND: str = Field(
        default="redis://:redis123456@localhost:6385/0",
        description="Celery结果后端URL"
    )
    
    # Android测试配置
    ANDROID_APP_PACKAGE_1: str = "com.kingsmith.china"
    ANDROID_APP_ACTIVITY_1: str = ".MainActivity"
    ANDROID_USERNAME_1: str = "13126827685"
    ANDROID_PASSWORD_1: str = "wq8628WQH"
    
    ANDROID_APP_PACKAGE_2: str = "com.kingsmith.xiaojin"
    ANDROID_APP_ACTIVITY_2: str = ".MainActivity"
    ANDROID_USERNAME_2: str = "guoning794@gmail.com"
    ANDROID_PASSWORD_2: str = "wq8629WQH"
    
    # Web测试配置
    WEB_TEST_URL: str = "https://test-admincn.kingsmith.com.cn/admin"
    WEB_TEST_USERNAME: str = "zhanguo.ning@kingsmith.com"
    WEB_TEST_PASSWORD: str = "wq8629WQH"
    
    # 代理配置
    NO_PROXY: str = "localhost,127.0.0.1"
    
    # 文件上传配置
    MAX_UPLOAD_SIZE: int = 10 * 1024 * 1024  # 10MB
    ALLOWED_EXTENSIONS: List[str] = [".png", ".jpg", ".jpeg", ".gif", ".bmp"]
    
    # Playwright配置
    PLAYWRIGHT_HEADLESS: bool = True
    PLAYWRIGHT_TIMEOUT: int = 30000  # 30秒
    
    # Appium配置
    APPIUM_SERVER_URL: str = "http://localhost:4723"
    
    class Config:
        env_file = ".env"
        case_sensitive = True
        extra = "allow"  # 允许额外的环境变量

    @field_validator("BACKEND_CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, value):
        """
        Allow configuring CORS origins via comma-separated string or JSON array in env.
        """
        if isinstance(value, str):
            value = value.strip()
            if value.startswith("[") and value.endswith("]"):
                # Let BaseSettings handle JSON array parsing
                return value
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value


# 创建全局配置实例
settings = Settings()
