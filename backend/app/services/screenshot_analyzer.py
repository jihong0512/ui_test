"""
截图分析服务
实现截图相似度判断、跳转关系分析等功能
"""
import asyncio
from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime
from loguru import logger
import numpy as np
from PIL import Image
import io
import base64

from app.utils.ai_models import qwen_vl_client
from app.utils.minio_client import minio_client


class ScreenshotAnalyzer:
    """截图分析器"""
    
    def __init__(self):
        """初始化分析器"""
        self.similarity_threshold = 0.85  # 相似度阈值
        self.transition_cache = {}  # 跳转关系缓存
    
    async def analyze_screenshot_similarity(
        self,
        screenshot1_path: str,
        screenshot2_path: str
    ) -> float:
        """
        分析两张截图的相似度
        
        Args:
            screenshot1_path: 第一张截图路径
            screenshot2_path: 第二张截图路径
            
        Returns:
            相似度分数 (0-1)
        """
        try:
            # 1. 使用图像哈希进行快速比较
            hash_similarity = await self._calculate_image_hash_similarity(
                screenshot1_path, screenshot2_path
            )
            
            # 如果哈希相似度很高或很低，直接返回
            if hash_similarity > 0.95 or hash_similarity < 0.3:
                return hash_similarity
            
            # 2. 使用多模态嵌入进行深度比较
            embedding_similarity = await self._calculate_embedding_similarity(
                screenshot1_path, screenshot2_path
            )
            
            # 3. 综合两种相似度
            final_similarity = (hash_similarity * 0.4 + embedding_similarity * 0.6)
            
            logger.info(
                f"Similarity analysis: hash={hash_similarity:.3f}, "
                f"embedding={embedding_similarity:.3f}, final={final_similarity:.3f}"
            )
            
            return final_similarity
            
        except Exception as e:
            logger.error(f"Error analyzing screenshot similarity: {e}")
            return 0.0
    
    async def _calculate_image_hash_similarity(
        self,
        path1: str,
        path2: str
    ) -> float:
        """
        使用感知哈希计算图像相似度
        
        Args:
            path1: 图片路径1
            path2: 图片路径2
            
        Returns:
            相似度分数
        """
        try:
            # 读取图片
            img1 = Image.open(path1).convert('L')  # 转为灰度图
            img2 = Image.open(path2).convert('L')
            
            # 调整大小为8x8
            img1 = img1.resize((8, 8), Image.Resampling.LANCZOS)
            img2 = img2.resize((8, 8), Image.Resampling.LANCZOS)
            
            # 计算平均值
            avg1 = np.mean(np.array(img1))
            avg2 = np.mean(np.array(img2))
            
            # 生成哈希
            hash1 = (np.array(img1) > avg1).flatten()
            hash2 = (np.array(img2) > avg2).flatten()
            
            # 计算汉明距离
            hamming_distance = np.sum(hash1 != hash2)
            
            # 转换为相似度 (0-1)
            similarity = 1 - (hamming_distance / 64.0)
            
            return similarity
            
        except Exception as e:
            logger.error(f"Error calculating image hash similarity: {e}")
            return 0.0
    
    async def _calculate_embedding_similarity(
        self,
        path1: str,
        path2: str
    ) -> float:
        """
        使用多模态嵌入计算相似度
        
        Args:
            path1: 图片路径1
            path2: 图片路径2
            
        Returns:
            相似度分数
        """
        try:
            # 使用Qwen-VL提取图像特征
            prompt = "请简要描述这个界面的主要内容和布局特征"
            
            result1 = qwen_vl_client.analyze_image(path1, prompt)
            result2 = qwen_vl_client.analyze_image(path2, prompt)
            
            if not result1.get("success") or not result2.get("success"):
                return 0.5  # 默认中等相似度
            
            desc1 = result1.get("analysis", "")
            desc2 = result2.get("analysis", "")
            
            # 使用文本相似度作为代理
            similarity = self._calculate_text_similarity(desc1, desc2)
            
            return similarity
            
        except Exception as e:
            logger.error(f"Error calculating embedding similarity: {e}")
            return 0.5
    
    def _calculate_text_similarity(self, text1: str, text2: str) -> float:
        """
        计算文本相似度
        
        Args:
            text1: 文本1
            text2: 文本2
            
        Returns:
            相似度分数
        """
        # 简单的词袋模型
        words1 = set(text1.lower().split())
        words2 = set(text2.lower().split())
        
        if not words1 or not words2:
            return 0.0
        
        intersection = words1.intersection(words2)
        union = words1.union(words2)
        
        return len(intersection) / len(union) if union else 0.0
    
    async def analyze_transition_relationships(
        self,
        screenshots: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        分析截图之间的跳转关系
        
        Args:
            screenshots: 截图列表，每个包含 id, file_path, page_title, created_at 等信息
            
        Returns:
            跳转关系图
        """
        logger.info(f"Analyzing transition relationships for {len(screenshots)} screenshots")
        
        if len(screenshots) < 2:
            return {"nodes": screenshots, "edges": []}
        
        # 按时间排序
        sorted_screenshots = sorted(screenshots, key=lambda x: x.get('created_at', datetime.now()))
        
        nodes = []
        edges = []
        
        # 构建节点
        for i, screenshot in enumerate(sorted_screenshots):
            nodes.append({
                "id": screenshot.get('id'),
                "label": screenshot.get('page_title', f"Screen {i+1}"),
                "file_path": screenshot.get('file_path'),
                "minio_path": screenshot.get('minio_path'),
                "index": i
            })
        
        # 分析相邻截图的跳转关系
        for i in range(len(sorted_screenshots) - 1):
            current = sorted_screenshots[i]
            next_screen = sorted_screenshots[i + 1]
            
            # 计算相似度
            similarity = await self.analyze_screenshot_similarity(
                current.get('file_path'),
                next_screen.get('file_path')
            )
            
            # 判断跳转类型
            transition_type = self._determine_transition_type(similarity)
            
            edges.append({
                "source": current.get('id'),
                "target": next_screen.get('id'),
                "similarity": similarity,
                "type": transition_type,
                "label": self._get_transition_label(transition_type, similarity)
            })
        
        # 查找循环和返回路径
        await self._detect_cycles_and_returns(nodes, edges, sorted_screenshots)
        
        result = {
            "nodes": nodes,
            "edges": edges,
            "summary": {
                "total_screens": len(nodes),
                "total_transitions": len(edges),
                "unique_screens": self._count_unique_screens(edges),
                "cycles_detected": self._count_cycles(edges)
            }
        }
        
        logger.info(f"Transition analysis complete: {result['summary']}")
        
        return result
    
    def _determine_transition_type(self, similarity: float) -> str:
        """
        根据相似度判断跳转类型
        
        Args:
            similarity: 相似度分数
            
        Returns:
            跳转类型
        """
        if similarity > 0.9:
            return "same_page"  # 同一页面
        elif similarity > 0.7:
            return "minor_change"  # 小变化（如弹窗、下拉菜单）
        elif similarity > 0.4:
            return "partial_change"  # 部分变化（如tab切换）
        else:
            return "new_page"  # 新页面
    
    def _get_transition_label(self, transition_type: str, similarity: float) -> str:
        """获取跳转标签"""
        labels = {
            "same_page": "相同页面",
            "minor_change": "小变化",
            "partial_change": "部分变化",
            "new_page": "新页面"
        }
        return f"{labels.get(transition_type, '未知')} ({similarity:.2f})"
    
    async def _detect_cycles_and_returns(
        self,
        nodes: List[Dict],
        edges: List[Dict],
        screenshots: List[Dict]
    ):
        """检测循环和返回路径"""
        # 简单的循环检测：查找相似度很高的非相邻截图
        for i in range(len(screenshots)):
            for j in range(i + 2, len(screenshots)):
                if j - i < 3:  # 跳过太近的截图
                    continue
                
                similarity = await self.analyze_screenshot_similarity(
                    screenshots[i].get('file_path'),
                    screenshots[j].get('file_path')
                )
                
                if similarity > 0.85:  # 发现循环
                    edges.append({
                        "source": screenshots[j].get('id'),
                        "target": screenshots[i].get('id'),
                        "similarity": similarity,
                        "type": "return",
                        "label": f"返回 ({similarity:.2f})"
                    })
    
    def _count_unique_screens(self, edges: List[Dict]) -> int:
        """统计唯一屏幕数量"""
        unique_ids = set()
        for edge in edges:
            unique_ids.add(edge['source'])
            unique_ids.add(edge['target'])
        return len(unique_ids)
    
    def _count_cycles(self, edges: List[Dict]) -> int:
        """统计循环数量"""
        return sum(1 for edge in edges if edge.get('type') == 'return')


# 全局实例
screenshot_analyzer = ScreenshotAnalyzer()

