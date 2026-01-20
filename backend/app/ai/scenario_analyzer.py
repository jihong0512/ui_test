"""
场景分析器

职责：
- 根据截图标题和界面相似度自动分析「要生成用例的业务场景」
- 这是截图→场景→脚本 这条链路里的第一步

数据输入：
- 一组截图的元数据，每条至少包含：
  - id
  - file_path
  - page_title
  - page_url

数据输出（场景列表，每个元素为 dict）：
- scenario_name: 场景名称（通常由标题或关键词推断）
- scenario_type: 场景类型（登录/注册/列表/.../相似界面/其他）
- screenshots: 属于该场景的截图列表
- screenshot_ids: 便于后续任务直接引用的截图 ID 列表
- description: 场景描述（后置填充）
"""
from __future__ import annotations

from collections import defaultdict
from typing import List, Dict, Any
import re
import asyncio
from pathlib import Path
from difflib import SequenceMatcher

from loguru import logger

from app.services.screenshot_analyzer import screenshot_analyzer


class ScenarioAnalyzer:
    """场景分析器"""

    def __init__(self) -> None:
        """初始化分析器"""
        # 相似度阈值：> 该值认为是同一业务场景下的相似界面
        self.similarity_threshold: float = 0.75
        # 标题关键词，用于快速归类常见业务场景
        self.title_keywords: Dict[str, List[str]] = {
            '登录': ['登录', 'login', 'signin', 'sign in'],
            '注册': ['注册', 'register', 'signup', 'sign up'],
            '首页': ['首页', 'home', '主页', 'main'],
            '搜索': ['搜索', 'search', '查找'],
            '详情': ['详情', 'detail', '详情页'],
            '列表': ['列表', 'list', '列表页'],
            '设置': ['设置', 'setting', 'settings', '配置'],
            '个人中心': ['个人', 'profile', '我的', 'user'],
            '购物车': ['购物车', 'cart', '购物'],
            '订单': ['订单', 'order', '订单页'],
            '支付': ['支付', 'pay', 'payment'],
        }

        # 用于自动命名截图/场景的页面前缀关键词
        # 例如：检测到“计划”、“目标”相关词时，统一前缀为“计划页面-...”
        self.page_prefix_keywords: Dict[str, List[str]] = {
            '计划页面': ['计划', 'scheme', 'plan', '目标', '打卡'],
            '个人中心': ['个人中心', '我的', '账号', '帐户', '设置', 'profile', 'user'],
            '首页': ['首页', 'home', '主页', 'dashboard', '仪表板'],
        }
    
    async def analyze_scenarios(
        self,
        screenshots: List[Dict[str, Any]],
        progress_callback = None
    ) -> List[Dict[str, Any]]:
        """
        分析截图，自动识别场景

        Args:
            screenshots: 截图列表，每个包含 id, file_path, page_title, page_url 等信息
            progress_callback: 进度回调函数，接收 (current, total) 参数

        Returns:
            场景列表，每个场景包含：
            - scenario_name: 场景名称
            - scenario_type: 场景类型
            - screenshots: 该场景的截图列表
            - screenshot_ids: 该场景覆盖的截图 ID 列表
            - description: 场景描述（由本方法填充）
        """
        logger.info(f"Analyzing scenarios from {len(screenshots)} screenshots")
        
        if not screenshots:
            return []
        
        # 1. 根据文件名相似度分组（新增）
        filename_groups = self._group_by_filename_similarity(screenshots)
        
        # 2. 根据标题关键词初步分组
        title_groups = self._group_by_title_keywords(screenshots)
        
        # 3. 根据相似度进一步分组（带进度回调）
        total_comparisons = len(screenshots) * (len(screenshots) - 1) // 2 if len(screenshots) > 1 else 0
        similarity_groups = await self._group_by_similarity(
            screenshots,
            progress_callback=progress_callback,
            total_comparisons=total_comparisons
        )
        
        # 4. 合并分组，生成场景（优先使用文件名分组）
        scenarios = self._merge_groups_to_scenarios(
            filename_groups, title_groups, similarity_groups, screenshots
        )
        
        # 5. 为每个场景生成描述
        for scenario in scenarios:
            scenario['description'] = self._generate_scenario_description(scenario)
        
        logger.info(f"Identified {len(scenarios)} scenarios")
        return scenarios
    
    def _group_by_filename_similarity(
        self,
        screenshots: List[Dict[str, Any]],
    ) -> Dict[str, List[Dict[str, Any]]]:
        """根据文件名相似度分组"""
        groups = defaultdict(list)
        processed = set()
        
        for i, screenshot in enumerate(screenshots):
            if i in processed:
                continue
            
            # 提取文件名（不含扩展名）
            file_path = screenshot.get('file_path') or screenshot.get('minio_path', '')
            if not file_path:
                continue
            
            filename = Path(file_path).stem  # 获取不含扩展名的文件名
            
            # 提取文件名中的关键词（去除时间戳、ID等）
            base_name = self._extract_base_name_from_filename(filename)
            
            if not base_name:
                continue
            
            # 创建新组
            group = [screenshot]
            processed.add(i)
            
            # 查找相似文件名的截图
            for j, other_screenshot in enumerate(screenshots[i+1:], start=i+1):
                if j in processed:
                    continue
                
                other_file_path = other_screenshot.get('file_path') or other_screenshot.get('minio_path', '')
                if not other_file_path:
                    continue
                
                other_filename = Path(other_file_path).stem
                other_base_name = self._extract_base_name_from_filename(other_filename)
                
                if not other_base_name:
                    continue
                
                # 计算文件名相似度
                similarity = SequenceMatcher(None, base_name.lower(), other_base_name.lower()).ratio()
                
                # 如果相似度超过阈值，归为一组
                if similarity >= 0.6:  # 文件名相似度阈值
                    group.append(other_screenshot)
                    processed.add(j)
            
            # 使用基础名称作为组名
            group_name = base_name
            groups[group_name].extend(group)
        
        return dict(groups)
    
    def _extract_base_name_from_filename(self, filename: str) -> str:
        """从文件名中提取基础名称（去除时间戳、ID等）"""
        if not filename:
            return ''
        
        # 去除常见的时间戳格式：YYYYMMDD_HHMMSS, timestamp等
        # 去除常见的前缀：web_, android_, ios_
        # 去除项目ID等数字后缀
        
        # 先去除平台前缀
        filename = re.sub(r'^(web|android|ios)_', '', filename, flags=re.IGNORECASE)
        
        # 去除时间戳格式：YYYYMMDD_HHMMSS_xxx
        filename = re.sub(r'_\d{8}_\d{6}_?\d*', '', filename)
        
        # 去除项目ID后缀：_数字
        filename = re.sub(r'_\d+$', '', filename)
        
        # 如果文件名包含中文，提取中文部分
        chinese_pattern = re.compile(r'[\u4e00-\u9fa5]+')
        chinese_matches = chinese_pattern.findall(filename)
        if chinese_matches:
            return ''.join(chinese_matches)
        
        # 如果没有中文，提取英文单词（去除数字）
        words = re.findall(r'[a-zA-Z]+', filename)
        if words:
            # 过滤掉太短的单词（可能是噪声）
            meaningful_words = [w for w in words if len(w) > 2]
            if meaningful_words:
                return '_'.join(meaningful_words[:3])  # 最多取3个单词
        
        # 如果都没有，返回清理后的文件名
        return filename.strip('_')
    
    def _group_by_title_keywords(
        self,
        screenshots: List[Dict[str, Any]],
    ) -> Dict[str, List[Dict[str, Any]]]:
        """根据标题关键词分组"""
        groups = defaultdict(list)
        
        for screenshot in screenshots:
            title = (screenshot.get('page_title') or '').lower()
            matched_keyword = None
            
            # 查找匹配的关键词
            for keyword, variants in self.title_keywords.items():
                for variant in variants:
                    if variant.lower() in title:
                        matched_keyword = keyword
                        break
                if matched_keyword:
                    break
            
            if matched_keyword:
                groups[matched_keyword].append(screenshot)
            else:
                # 未匹配的归为"其他"
                groups['其他'].append(screenshot)
        
        return dict(groups)
    
    async def _group_by_similarity(
        self,
        screenshots: List[Dict[str, Any]],
        progress_callback = None,
        total_comparisons: int = 0
    ) -> List[List[Dict[str, Any]]]:
        """
        根据相似度分组（优化版本：快速分组，跳过耗时的相似度比较）

        优化策略：
        1. 优先使用文件名和标题进行快速分组，避免 O(n²) 的相似度比较
        2. 只对少量截图（<10张）执行相似度比较
        3. 为每次比较添加超时保护（2秒）
        4. 使用更小的并发数减少资源占用
        """
        if len(screenshots) < 2:
            return [screenshots]

        groups = []
        processed = set()
        comparison_count = 0
        comparison_lock = asyncio.Lock()

        # 优化：大幅减少相似度比较的截图数量
        # 如果截图数量超过10张，直接跳过相似度比较，使用快速分组
        max_screenshots_to_compare = 10  # 最多比较10张截图（减少O(n²)影响）

        if len(screenshots) > max_screenshots_to_compare:
            logger.info(
                f"Skipping similarity comparison for {len(screenshots)} screenshots "
                f"(threshold: {max_screenshots_to_compare}), using filename-based grouping"
            )
            # 直接按文件名分组，每个截图独立成组
            for screenshot in screenshots:
                groups.append([screenshot])
            return groups

        screenshots_to_compare = screenshots[:max_screenshots_to_compare]

        # 使用信号量控制并发数（最多3个并发比较，减少资源占用）
        semaphore = asyncio.Semaphore(3)
        # 单次比较超时时间（2秒）
        single_comparison_timeout = 2.0

        async def compare_pair(i, j, screenshot1, screenshot2):
            """比较两个截图的相似度（带超时保护）"""
            nonlocal comparison_count
            async with semaphore:
                try:
                    # 为单次比较添加超时保护
                    similarity = await asyncio.wait_for(
                        screenshot_analyzer.analyze_screenshot_similarity(
                            screenshot1.get('file_path') or screenshot1.get('minio_path'),
                            screenshot2.get('file_path') or screenshot2.get('minio_path')
                        ),
                        timeout=single_comparison_timeout
                    )

                    async with comparison_lock:
                        comparison_count += 1
                        # 更新进度
                        if progress_callback and total_comparisons > 0:
                            await progress_callback(comparison_count, total_comparisons)

                    return (i, j, similarity)
                except asyncio.TimeoutError:
                    logger.warning(f"Timeout comparing screenshots {i} and {j}, assuming different")
                    return (i, j, 0.0)
                except Exception as e:
                    logger.warning(f"Error comparing screenshots {i} and {j}: {e}")
                    return (i, j, 0.0)

        # 为每个截图创建组
        for i, screenshot1 in enumerate(screenshots_to_compare):
            if i in processed:
                continue

            # 创建新组
            group = [screenshot1]
            processed.add(i)

            # 并行比较与后续所有截图的相似度
            comparison_tasks = []
            for j, screenshot2 in enumerate(screenshots_to_compare[i+1:], start=i+1):
                if j in processed:
                    continue
                comparison_tasks.append(compare_pair(i, j, screenshot1, screenshot2))

            # 等待所有比较完成（添加整体超时保护：最多30秒）
            if comparison_tasks:
                try:
                    results = await asyncio.wait_for(
                        asyncio.gather(*comparison_tasks, return_exceptions=True),
                        timeout=30.0  # 所有比较最多30秒
                    )
                except asyncio.TimeoutError:
                    logger.warning(f"Timeout waiting for similarity comparisons, using partial results")
                    results = []

                # 处理比较结果
                for result in results:
                    if isinstance(result, Exception):
                        logger.warning(f"Exception in similarity comparison: {result}")
                        continue

                    if result is None:
                        continue

                    i_idx, j_idx, similarity = result
                    if similarity >= self.similarity_threshold and j_idx not in processed:
                        group.append(screenshots_to_compare[j_idx])
                        processed.add(j_idx)

            groups.append(group)

        # 处理未比较的截图，每个单独成组
        for i in range(max_screenshots_to_compare, len(screenshots)):
            if i not in processed:
                groups.append([screenshots[i]])

        return groups
    
    def _merge_groups_to_scenarios(
        self,
        filename_groups: Dict[str, List[Dict[str, Any]]],
        title_groups: Dict[str, List[Dict[str, Any]]],
        similarity_groups: List[List[Dict[str, Any]]],
        all_screenshots: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        """合并文件名分组、标题分组和相似度分组，生成场景"""
        scenarios = []
        used_screenshot_ids = set()
        
        # 优先使用文件名分组（根据截图名称相似度）
        for group_name, screenshots in filename_groups.items():
            if not screenshots:
                continue
            
            # 过滤已使用的截图
            available_screenshots = [
                s for s in screenshots
                if s.get('id') not in used_screenshot_ids
            ]
            
            if not available_screenshots:
                continue
            
            # 根据文件名生成场景名称
            scenario_name = self._generate_scenario_name_from_group(group_name, available_screenshots)
            
            scenario = {
                'scenario_name': scenario_name,
                'scenario_type': '文件相似',
                'screenshots': available_screenshots,
                'screenshot_ids': [s.get('id') for s in available_screenshots]
            }
            scenarios.append(scenario)
            
            # 标记已使用
            for s in available_screenshots:
                used_screenshot_ids.add(s.get('id'))
        
        # 其次使用标题分组
        for keyword, screenshots in title_groups.items():
            if not screenshots:
                continue
            
            # 过滤已使用的截图
            available_screenshots = [
                s for s in screenshots
                if s.get('id') not in used_screenshot_ids
            ]
            
            if not available_screenshots:
                continue
            
            scenario = {
                'scenario_name': f"{keyword}场景",
                'scenario_type': keyword,
                'screenshots': available_screenshots,
                'screenshot_ids': [s.get('id') for s in available_screenshots]
            }
            scenarios.append(scenario)
            
            # 标记已使用
            for s in available_screenshots:
                used_screenshot_ids.add(s.get('id'))
        
        # 处理相似度分组中未使用的截图
        for group in similarity_groups:
            available_screenshots = [
                s for s in group
                if s.get('id') not in used_screenshot_ids
            ]
            
            if not available_screenshots:
                continue
            
            # 根据第一个截图的标题或文件名确定场景名称
            first_screenshot = available_screenshots[0]
            first_title = first_screenshot.get('page_title', '')
            first_file_path = first_screenshot.get('file_path') or first_screenshot.get('minio_path', '')
            
            if first_title:
                scenario_name = self._extract_scenario_name_from_title(first_title)
            elif first_file_path:
                filename = Path(first_file_path).stem
                base_name = self._extract_base_name_from_filename(filename)
                scenario_name = base_name if base_name else '相似界面'
            else:
                scenario_name = '相似界面'
            
            scenario = {
                'scenario_name': scenario_name,
                'scenario_type': '相似界面',
                'screenshots': available_screenshots,
                'screenshot_ids': [s.get('id') for s in available_screenshots]
            }
            scenarios.append(scenario)
            
            for s in available_screenshots:
                used_screenshot_ids.add(s.get('id'))
        
        # 处理剩余的截图（每个截图单独生成一个场景）
        remaining_screenshots = [
            s for s in all_screenshots
            if s.get('id') not in used_screenshot_ids
        ]
        
        # 为每个剩余截图创建单独的场景
        for screenshot in remaining_screenshots:
            # 根据截图信息生成场景名称
            page_title = screenshot.get('page_title', '')
            file_path = screenshot.get('file_path') or screenshot.get('minio_path', '')
            
            if page_title:
                scenario_name = self._extract_scenario_name_from_title(page_title)
            elif file_path:
                filename = Path(file_path).stem
                base_name = self._extract_base_name_from_filename(filename)
                scenario_name = base_name if base_name else f"场景 {screenshot.get('id', '')}"
            else:
                scenario_name = f"场景 {screenshot.get('id', '')}"
            
            scenario = {
                'scenario_name': scenario_name,
                'scenario_type': '独立场景',
                'screenshots': [screenshot],
                'screenshot_ids': [screenshot.get('id')]
            }
            scenarios.append(scenario)
        
        return scenarios
    
    def _generate_scenario_name_from_group(
        self,
        group_name: str,
        screenshots: List[Dict[str, Any]]
    ) -> str:
        """根据组名和截图信息生成场景名称"""
        if not group_name:
            # 尝试从截图中提取名称
            if screenshots:
                first_screenshot = screenshots[0]
                page_title = first_screenshot.get('page_title', '')
                if page_title:
                    return self._extract_scenario_name_from_title(page_title)
                file_path = first_screenshot.get('file_path') or first_screenshot.get('minio_path', '')
                if file_path:
                    filename = Path(file_path).stem
                    base_name = self._extract_base_name_from_filename(filename)
                    return base_name if base_name else '未知场景'
            return '未知场景'
        
        # 如果组名包含中文，直接使用
        chinese_pattern = re.compile(r'[\u4e00-\u9fa5]+')
        if chinese_pattern.search(group_name):
            return group_name
        
        # 否则尝试从截图的标题中提取更好的名称
        if screenshots:
            titles = [s.get('page_title', '') for s in screenshots if s.get('page_title')]
            if titles:
                # 使用最常见的标题
                title = titles[0]
                extracted = self._extract_scenario_name_from_title(title)
                if extracted and extracted != '未知场景':
                    return extracted
        
        return group_name
    
    def _extract_scenario_name_from_title(self, title: str) -> str:
        """从标题中提取场景名称"""
        if not title:
            return '未知场景'
        
        # 提取中文关键词
        chinese_pattern = re.compile(r'[\u4e00-\u9fa5]+')
        chinese_words = chinese_pattern.findall(title)
        
        if chinese_words:
            # 取前两个词作为场景名称
            name = ''.join(chinese_words[:2])
            return f"{name}场景"
        
        # 如果没有中文，使用英文单词
        words = title.split()
        if words:
            return f"{words[0]}场景"
        
        return '未知场景'

    # ------------------------------------------------------------------
    # 屏幕 / 截图自动命名（用于生成更有语义的 page_title / 场景名）
    # ------------------------------------------------------------------
    def generate_screen_title(
        self,
        *,
        page_title: str | None = None,
        ocr_text: str | None = None,
        layout: Dict[str, Any] | None = None,
        default_prefix: str | None = None,
        screenshot_id: Any | None = None,
    ) -> str:
        """
        基于 OCR 文本 / 布局信息自动生成截图标题。

        命名策略示例：
        - 计划页面-添加计划项目-生成计划
        - 计划页面-今日目标
        - 个人中心-我的计划-更改计划
        """

        title = (page_title or "").strip()
        # 如果已有规范化标题（包含“页面-”等），直接返回
        if title and ("页面-" in title or "中心-" in title):
            return title

        full_text = (ocr_text or "").strip()
        layout = layout or {}
        layout_page_type = str(layout.get("page_type") or "").strip()

        # -------- 1. 判定页面前缀（计划页面 / 个人中心 / 首页 等）--------
        prefix = default_prefix or ""

        # 优先使用 layout.page_type
        if not prefix and layout_page_type:
            for pfx, keywords in self.page_prefix_keywords.items():
                if any(kw in layout_page_type for kw in keywords):
                    prefix = pfx
                    break

        # 再从 OCR 文本中查找关键词
        if not prefix and full_text:
            for pfx, keywords in self.page_prefix_keywords.items():
                if any(kw in full_text for kw in keywords):
                    prefix = pfx
                    break

        # 如果还没有，就尝试从原始 title 中提取
        if not prefix and title:
            if "计划" in title or "目标" in title:
                prefix = "计划页面"
            elif "个人" in title or "中心" in title or "我的" in title:
                prefix = "个人中心"

        if not prefix:
            prefix = "页面"

        # -------- 2. 判定功能/子模块后缀（添加计划项目 / 今日目标 / 我的计划-更改计划 等）--------
        suffix_parts: list[str] = []

        text_for_intent = f"{layout.get('description', '')} {full_text}".strip()

        def text_contains(*keywords: str) -> bool:
            return all(k in text_for_intent for k in keywords)

        def any_contains(*keywords: str) -> bool:
            return any(k in text_for_intent for k in keywords)

        # 2.1 添加/新建计划类页面
        if text_contains("添加", "计划") or text_contains("新增", "计划") or any_contains("创建计划", "新建计划"):
            suffix_parts.append("添加计划项目")
            if any_contains("生成计划", "生成方案", "生成"):
                suffix_parts.append("生成计划")

        # 2.2 今日目标 / 当日目标
        if any_contains("今日目标", "今天目标", "当日目标"):
            suffix_parts.append("今日目标")

        # 2.3 我的计划 / 自定义计划
        if any_contains("我的计划", "自定义计划"):
            suffix_parts.append("我的计划")
            if any_contains("更改", "修改", "编辑", "调整"):
                suffix_parts.append("更改计划")

        # 2.4 其它常见子功能可按需继续扩展

        # 如果没有匹配到任何后缀，尝试从原始标题中提取有用的信息
        if not suffix_parts and title:
            # 取掉可能的“页面”前缀，只保留后半部分
            if "页面" in title:
                tail = title.split("页面", 1)[-1].lstrip("- ")
                if tail:
                    suffix_parts.append(tail)
            else:
                suffix_parts.append(title)

        # -------- 3. 组装最终标题 --------
        if suffix_parts:
            final_title = prefix + "-" + "-".join(suffix_parts)
        else:
            final_title = prefix

        # 如果仍然非常泛泛，再附加一个截图ID，避免完全看不出差异
        if screenshot_id is not None and final_title in ("页面", "计划页面", "个人中心"):
            final_title = f"{final_title}-{screenshot_id}"

        return final_title
    
    def _generate_scenario_description(self, scenario: Dict[str, Any]) -> str:
        """生成场景描述"""
        screenshots = scenario.get('screenshots', [])
        scenario_type = scenario.get('scenario_type', '')
        count = len(screenshots)
        
        if count == 0:
            return "无截图"
        
        # 提取标题列表
        titles = [
            s.get('page_title', '未知页面')
            for s in screenshots
            if s.get('page_title')
        ]
        
        if titles:
            unique_titles = list(set(titles))[:3]  # 最多显示3个标题
            titles_str = '、'.join(unique_titles)
            if len(unique_titles) < len(titles):
                titles_str += f"等{count}个界面"
        else:
            titles_str = f"{count}个界面"
        
        return f"{scenario_type}场景，包含{titles_str}"


# 全局实例
scenario_analyzer = ScenarioAnalyzer()






