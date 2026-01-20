"""
Milvus向量存储封装
"""
import asyncio
from typing import Dict, Any, Optional, List
from loguru import logger
from pymilvus import (
    connections,
    utility,
    FieldSchema,
    CollectionSchema,
    DataType,
    Collection,
)

from app.core.config import settings


class MilvusVectorStore:
    """管理Milvus集合的封装类"""
    
    def __init__(self):
        self.alias = "default"
        self.collection_name = settings.MILVUS_COLLECTION_NAME
        self.connected = False
        self.collection_dim: Optional[int] = None
    
    def _connect(self):
        """建立连接"""
        if self.connected:
            return
        
        try:
            connections.connect(
                alias=self.alias,
                host=settings.MILVUS_HOST,
                port=str(settings.MILVUS_PORT),
                password=settings.MILVUS_PASSWORD or None,
            )
            self.connected = True
            logger.info("Connected to Milvus")
        except Exception as e:
            logger.error(f"Failed to connect to Milvus: {e}")
            self.connected = False
    
    def _ensure_collection(self, dim: int):
        """确保集合存在且维度正确"""
        self._connect()
        if not self.connected:
            return
        
        if utility.has_collection(self.collection_name, using=self.alias):
            if not self.collection_dim:
                collection = Collection(self.collection_name, using=self.alias)
                for field in collection.schema.fields:
                    if field.name == "embedding":
                        self.collection_dim = field.params.get("dim")
                        break
            if self.collection_dim and self.collection_dim != dim:
                logger.warning(
                    f"Embedding dim mismatch: existing={self.collection_dim}, current={dim}"
                )
            return
        
        logger.info(f"Creating Milvus collection {self.collection_name} with dim={dim}")
        fields = [
            FieldSchema(
                name="screenshot_id",
                dtype=DataType.INT64,
                is_primary=True,
                auto_id=False
            ),
            FieldSchema(
                name="project_id",
                dtype=DataType.INT64
            ),
            FieldSchema(
                name="platform",
                dtype=DataType.VARCHAR,
                max_length=32
            ),
            FieldSchema(
                name="embedding",
                dtype=DataType.FLOAT_VECTOR,
                dim=dim
            ),
            FieldSchema(
                name="metadata",
                dtype=DataType.JSON
            )
        ]
        
        schema = CollectionSchema(
            fields,
            description="UI截图嵌入向量"
        )
        
        Collection(
            name=self.collection_name,
            schema=schema,
            using=self.alias
        )
        self.collection_dim = dim
        logger.info(f"Milvus collection {self.collection_name} created")
    
    def _upsert_sync(
        self,
        screenshot_id: int,
        project_id: int,
        platform: str,
        embedding: List[float],
        metadata: Optional[Dict[str, Any]] = None
    ) -> bool:
        """同步插入/更新"""
        if not embedding:
            return False
        
        self._ensure_collection(len(embedding))
        if not self.connected:
            return False
        
        try:
            collection = Collection(self.collection_name, using=self.alias)
            
            # 删除已有的同ID数据
            try:
                expr = f"screenshot_id == {screenshot_id}"
                collection.delete(expr)
            except Exception:
                pass
            
            data = [
                [screenshot_id],
                [project_id],
                [platform],
                [embedding],
                [metadata or {}]
            ]
            collection.insert(data)
            collection.flush()
            logger.info(f"Stored embedding for screenshot {screenshot_id} in Milvus")
            return True
        except Exception as e:
            logger.error(f"Failed to upsert embedding in Milvus: {e}")
            return False
    
    async def upsert_embedding(
        self,
        screenshot_id: int,
        project_id: int,
        platform: str,
        embedding: List[float],
        metadata: Optional[Dict[str, Any]] = None
    ) -> bool:
        """
        异步插入/更新向量
        """
        return await asyncio.to_thread(
            self._upsert_sync,
            screenshot_id,
            project_id,
            platform,
            embedding,
            metadata
        )


# 全局实例
milvus_vector_store = MilvusVectorStore()
