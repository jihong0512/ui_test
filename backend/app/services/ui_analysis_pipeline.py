"""
截图上传后的UI分析管道
"""
from __future__ import annotations

import asyncio
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional
from loguru import logger  # type: ignore

from app.core.config import settings
from app.ai.feature_extractor import feature_extractor
from app.services.screenshot_analyzer import screenshot_analyzer
from app.services.test_asset_builder import test_asset_builder, ScreenshotMeta
from app.utils.ai_models import qwen_vl_client, deepseek_client
from app.utils.embedding_client import embedding_client
from app.utils.chromadb_vector_store import chromadb_vector_store
from app.utils.graph_store import graph_store

try:
    import numpy as np  # type: ignore
except ImportError:  # pragma: no cover
    np = None  # type: ignore


class UIAnalysisPipeline:
    """处理截图的多阶段AI分析流水线"""
    
    def __init__(self):
        self.base_dir = Path(settings.LOCAL_SCREENSHOT_DIR)
        self.base_dir.mkdir(parents=True, exist_ok=True)
    
    def save_to_local(
        self,
        file_bytes: bytes,
        platform: str,
        project_id: int,
        filename: str
    ) -> Path:
        """
        将上传的截图保存到本地目录
        """
        platform_dir = self.base_dir / platform / str(project_id)
        platform_dir.mkdir(parents=True, exist_ok=True)
        local_path = platform_dir / filename
        local_path.write_bytes(file_bytes)
        logger.info(f"Saved upload to local path: {local_path}")
        return local_path
    
    async def process_screenshot(
        self,
        screenshot,
        local_path: str,
        redis_client=None
    ) -> Dict[str, Any]:
        """
        对单张截图执行分析、向量化、图关系存储和脚本生成
        """
        platform_value = screenshot.platform.value if hasattr(screenshot.platform, "value") else str(screenshot.platform)
        ui_features = await feature_extractor.extract_ui_features(local_path, platform_value)
        sanitized_features = self._sanitize(ui_features)
        
        llm_report = qwen_vl_client.analyze_image(
            local_path,
            "请用200字以内总结该UI的主要模块、关键交互元素以及潜在的用户操作顺序。"
        )
        
        embedding_vector = await embedding_client.generate_embedding(
            self._build_embedding_payload(sanitized_features, llm_report)
        )
        
        storage_targets = []
        if embedding_vector:
            stored = await chromadb_vector_store.upsert_embedding(
                screenshot_id=screenshot.id,
                project_id=screenshot.project_id,
                platform=platform_value,
                embedding=embedding_vector,
                metadata={
                    "page_title": screenshot.page_title,
                    "analysis_title": llm_report.get("analysis"),
                    "created_at": datetime.utcnow().isoformat()
                }
            )
            if stored:
                storage_targets.append("chromadb")
        
        await graph_store.upsert_screen_node({
            "screenshot_id": screenshot.id,
            "project_id": screenshot.project_id,
            "platform": platform_value,
            "page_title": screenshot.page_title or Path(local_path).stem,
            "minio_path": screenshot.minio_path,
            "local_path": local_path
        })
        storage_targets.append("neo4j")
        
        test_assets: Dict[str, Any] = {}
        generated_script: Optional[str] = None
        try:
            screenshot_meta = ScreenshotMeta(
                page_title=getattr(screenshot, "page_title", None),
                page_url=getattr(screenshot, "page_url", None),
                platform=platform_value,
                project_id=getattr(screenshot, "project_id", None),
                screenshot_id=getattr(screenshot, "id", None)
            )
            test_assets = await test_asset_builder.build_assets(
                features=sanitized_features,
                llm_summary=llm_report,
                screenshot_meta=screenshot_meta,
                transition_graph=None,
                test_scenario="UI巡检冒烟"
            )
            generated_script = test_assets.get("playwright_script")
        except Exception as asset_error:  # pragma: no cover
            logger.error(f"Advanced test asset builder failed: {asset_error}")
            generated_script = await asyncio.to_thread(
                deepseek_client.generate_test_script,
                platform_value,
                sanitized_features.get("ui_components", {}).get("components", []),
                "UI自动化冒烟测试"
            )
            test_assets = {
                "ui_blueprint": {},
                "risk_profile": {},
                "scenario_matrix": [],
                "blueprint_yaml": "",
                "playwright_script": generated_script
            }
        
        analysis_summary = self._summarize_features(
            sanitized_features,
            llm_report,
            embedding_vector,
            generated_script or "",
            test_assets.get("risk_profile")
        )
        
        redis_payload = None
        if redis_client:
            redis_payload = {
                "analysis_summary": analysis_summary,
                "embedding_vector": embedding_vector,
                "llm_overview": llm_report.get("analysis"),
                "generated_script": generated_script,
                "ui_blueprint": test_assets.get("ui_blueprint"),
                "risk_profile": test_assets.get("risk_profile"),
                "scenario_matrix": test_assets.get("scenario_matrix"),
                "blueprint_yaml": test_assets.get("blueprint_yaml")
            }
        
        return {
            "analysis_summary": analysis_summary,
            "ui_features": sanitized_features,
            "llm_summary": llm_report,
            "generated_script": generated_script,
            "storage_targets": storage_targets,
            "redis_payload": redis_payload,
            "embedding_vector": embedding_vector,
            "test_assets": test_assets  # 包含ui_blueprint、risk_profile、scenario_matrix、blueprint_yaml、playwright_script
        }
    
    async def process_transitions(
        self,
        uploads: List[Dict[str, Any]]
    ) -> Optional[Dict[str, Any]]:
        """
        基于本次上传的所有截图分析跳转关系并同步至图数据库
        """
        if len(uploads) < 2:
            return None
        
        inputs = []
        for item in uploads:
            inputs.append({
                "id": item["id"],
                "file_path": item["local_path"],
                "page_title": item.get("page_title"),
                "minio_path": item.get("minio_path"),
                "created_at": item.get("created_at")
            })
        
        transition_graph = await screenshot_analyzer.analyze_transition_relationships(inputs)
        edges = transition_graph.get("edges", [])
        await graph_store.upsert_transitions(edges)
        return transition_graph
    
    def _build_embedding_payload(
        self,
        features: Dict[str, Any],
        llm_report: Dict[str, Any]
    ) -> str:
        """将多模态特征压缩成嵌入需要的文本"""
        components = features.get("ui_components", {}).get("components", [])
        text_elements = features.get("text_elements", {}).get("elements", [])
        business_context = features.get("business_context", {})
        
        parts = [
            f"页面类型: {business_context.get('page_type', 'unknown')}",
            f"场景: {business_context.get('scenario', 'unknown')}",
            f"文本数量: {len(text_elements)}",
            f"组件数量: {len(components)}",
        ]
        
        for component in components[:10]:
            summary = f"{component.get('type')} - {component.get('text', '')} - {component.get('position', '')}"
            parts.append(summary)
        
        report_text = llm_report.get("analysis")
        if report_text:
            parts.append(report_text)
        
        return "\n".join(parts)
    
    def _summarize_features(
        self,
        features: Dict[str, Any],
        llm_report: Dict[str, Any],
        embedding_vector: Optional[List[float]],
        script: str,
        risk_profile: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """构建简要统计信息"""
        components = features.get("ui_components", {}).get("components", [])
        text_elements = features.get("text_elements", {}).get("elements", [])
        layout_regions = features.get("layout_structure", {}).get("regions", [])
        
        summary = {
            "component_count": len(components),
            "text_count": len(text_elements),
            "layout_regions": len(layout_regions),
            "business_context": features.get("business_context", {}),
            "llm_overview": llm_report.get("analysis"),
            "embedding_dimension": len(embedding_vector) if embedding_vector else 0,
            "script_preview": (script or "")[:300]
        }
        if risk_profile:
            summary["risk_level"] = risk_profile.get("overall_level")
            summary["risk_score"] = risk_profile.get("overall_score")
            summary["risk_drivers"] = risk_profile.get("drivers")
        return summary
    
    def _sanitize(self, data: Any):
        """递归转换为可序列化的基础类型"""
        if isinstance(data, dict):
            return {k: self._sanitize(v) for k, v in data.items()}
        if isinstance(data, list):
            return [self._sanitize(v) for v in data]
        if np is not None:
            if isinstance(data, (np.integer,)):
                return int(data)
            if isinstance(data, (np.floating,)):
                return float(data)
            if isinstance(data, np.ndarray):
                return data.tolist()
        if isinstance(data, datetime):
            return data.isoformat()
        return data


# 全局实例
ui_analysis_pipeline = UIAnalysisPipeline()
