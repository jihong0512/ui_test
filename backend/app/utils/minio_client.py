"""
MinIO客户端工具
"""
from minio import Minio
from minio.error import S3Error
from loguru import logger
from typing import Optional
import io
from datetime import timedelta
from urllib.parse import urlparse, urlunparse

from app.core.config import settings


class MinIOClient:
    """MinIO客户端封装"""
    
    def __init__(self):
        """初始化MinIO客户端"""
        import os

        # MinIO客户端端点应该是 host:port 格式，不包含协议
        endpoint = settings.MINIO_ENDPOINT

        # 如果在Docker容器外运行（本地开发），使用公共端点
        if not os.getenv('RUNNING_IN_DOCKER') and settings.MINIO_PUBLIC_ENDPOINT:
            endpoint = urlparse(settings.MINIO_PUBLIC_ENDPOINT).netloc or settings.MINIO_PUBLIC_ENDPOINT

        if endpoint.startswith(('http://', 'https://')):
            # 移除协议前缀，只保留host:port
            endpoint = urlparse(endpoint).netloc

        from loguru import logger
        logger.info(f"Initializing MinIO client with endpoint: {endpoint}, access_key: {settings.MINIO_ACCESS_KEY}")

        # 添加超时配置
        self.client = Minio(
            endpoint=endpoint,
            access_key=settings.MINIO_ACCESS_KEY,
            secret_key=settings.MINIO_SECRET_KEY,
            secure=settings.MINIO_SECURE,
            region="us-east-1",
            http_client=None  # 使用默认HTTP客户端
        )
        self.bucket_name = settings.MINIO_BUCKET

        # 初始化时静默处理bucket检查，避免在启动阶段阻塞
        self._ensure_bucket_exists()
    
    def _ensure_bucket_exists(self):
        """确保存储桶存在

        注意：
        - 之前这里一旦连接 MinIO 失败就会抛出异常，导致整个模块导入失败，
          进而让 FastAPI 服务在启动阶段直接崩溃（前端看到的就是
          ERR_CONNECTION_RESET / ERR_EMPTY_RESPONSE 之类的错误）。
        - 现在改为只记录错误，不再向外抛出异常，让应用可以在 MinIO
          不可用的情况下仍然启动，其它功能（如项目列表、测试任务等）
          仍然可以正常工作。
        """
        try:
            if not self.client.bucket_exists(self.bucket_name):
                self.client.make_bucket(self.bucket_name)
                logger.info(f"Created bucket: {self.bucket_name}")
            else:
                logger.info(f"Bucket already exists: {self.bucket_name}")
        except S3Error as e:
            # 仅记录警告，避免在应用导入阶段直接中断
            logger.warning(f"MinIO bucket error (service may still work): {e}")
        except Exception as e:
            # 捕获网络权限、连接失败等所有异常，避免导入时崩溃
            logger.warning(f"MinIO connection error (service may still work): {e}")
    
    def upload_file(
        self,
        file_data: bytes,
        object_name: str,
        content_type: str = "image/png"
    ) -> str:
        """
        上传文件到MinIO
        
        Args:
            file_data: 文件数据
            object_name: 对象名称（路径）
            content_type: 内容类型
            
        Returns:
            文件的MinIO路径
        """
        try:
            file_stream = io.BytesIO(file_data)
            self.client.put_object(
                self.bucket_name,
                object_name,
                file_stream,
                length=len(file_data),
                content_type=content_type
            )
            logger.info(f"Uploaded file to MinIO: {object_name}")
            return f"{self.bucket_name}/{object_name}"
        except S3Error as e:
            logger.error(f"Error uploading file to MinIO: {e}")
            raise
    
    def upload_file_from_path(
        self,
        file_path: str,
        object_name: str,
        content_type: str = "image/png"
    ) -> str:
        """
        从本地路径上传文件到MinIO
        
        Args:
            file_path: 本地文件路径
            object_name: 对象名称（路径）
            content_type: 内容类型
            
        Returns:
            文件的MinIO路径
        """
        try:
            self.client.fput_object(
                self.bucket_name,
                object_name,
                file_path,
                content_type=content_type
            )
            logger.info(f"Uploaded file from path to MinIO: {object_name}")
            return f"{self.bucket_name}/{object_name}"
        except S3Error as e:
            logger.error(f"Error uploading file from path to MinIO: {e}")
            raise
    
    def download_file(self, object_name: str) -> bytes:
        """
        从MinIO下载文件
        
        Args:
            object_name: 对象名称（路径）
            
        Returns:
            文件数据
        """
        try:
            response = self.client.get_object(self.bucket_name, object_name)
            data = response.read()
            response.close()
            response.release_conn()
            return data
        except S3Error as e:
            logger.error(f"Error downloading file from MinIO: {e}")
            raise
    
    def get_presigned_url(
        self,
        object_name: str,
        expires: timedelta = timedelta(hours=1)
    ) -> str:
        """
        获取预签名URL
        
        Args:
            object_name: 对象名称（路径）
            expires: 过期时间
            
        Returns:
            预签名URL
        """
        try:
            # 直接使用原始客户端生成预签名URL
            # 由于预签名URL的签名问题，我们现在使用后端代理方案
            # 这个方法保留用于兼容性，但实际使用后端代理URL
            url = self.client.presigned_get_object(
                self.bucket_name,
                object_name,
                expires=expires
            )
            return url
        except S3Error as e:
            logger.error(f"Error getting presigned URL: {e}")
            raise
    
    def file_exists(self, object_name: str) -> bool:
        """
        检查文件是否存在

        Args:
            object_name: 对象名称（路径）

        Returns:
            文件是否存在
        """
        try:
            self.client.stat_object(self.bucket_name, object_name)
            return True
        except S3Error as e:
            if e.code == 'NoSuchKey':
                return False
            logger.error(f"Error checking file existence in MinIO: {e}")
            return False
        except Exception as e:
            logger.error(f"Unexpected error checking file existence: {e}")
            return False

    def delete_file(self, object_name: str) -> bool:
        """
        删除文件

        Args:
            object_name: 对象名称（路径）

        Returns:
            是否删除成功
        """
        try:
            self.client.remove_object(self.bucket_name, object_name)
            logger.info(f"Deleted file from MinIO: {object_name}")
            return True
        except S3Error as e:
            logger.error(f"Error deleting file from MinIO: {e}")
            return False
    
    def list_files(self, prefix: Optional[str] = None) -> list:
        """
        列出文件
        
        Args:
            prefix: 前缀过滤
            
        Returns:
            文件列表
        """
        try:
            objects = self.client.list_objects(
                self.bucket_name,
                prefix=prefix,
                recursive=True
            )
            return [obj.object_name for obj in objects]
        except S3Error as e:
            logger.error(f"Error listing files from MinIO: {e}")
            return []


# 创建全局MinIO客户端实例
minio_client = MinIOClient()
