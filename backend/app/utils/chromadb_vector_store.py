"""
ChromaDB向量存储封装
"""
import asyncio
from typing import Dict, Any, Optional, List
from loguru import logger

try:
    import chromadb
    from chromadb.config import Settings
except ImportError:  # pragma: no cover - ChromaDB驱动可选
    chromadb = None  # type: ignore
    Settings = None  # type: ignore

from app.core.config import settings


class ChromaDBVectorStore:
    """管理ChromaDB集合的封装类"""
    
    def __init__(self):
        self.collection_name = settings.CHROMADB_COLLECTION_NAME
        self.persist_directory = settings.CHROMADB_PERSIST_DIRECTORY
        self.client = None
        self.collection = None
        self.connected = False
        self._connect()
    
    def _connect(self):
        """建立连接"""
        if self.connected:
            return
        
        if not chromadb:
            logger.warning("ChromaDB not available, vector store disabled")
            return
        
        try:
            # 创建ChromaDB客户端
            # 如果指定了持久化目录，使用持久化模式
            if self.persist_directory:
                self.client = chromadb.PersistentClient(
                    path=self.persist_directory,
                    settings=Settings(anonymized_telemetry=False)
                )
            else:
                # 使用内存模式
                self.client = chromadb.Client(
                    settings=Settings(anonymized_telemetry=False)
                )
            
            # 获取或创建集合
            try:
                self.collection = self.client.get_collection(name=self.collection_name)
                logger.info(f"Retrieved existing ChromaDB collection: {self.collection_name}")
            except Exception:
                # 集合不存在，创建新集合
                self.collection = self.client.create_collection(
                    name=self.collection_name,
                    metadata={"description": "UI截图嵌入向量"}
                )
                logger.info(f"Created ChromaDB collection: {self.collection_name}")
            
            self.connected = True
            logger.info("Connected to ChromaDB")
        except Exception as e:
            logger.error(f"Failed to connect to ChromaDB: {e}")
            self.connected = False
            self.client = None
            self.collection = None
    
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
        
        self._connect()
        if not self.connected or not self.collection:
            return False
        
        try:
            # ChromaDB使用字符串ID
            id_str = str(screenshot_id)
            
            # 准备元数据
            chroma_metadata = {
                "screenshot_id": screenshot_id,
                "project_id": project_id,
                "platform": platform
            }
            if metadata:
                # 将元数据中的复杂对象转换为字符串
                for key, value in metadata.items():
                    if isinstance(value, (dict, list)):
                        import json
                        chroma_metadata[key] = json.dumps(value, ensure_ascii=False)
                    else:
                        chroma_metadata[key] = value
            
            # 删除已有的同ID数据（如果存在）
            try:
                self.collection.delete(ids=[id_str])
            except Exception:
                pass
            
            # 插入新数据
            self.collection.add(
                ids=[id_str],
                embeddings=[embedding],
                metadatas=[chroma_metadata]
            )
            
            logger.info(f"Stored embedding for screenshot {screenshot_id} in ChromaDB")
            return True
        except Exception as e:
            logger.error(f"Failed to upsert embedding in ChromaDB: {e}")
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
    
    def _delete_sync(self, screenshot_id: int) -> bool:
        """同步删除向量"""
        self._connect()
        if not self.connected or not self.collection:
            return False
        
        try:
            id_str = str(screenshot_id)
            self.collection.delete(ids=[id_str])
            logger.info(f"Deleted embedding for screenshot {screenshot_id} from ChromaDB")
            return True
        except Exception as e:
            logger.error(f"Failed to delete embedding from ChromaDB: {e}")
            return False
    
    async def delete_embedding(self, screenshot_id: int) -> bool:
        """
        异步删除向量
        
        Args:
            screenshot_id: 截图ID
            
        Returns:
            bool: 是否删除成功
        """
        return await asyncio.to_thread(self._delete_sync, screenshot_id)
    
    async def search_similar(
        self,
        query_embedding: List[float],
        top_k: int = 10,
        filter_dict: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """
        搜索相似向量
        """
        if not self.connected or not self.collection:
            return []
        
        try:
            where = filter_dict if filter_dict else None
            results = self.collection.query(
                query_embeddings=[query_embedding],
                n_results=top_k,
                where=where
            )
            
            # 格式化结果
            formatted_results = []
            if results["ids"] and len(results["ids"][0]) > 0:
                for i in range(len(results["ids"][0])):
                    formatted_results.append({
                        "id": results["ids"][0][i],
                        "metadata": results["metadatas"][0][i] if results["metadatas"] else {},
                        "distance": results["distances"][0][i] if results["distances"] else None
                    })
            
            return formatted_results
        except Exception as e:
            logger.error(f"Failed to search in ChromaDB: {e}")
            return []


# 全局实例
chromadb_vector_store = ChromaDBVectorStore()





