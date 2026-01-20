"""
Neo4j图存储工具
"""
import asyncio
from typing import Dict, Any, Optional, List
from loguru import logger

try:
    from neo4j import AsyncGraphDatabase
except ImportError:  # pragma: no cover - Neo4j驱动可选
    AsyncGraphDatabase = None  # type: ignore

from app.core.config import settings


class GraphStore:
    """封装Neo4j图数据库操作"""
    
    def __init__(self):
        self.neo4j_uri = settings.NEO4J_URI
        self.neo4j_user = settings.NEO4J_USER
        self.neo4j_password = settings.NEO4J_PASSWORD
        self.driver = None
        self._connect()
    
    def _connect(self):
        """初始化Neo4j连接"""
        if not (self.neo4j_uri and AsyncGraphDatabase):
            logger.warning("Neo4j driver not available or Neo4j URI missing, graph store disabled")
            return
        
        try:
            self.driver = AsyncGraphDatabase.driver(
                self.neo4j_uri,
                auth=(self.neo4j_user, self.neo4j_password)
            )
            logger.info(f"Connected to Neo4j at {self.neo4j_uri}")
        except Exception as e:
            logger.error(f"Failed to connect to Neo4j: {e}")
            self.driver = None
    
    async def _run_query(self, query: str, parameters: Dict[str, Any] = None):
        """执行Cypher查询"""
        if not self.driver:
            return None
        
        try:
            async with self.driver.session() as session:
                result = await session.run(query, parameters or {})
                records = []
                async for record in result:
                    records.append([record.values()])
                return records
        except Exception as e:
            logger.error(f"Neo4j query failed: {e}")
            return None
    
    async def _run_write(self, query: str, parameters: Dict[str, Any] = None):
        """执行写入操作（事务）"""
        if not self.driver:
            return None
        
        try:
            async with self.driver.session() as session:
                async with session.begin_transaction() as tx:
                    result = await tx.run(query, parameters or {})
                    records = await result.values()
                    return records
        except Exception as e:
            logger.error(f"Neo4j write failed: {e}")
            return None
    
    async def upsert_screen_node(self, node_data: Dict[str, Any]):
        """
        创建/更新屏幕节点
        """
        if not self.driver:
            return
        
        screenshot_id = node_data.get("screenshot_id")
        project_id = node_data.get("project_id", 0)
        platform = node_data.get("platform", "unknown")
        page_title = node_data.get("page_title", "")
        minio_path = node_data.get("minio_path", "")
        local_path = node_data.get("local_path", "")
        
        # 添加额外的属性
        additional_props = {}
        if "has_ocr_embedding" in node_data:
            additional_props["has_ocr_embedding"] = node_data["has_ocr_embedding"]
        if "has_vision_embedding" in node_data:
            additional_props["has_vision_embedding"] = node_data["has_vision_embedding"]
        if "has_reranked" in node_data:
            additional_props["has_reranked"] = node_data["has_reranked"]
        if "reranked_components_count" in node_data:
            additional_props["reranked_components_count"] = node_data["reranked_components_count"]
        if "reranked_interactions_count" in node_data:
            additional_props["reranked_interactions_count"] = node_data["reranked_interactions_count"]
        
        # Neo4j使用Cypher查询语言，支持参数化
        query = """
        MERGE (s:Screen {screenshot_id: $screenshot_id})
        SET s.project_id = $project_id,
            s.platform = $platform,
            s.page_title = $page_title,
            s.minio_path = $minio_path,
            s.local_path = $local_path,
            s.updated_at = timestamp()
        """
        
        params = {
            "screenshot_id": screenshot_id,
            "project_id": project_id,
            "platform": platform,
            "page_title": page_title,
            "minio_path": minio_path,
            "local_path": local_path
        }
        
        # 添加额外属性
        for key, value in additional_props.items():
            query += f",\n            s.{key} = ${key}"
            params[key] = value
        
        await self._run_write(query, params)
    
    async def upsert_transitions(self, edges: List[Dict[str, Any]]):
        """
        创建/更新跳转关系
        """
        if not self.driver or not edges:
            return
        
        for edge in edges:
            source_id = edge.get("source")
            target_id = edge.get("target")
            edge_type = edge.get("type", "SCREEN_FLOW")
            similarity = edge.get("similarity", 0.0)
            label = edge.get("label", "")
            
            query = """
            MATCH (source:Screen {screenshot_id: $source_id})
            MATCH (target:Screen {screenshot_id: $target_id})
            MERGE (source)-[r:SCREEN_FLOW]->(target)
            SET r.type = $type,
                r.similarity = $similarity,
                r.label = $label,
                r.updated_at = timestamp()
            """
            params = {
                "source_id": source_id,
                "target_id": target_id,
                "type": edge_type,
                "similarity": similarity,
                "label": label
            }
            await self._run_write(query, params)
    
    async def get_screen_node(self, screenshot_id: str) -> Optional[Dict[str, Any]]:
        """
        获取屏幕节点
        """
        if not self.driver:
            return None
        
        query = """
        MATCH (s:Screen {screenshot_id: $screenshot_id})
        RETURN s
        """
        
        try:
            async with self.driver.session() as session:
                result = await session.run(query, {"screenshot_id": screenshot_id})
                record = await result.single()
                if record:
                    node = record["s"]
                    # Neo4j返回的是Node对象，需要转换为字典
                    if hasattr(node, 'items'):
                        return dict(node.items())
                    elif hasattr(node, '_properties'):
                        return dict(node._properties)
                    elif isinstance(node, dict):
                        return node
        
        except Exception as e:
            logger.error(f"Error getting screen node from Neo4j: {e}")
        
        return None
    
    async def delete_screen_node(self, screenshot_id: str) -> bool:
        """
        删除屏幕节点及其所有关系
        
        Args:
            screenshot_id: 截图ID（字符串格式）
            
        Returns:
            bool: 是否删除成功
        """
        if not self.driver:
            return False
        
        # 删除节点及其所有关系（包括入边和出边）
        query = """
        MATCH (s:Screen {screenshot_id: $screenshot_id})
        DETACH DELETE s
        """
        
        try:
            await self._run_write(query, {"screenshot_id": screenshot_id})
            logger.info(f"Deleted screen node {screenshot_id} from Neo4j")
            return True
        except Exception as e:
            logger.error(f"Error deleting screen node from Neo4j: {e}")
            return False
    
    async def close(self):
        """关闭Neo4j连接"""
        if self.driver:
            await self.driver.close()
            logger.info("Neo4j connection closed")


# 全局实例
graph_store = GraphStore()
