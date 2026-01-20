"""
Enhanced test script generator with comprehensive coverage and Midscene APIs
Generates one test class per screenshot with full element operation coverage
"""
import json
import hashlib
import asyncio
from pathlib import Path
from typing import Dict, Any, List, Optional, Set
from dataclasses import dataclass, asdict
from enum import Enum
import uuid
from datetime import datetime
import re
from loguru import logger

from app.utils.ai_models import qwen_vl_client, deepseek_client
from app.core.config import settings
from app.services.midscene_service import midscene_service
from app.services.enhanced_ui_analysis import enhanced_ui_analysis_service
from app.services.midscene_script_generator import midscene_script_generator
from app.core.safe_test_enhancer import safe_test_enhancer
from app.core.intelligent_assertion import intelligent_assertion_engine
from app.core.smart_scroll_handler import smart_scroll_handler
from app.ai.ios_reference_resources import (
    IOS_CONFIG_TEMPLATE,
    IOS_REQUIREMENTS,
    IOS_RUN_INSTRUCTIONS,
    IOS_FEATURE_HIGHLIGHTS,
)
from app.ai.reference_snippets import (
    WEB_REFERENCE_SNIPPET,
    ANDROID_REFERENCE_SNIPPET,
    IOS_REFERENCE_SNIPPET,
    COMMON_HELPERS_SNIPPET,
    WEB_HELPERS_SNIPPET,
    ANDROID_HELPERS_SNIPPET,
    IOS_HELPERS_SNIPPET,
)
from app.ai.script_helpers import clean_texts


class PlatformType(Enum):
    """Platform types"""
    WEB = "web"
    ANDROID = "android"
    IOS = "ios"


@dataclass
class ElementInfo:
    """UI element information"""
    element_id: str
    type: str  # button, input, text, image, etc.
    text: Optional[str] = None
    description: Optional[str] = None
    selector: Optional[str] = None
    resource_id: Optional[str] = None
    xpath: Optional[str] = None
    coordinates: Optional[Dict[str, int]] = None
    attributes: Optional[Dict[str, Any]] = None
    possible_actions: List[str] = None

    def __post_init__(self):
        if self.possible_actions is None:
            self.possible_actions = []


@dataclass
class ScreenshotAnalysis:
    """Screenshot analysis result"""
    screenshot_id: str
    md5_hash: str
    platform: PlatformType
    elements: List[ElementInfo]
    page_context: Optional[str] = None
    business_context: Optional[str] = None
    navigation_flow: Optional[List[str]] = None
    timestamp: str = None

    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.now().isoformat()


class EnhancedScriptGenerator:
    """增强的脚本生成器"""
    
    def __init__(self):
        """初始化生成器"""
        self.qwen_vl = qwen_vl_client
        self.deepseek = deepseek_client
        self.midscene = midscene_service
        self.enhanced_analysis = enhanced_ui_analysis_service
        self.midscene_generator = midscene_script_generator

        # Element action mapping for comprehensive coverage
        self.element_action_map = {
            'button': ['click', 'tap', 'verify_visible', 'verify_enabled'],
            'input': ['type_text', 'fill', 'clear', 'verify_placeholder', 'verify_enabled'],
            'text_field': ['type_text', 'fill', 'clear', 'verify_placeholder', 'verify_enabled'],
            'text': ['verify_text', 'verify_visible', 'get_text'],
            'link': ['click', 'verify_href', 'verify_visible'],
            'image': ['verify_visible', 'verify_loaded', 'get_alt_text'],
            'checkbox': ['check', 'uncheck', 'verify_checked', 'click'],
            'radio': ['select', 'verify_selected', 'click'],
            'dropdown': ['select_option', 'verify_options', 'expand', 'collapse'],
            'list': ['select_item', 'verify_count', 'scroll_to_item'],
            'table': ['verify_row_count', 'get_cell_text', 'verify_sorted'],
            'slider': ['set_value', 'verify_value', 'drag'],
            'date_picker': ['set_date', 'verify_date', 'open_calendar'],
            'file_upload': ['upload_file', 'verify_file_uploaded'],
            'menu': ['select_menu_item', 'verify_menu_open'],
            'tab': ['switch_tab', 'verify_active_tab'],
            'modal': ['close_modal', 'verify_modal_visible'],
            'toast': ['verify_message', 'wait_for_disappear'],
            'progress': ['verify_progress', 'wait_for_completion']
        }
    
    def _safe_text(self, value: Any, max_length: Optional[int] = None) -> str:
        """
        确保插入到 f-string / prompt 中的内容不会触发格式化错误
        统一转为字符串、裁剪长度并转义花括号
        """
        if value is None:
            text = ""
        else:
            text = str(value).strip()
        if max_length is not None:
            text = text[:max_length]
        return text.replace("{", "{{").replace("}", "}}")
    
    def _summarize_element_for_prompt(
        self,
        elem: Dict[str, Any],
        index: int
    ) -> tuple[str, str, str]:
        """
        为提示词生成更友好的元素描述。
        
        规则：
        - 如果有 text/description，则优先使用；
        - 如果 type 为 \"unknown\" 或 text/description 都为空，
          尝试用 region + visual_features + possible_actions 描述形状/功能，
          避免在提示词里出现 \"unknown 元素\" 这类信息。
        """
        # 原始字段
        raw_type = (elem.get("type") or "").strip()
        raw_text = (elem.get("text") or "").strip()
        raw_desc = (elem.get("description") or "").strip()
        visual_features = elem.get("visual_features") or []
        possible_actions = elem.get("possible_actions") or []
        
        # 区域信息（来自 Qwen-VL 的 position.region）
        region = (
            (elem.get("region") or "")
            or str(elem.get("position", {}).get("region") or "")
        ).lower()
        region_map = {
            "top-left": "左上角",
            "top-center": "上方中间",
            "top-right": "右上角",
            "center-left": "中间偏左",
            "center": "中间",
            "center-right": "中间偏右",
            "bottom-left": "左下角",
            "bottom-center": "下方中间",
            "bottom-right": "右下角",
        }
        region_cn = region_map.get(region, "")
        
        # 1) 类型展示：避免直接输出 \"unknown\"
        raw_type_lower = raw_type.lower()
        is_unknown_type = (not raw_type) or (raw_type_lower == "unknown")
        if not is_unknown_type:
            display_type = raw_type
        else:
            # 根据可能操作推断一个更自然的类型
            actions_lower = [str(a).lower() for a in possible_actions]
            if any(a in ("click", "tap") for a in actions_lower):
                display_type = "按钮"
            elif any(a in ("fill", "send_keys", "input") for a in actions_lower):
                display_type = "输入框"
            elif any(a in ("scroll", "swipe") for a in actions_lower):
                display_type = "可滚动区域"
            else:
                display_type = "元素"
        
        # 2) 可见名称：优先 text/description，其次用区域+视觉特征
        if raw_text:
            display_name = raw_text
        elif raw_desc:
            display_name = raw_desc
        else:
            # 视觉特征（颜色/形状/图标等）
            visual_text = ""
            if visual_features:
                # 取前1-2条特征，避免提示词过长
                visual_text = "，".join(str(v) for v in visual_features[:2])
            
            if region_cn and visual_text:
                display_name = f"{region_cn}的{visual_text}"
            elif region_cn:
                display_name = f"{region_cn}的{display_type}"
            elif visual_text:
                display_name = f"{visual_text}"
            else:
                # 最兜底：按序号命名，避免出现 \"unknown-1\" 这类描述
                display_name = f"第{index + 1}个{display_type}"
        
        # 3) 描述：如果原始 description 为空，同样用区域/视觉特征兜底
        if raw_desc:
            display_desc = raw_desc
        else:
            visual_text = ""
            if visual_features:
                visual_text = "，".join(str(v) for v in visual_features[:2])
            
            if region_cn and visual_text:
                display_desc = f"{region_cn}区域的{display_type}，特征：{visual_text}"
            elif region_cn:
                display_desc = f"{region_cn}区域的{display_type}"
            elif visual_text:
                display_desc = f"{display_type}，特征：{visual_text}"
            else:
                display_desc = f"未命名{display_type}"
        
        # 统一做转义和长度裁剪，避免打乱 prompt 结构
        safe_name = self._safe_text(display_name, max_length=100)
        safe_type = self._safe_text(display_type, max_length=50)
        safe_desc = self._safe_text(display_desc, max_length=150)
        
        return safe_name, safe_type, safe_desc
    
    async def generate_scenario_based_script(
        self,
        scenarios: List[Dict[str, Any]],
        platform: str,
        project_config: Optional[Dict[str, Any]] = None
    ) -> str:
        """
        生成基于场景的测试脚本
        
        Args:
            scenarios: 场景列表，每个场景包含页面标题、截图路径、元素信息等
            platform: 平台类型 (web, android, ios)
            project_config: 项目配置（首页URL、应用包名等）
            
        Returns:
            完整的测试脚本代码
        """
        logger.info(f"Generating scenario-based script for {len(scenarios)} scenarios on {platform}")
        
        # 1. 使用 Qwen-VL-Plus 分析每个场景的截图，提取元素信息
        enhanced_scenarios = []
        for scenario in scenarios:
            # 处理场景中的截图列表
            screenshots = scenario.get('screenshots', [])
            scenario_elements = []
            
            for screenshot_data in screenshots:
                screenshot_path = screenshot_data.get('screenshot_path')
                if screenshot_path:
                    try:
                        elements = await self._analyze_screenshot_with_qwen_vl(
                            screenshot_path, platform
                        )
                        scenario_elements.extend(elements)
                    except Exception as e:
                        logger.warning(f"Failed to analyze screenshot {screenshot_path}: {e}")
            
            scenario['elements'] = scenario_elements
            enhanced_scenarios.append(scenario)
        
        # 2. 构建增强的提示词，融入项目已有的智能断言和场景化思路
        prompt = self._build_enhanced_prompt(
            enhanced_scenarios, platform, project_config
        )
        
        # 3. 使用 GPT-5-Codex 生成脚本
        script = await self.deepseek.generate(
            prompt=prompt,
            max_tokens=8000,
            temperature=0.1
        )
        
        # 4. 清理和格式化脚本
        script = self._clean_script(script)
        
        # 5. 增强脚本（添加错误处理、智能等待等）
        enhanced_script = await self._enhance_script(script, platform)
        
        return enhanced_script
    
    async def _analyze_screenshot_with_qwen_vl(
        self,
        screenshot_path: str,
        platform: str
    ) -> List[Dict[str, Any]]:
        """使用 Qwen-VL-Plus 分析截图，提取元素信息"""
        try:
            elements = self.qwen_vl.extract_elements(screenshot_path, platform)
            logger.info(f"Extracted {len(elements)} elements from screenshot")
            return elements
        except Exception as e:
            logger.error(f"Error analyzing screenshot: {e}")
            return []
    
    def _build_prompt_with_graphrag_context(
        self,
        batch_scenarios: List[Dict[str, Any]],
        graphrag_context: List[Dict[str, Any]],
        platform: str,
        project_config: Optional[Dict[str, Any]]
    ) -> str:
        """
        构建包含GraphRAG上下文的提示词
        
        Args:
            batch_scenarios: 场景列表
            graphrag_context: GraphRAG上下文信息（从Redis/Neo4j获取）
            platform: 平台类型
            project_config: 项目配置
            
        Returns:
            完整的提示词
        """
        # 获取首页信息
        home_page = project_config.get('home_page', {}) if project_config else {}
        home_url = self._safe_text(home_page.get('url', ''))
        home_activity = self._safe_text(home_page.get('activity', ''))
        
        # 构建场景描述（使用rerank后的组件和交互）
        scenario_descriptions = []
        action_requirements = []
        for idx, scenario in enumerate(batch_scenarios):
            # 使用截图名称（page_title）而不是ID
            scenario_name_raw = scenario.get('page_title') or scenario.get('screenshot_name') or f'场景{idx+1}'
            screenshot_name_raw = scenario.get('screenshot_name') or scenario.get('page_title') or f'截图{idx+1}'
            scenario_name = self._safe_text(scenario_name_raw)
            screenshot_name = self._safe_text(screenshot_name_raw)
            elements = scenario.get('elements', [])
            interactions = scenario.get('interactions', [])
            ocr_text_raw = scenario.get('ocr_text', '')
            ocr_text_display = self._safe_text(ocr_text_raw, max_length=500) if ocr_text_raw else '无'
            relationships = scenario.get('relationships', {})
            
            scenario_desc = f"""
场景 {idx + 1}: {scenario_name}
- 截图名称: {screenshot_name}
- 页面标题: {scenario_name}
- OCR识别文本: {ocr_text_display}
- UI元素数量: {len(elements)} (已通过rerank排序，优先显示最相关的元素)
- 交互元素数量: {len(interactions)} (已通过rerank排序)
- 关键元素（按相关性排序，必须严格按照这些元素生成脚本）:
"""
            # 显示rerank后的元素（最多显示前15个，确保AI能看到所有相关元素）
            for elem_idx, elem in enumerate(elements[:15]):
                elem_text, elem_type, elem_desc = self._summarize_element_for_prompt(elem, elem_idx)
                possible_actions = elem.get('possible_actions', [])
                sanitized_actions = [
                    self._safe_text(action) for action in possible_actions[:5]
                ] if possible_actions else []
                actions_str = ", ".join(sanitized_actions) if sanitized_actions else "click"
                # 强调元素文本和描述，确保AI使用这些信息
                scenario_desc += f"  - {elem_type}: 文本=\"{elem_text}\", 描述=\"{elem_desc}\", 可操作={actions_str}\n"
            
            # 显示rerank后的交互
            if interactions:
                scenario_desc += "- 关键交互（按相关性排序，必须严格按照这些交互生成脚本）:\n"
                for inter in interactions[:10]:
                    inter_type = self._safe_text(inter.get('type', 'unknown'))
                    inter_target = self._safe_text(inter.get('target', ''))
                    inter_desc = self._safe_text(inter.get('description', ''), max_length=150)
                    scenario_desc += f"  - {inter_type}: 目标=\"{inter_target}\", 描述=\"{inter_desc}\"\n"
            
            # 添加GraphRAG关系信息
            if relationships:
                scenario_desc += "- 页面关系信息:\n"
                if isinstance(relationships, dict):
                    if relationships.get("relationships"):
                        scenario_desc += f"  关联页面数量: {len(relationships.get('relationships', []))}\n"
            
            scenario_descriptions.append(scenario_desc)
            
            # 构建必须覆盖的界面操作，确保模型输出与截图绑定
            action_section = [
                f"### 场景 {idx + 1} - {scenario_name}",
                f"截图: {screenshot_name}",
                "以下操作必须按照顺序在脚本中实现，禁止省略或替换为泛化描述："
            ]
            
            if elements:
                # 为了尽可能覆盖界面中所有可操作的组件，这里不再过度截断元素数量，
                # 但仍做一个合理上限，防止提示词过长。
                for elem_idx, elem in enumerate(elements[:20]):
                    elem_text, elem_type, elem_desc = self._summarize_element_for_prompt(elem, elem_idx)
                    possible_actions = elem.get('possible_actions') or ["点击"]
                    sanitized_actions = [self._safe_text(a) for a in possible_actions if a]
                    if not sanitized_actions:
                        sanitized_actions = ["点击"]
                    actions_str = " / ".join(sanitized_actions)
                    action_section.append(
                        (
                            f"- 对元素「{elem_text}」({elem_type}) 使用 `await agent.ai_action()` "
                            f"依次覆盖所有可用操作：{actions_str}；元素描述：{elem_desc or '无'}"
                        )
                    )
            else:
                action_section.append("- 当前场景缺少结构化元素，请根据 OCR 文本逐一操作关键文案。")
            
            if interactions:
                action_section.append(
                    "同步实现以下交互提示（如有长按、短按、滑动、缩放等手势，必须在脚本中体现）："
                )
                for inter in interactions[:10]:
                    inter_desc = inter.get('description') or inter.get('target') or "关键交互"
                    inter_desc = self._safe_text(inter_desc)
                    action_section.append(f"  * {inter_desc}")
            
            action_requirements.append('\n'.join(action_section) + '\n')
        
        # 构建GraphRAG上下文描述
        graphrag_section = ""
        if graphrag_context:
            graphrag_section = "\n## GraphRAG上下文信息（从Redis/Neo4j获取）\n"
            graphrag_section += "以下信息来自图数据库和向量存储，包含页面之间的关系和embedding信息：\n\n"
            
            for ctx in graphrag_context:
                # 使用截图名称而不是ID
                screenshot_name = ctx.get('screenshot_name') or ctx.get('page_title') or f"截图{ctx.get('screenshot_id', 'unknown')}"
                screenshot_name = self._safe_text(screenshot_name)
                graphrag_section += f"- 截图名称: {screenshot_name}\n"
                graphrag_section += f"  页面标题: {self._safe_text(ctx.get('page_title'))}\n"
                graphrag_section += f"  已生成embedding: {'是' if ctx.get('has_embedding') else '否'}\n"
                graphrag_section += f"  已进行rerank: {'是' if ctx.get('has_reranked') else '否'}\n"
                if ctx.get('has_reranked'):
                    graphrag_section += f"  Rerank后的组件数量: {ctx.get('reranked_components_count', 0)}\n"
                    graphrag_section += f"  Rerank后的交互数量: {ctx.get('reranked_interactions_count', 0)}\n"
                graphrag_section += "\n"
        
        # 构建完整的提示词（必须使用 midscene 格式）
        if platform == "web":
            framework = "midscene-python with SeleniumWebPage 或 PlaywrightWebPage"
            import_example = "from midscene import Agent\nfrom midscene.web import SeleniumWebPage"
        elif platform == "android":
            framework = "midscene-python with AndroidAgent"
            import_example = "from midscene.android import AndroidAgent"
        elif platform == "ios":
            # iOS 使用独立的 midscene-python-ios SDK
            framework = "midscene.ios with IOSAgent"
            import_example = "from midscene.ios import IOSAgent"
        else:
            framework = "midscene-python with SeleniumWebPage"
            import_example = "from midscene import Agent\nfrom midscene.web import SeleniumWebPage"
        
        prompt = f"""你是一个专业的自动化测试工程师，请根据以下场景信息和GraphRAG上下文生成基于 midscene-python 的自动化测试脚本。

**重要：必须使用 midscene-python 格式，禁止使用 Playwright 或 Appium 的原生 API！**

## 项目配置
- 平台: {platform}
- 使用框架: {framework}
- 导入示例: {import_example}

## 测试场景（按页面标题组织，元素已通过rerank排序）
{''.join(scenario_descriptions)}
{graphrag_section}
## 必须覆盖的界面操作（严格引用对应截图的元素）
{''.join(action_requirements)}
## 核心要求（必须严格遵守）

### 1. 基本结构和导入（必须使用 midscene）

**Web 平台（Selenium）：**
```python
import asyncio
from midscene import Agent
from midscene.web import SeleniumWebPage
```

**Web 平台（Playwright）：**
```python
import asyncio
from midscene import Agent
from midscene.web import PlaywrightWebPage
```

**Android 平台：**
```python
import asyncio
from midscene.android import AndroidAgent
```

### 2. 函数结构（必须使用 midscene 格式）
- 使用 async def 定义异步测试函数，函数名必须以 `test_` 开头
- 每个场景一个函数
- 函数体内至少包含一条断言（如 `await agent.ai_assert("...")`），否则视为无效
- 在 `if __name__ == "__main__":` 中使用 `asyncio.run()` 运行函数

**Web 平台（Selenium）：**
- **必须使用** `with SeleniumWebPage.create(headless=False) as page:` 创建页面
- **必须使用** `agent = Agent(page)` 创建智能代理
- **导航使用** `await page.navigate_to("URL")`（page 的方法）
- **所有操作必须使用** agent 的方法，禁止直接使用 page 的原生方法

**Web 平台（Playwright）：**
- **必须使用** `async with await PlaywrightWebPage.create(headless=False) as page:` 创建页面
- **必须使用** `agent = Agent(page)` 创建智能代理
- **导航使用** `await page.navigate_to("URL")`（page 的方法）
- **所有操作必须使用** agent 的方法，禁止直接使用 page 的原生方法

**Android 平台：**
- **必须使用** `agent = await AndroidAgent.create()` 直接创建代理
- **启动应用使用** `await agent.launch_app("包名")`
- **所有操作必须使用** agent 的方法

### 3. Midscene 核心 API（必须使用）
- 推荐在脚本开头粘贴共用辅助函数片段：COMMON_HELPERS_SNIPPET (包含 handle_popups / wait_for_stable / list_navigation)

**Web 平台（Selenium）：**
- **`with SeleniumWebPage.create(headless=False) as page:`** - 创建页面实例
- **`agent = Agent(page)`** - 创建智能代理
- **`await page.navigate_to("URL")`** - 导航到页面（page 的方法）
- **`await agent.ai_action("操作描述")`** - 执行操作（点击、输入等）
- **`await agent.ai_extract({{...}})`** - 提取数据（支持字典格式）
- **`await agent.ai_assert("断言描述")`** - 智能断言

**Web 平台（Playwright）：**
- **`async with await PlaywrightWebPage.create(headless=False) as page:`** - 创建页面实例
- **`agent = Agent(page)`** - 创建智能代理
- **`await page.navigate_to("URL")`** - 导航到页面
- 其他 API 与 Selenium 相同

**Android 平台：**
- **`agent = await AndroidAgent.create()`** - 直接创建 Android 代理（不需要先创建 page）
- **`await agent.launch_app("包名")`** - 启动应用
- **`await agent.ai_action("操作描述")`** - 执行操作
- **`await agent.ai_extract({{...}})`** - 提取数据
- **`await agent.back()`** - 返回上一页

### 4. 关键要求（必须严格遵守）

#### 4.1 严格按照解析数据生成（最重要）
- **必须严格按照从qwen-vl-ocr和qwen-vl-plus解析得到的存储到neo4j、redis、mysql的数据生成脚本**
- **数据来源说明：**
  - **界面布局（layout_structure）**：来自qwen-vl-plus的视觉分析结果，存储在Redis和Neo4j中
  - **组件（components）**：来自qwen-vl-plus识别的所有UI组件，包含类型、位置、文本、描述等信息
  - **可操作组件（interactions）**：来自qwen-vl-plus识别的可交互元素，包含操作类型（click、fill、scroll等）
  - **文本（ocr_text）**：来自qwen-vl-ocr识别的所有文本内容
  - **图片（images）**：来自qwen-vl-plus识别的图片元素信息
- **禁止自己猜想或添加不存在的元素和操作**
- **只能使用场景描述中明确列出的元素和文本**
- **操作描述必须与OCR文本和元素描述完全匹配**
- 例如：如果OCR文本是"登录"，元素描述是"登录按钮"，则使用 `await agent.ai_action("点击登录按钮")`，而不是 `await agent.ai_action("点击提交")`

#### 4.2 只保留与截图页面相关的内容
- **禁止添加以下无关内容：**
  - 回到首页的操作（除非场景中明确包含首页）
  - 智能校验（除非场景中明确需要）
  - 滚动操作（除非场景中明确需要）
  - 异常处理（使用简单的try-except即可，不要添加复杂的错误处理逻辑）
  - 页面跳转（除非场景中明确包含多个页面）
- **只生成与当前截图页面直接相关的操作**
- **每个函数只测试一个页面，不要添加页面间的跳转**

#### 4.3 使用Rerank后的元素
- **优先使用rerank排序后的元素和交互**（这些元素已经通过embedding和rerank模型进行了相关性排序）
- 元素列表已经按照与OCR文本和页面描述的相关性进行了排序
- 优先使用排序靠前的元素进行测试操作
- **使用 midscene 的 ai_action 时，直接描述要操作的元素即可**，例如：`await agent.ai_action("点击登录按钮")`
- **操作描述必须与元素文本或描述完全匹配**

#### 4.4 严格关联截图元素（新增）
- 所有 `agent.ai_action`、`agent.ai_extract`、`agent.ai_assert` 必须引用 `必须覆盖的界面操作` 中列出的具体元素或交互
- 禁止生成诸如“点击按钮”“输入内容”这类与截图无关的通用描述
- 如果元素提供了文本/描述，操作描述中必须逐字包含该文本，例如：元素文本为“立即登录”，则必须写 `await agent.ai_action("点击立即登录按钮")`
- 若某个场景未提供结构化元素，必须显式说明并使用 OCR 文本逐一生成操作，确保步骤数量不少于 3 条

#### 4.5 API使用要求
- **禁止使用** `page.click()`, `page.fill()`, `page.locator()` 等 Playwright 原生 API
- **禁止使用** `driver.find_element()`, `driver.tap()` 等 Appium 原生 API
- **必须使用** `await agent.ai_action("操作描述")` 替代所有操作
- **必须使用** `await agent.ai_extract({{...}})` 进行数据提取（支持字典格式）
- **必须使用** `await agent.ai_assert("断言描述")` 进行断言验证

#### 4.6 界面覆盖要求（每个截图一个完整脚本）
- **每个界面截图必须生成一个可以独立运行的完整测试脚本**，脚本内部包含登录/进入该页面的必要步骤和对该页面的全面操作
- **必须覆盖所有可操作的UI组件**：按钮、菜单、Tab、输入框、复选框、开关、列表项、分页器等，不能只操作其中一部分
- 对于支持多种交互方式的组件（如同时支持点击、长按、左滑/右滑、缩放等），脚本中应分别使用多条 `await agent.ai_action("...")` 语句覆盖这些操作
- 对于可滚动区域（列表、表格等），必须至少包含一次向下滚动和必要时的向上滚动操作，例如：`await agent.ai_action("在固件列表中向下滑动")`
- 对于 Tab / 轮播 / 分页这类“切换视图”的组件，必须测试所有可见选项的切换（例如“进行中/未开始/已结束”三个 Tab）
- 若交互分析中包含“长按、短按、左滑、右滑、缩放、拖拽”等手势描述，脚本中必须显式包含对应的 ai_action 调用，例如：`await agent.ai_action("长按道具列表中的第一个道具")`

### 5. 代码质量
- 代码结构清晰，易于维护
- 添加详细的中文注释（使用 `#` 注释）
- 使用 `print()` 输出关键步骤信息，如 `print("🌐 Web Automation Example")`
- 函数末尾使用 `print("✅ ... completed successfully!")` 表示成功完成
- 使用简单的 try-except 捕获异常，不要添加复杂的错误处理逻辑

        ## 输出要求（精简高可靠）
        1. 直接输出 Python 代码（无 Markdown），导入 `asyncio`。
        2. Web 用 Playwright：`from midscene import Agent`, `from midscene.web import PlaywrightWebPage`，`async with await PlaywrightWebPage.create(headless=False) as page:`
        3. Android：`from midscene.android import AndroidAgent`，`agent = await AndroidAgent.create()`；iOS：`from midscene.ios import IOSAgent` + pytest fixture（`setup.agent`）。
        4. 仅用 `await agent.ai_action/ai_extract/ai_assert`（iOS 用 `setup.agent`）；每个场景 = `test_` 开头异步函数/方法，至少一条断言；Web/Android 文件尾 `if __name__ == "__main__": asyncio.run(...)`。
        5. pytest+allure：`@pytest.mark.asyncio` + `@allure.suite/feature/story/title`，步骤用 `with allure.step("..."):`；失败时 `page.screenshot` 或 midscene 截图并 `allure.attach`。
        6. 场景命名基于截图/页面标题（`test_<screenshot_slug>`），禁止 `unknown/scene1`。
        7. 数据驱动：`pytest.mark.parametrize` 或循环，当前参数附到 Allure。
        8. 自动滚动/重试：未找到元素时上下/左右滚动 1~2 次后再操作/断言。
        9. 分布式：无全局可变状态，用例独立创建/关闭 agent，兼容 `pytest -n auto`/CI。
        10. 页面校验与自动跳转：用例开头校验标题/关键元素；若不匹配，使用 `agent.ai_action` 组合“返回/关闭弹窗/点击入口/滚动查找”进入目标页面；仍失败时从首页开始遍历入口（`agent.ai_action("返回首页")`，逐项点击/滚动搜索）直至定位目标，再执行步骤。
        11. 轻量辅助封装（可内联）：
        ```python
        async def safe_action(agent, desc, retry=2, page=None):
            for i in range(retry):
                try: return await agent.ai_action(desc)
                except Exception:
                    if page: await page.screenshot(path=f"fail_{i}.png")
                    if i==retry-1: raise
                    await asyncio.sleep(1)
        async def safe_assert(agent, desc, retry=2, page=None):
            for i in range(retry):
                try: return await agent.ai_assert(desc)
                except Exception:
                    if page: await page.screenshot(path=f"assert_fail_{i}.png")
                    if i==retry-1: raise
                    await asyncio.sleep(1)
        ```
        12. 禁止类名/函数名/场景名使用 `unknown/场景1`，按页面标题/OCR 生成可读名称。
        13. 严格基于 qwen-vl-ocr + qwen-vl-plus 解析并存储到 Neo4j/Redis/MySQL 的数据生成脚本，禁止臆造。
        14. 可参考 `UIAuto/Midscene-Python`（Web/Android）与 `midscene-python-ios`（iOS `IOSAgent` + pytest/allure）用法。

        ### 示例模板（pytest + allure + midscene）
        **Web (Selenium) 示例：**
        ```python
        import asyncio, pytest, allure
        from midscene import Agent
        from midscene.web import SeleniumWebPage

        @allure.suite("登录页")
        @allure.feature("登录")
        @allure.title("使用有效账号登录")
        @pytest.mark.asyncio
        async def test_login_page_valid():
            with SeleniumWebPage.create(headless=False) as page:
                agent = Agent(page)
                await page.navigate_to("https://example.com/login")
                with allure.step("输入账号密码"):
                    await agent.ai_action("在用户名输入框输入 'demo@example.com'")
                    await agent.ai_action("在密码输入框输入 'password123'")
                with allure.step("点击登录并校验首页"):
                    await agent.ai_action("点击登录按钮")
                    await agent.ai_assert("页面显示欢迎信息")
                print("✅ Web login completed successfully!")

        if __name__ == "__main__":
            asyncio.run(test_login_page_valid())
        ```

        **Android 示例（含弹窗/滑动/断言）：**
        ```python
        import asyncio, pytest, allure
        from midscene.android import AndroidAgent

        @allure.suite("首页")
        @allure.feature("首屏操作")
        @pytest.mark.asyncio
        async def test_home_screen():
            agent = await AndroidAgent.create()
            await agent.launch_app("com.demo.app")
            with allure.step("处理权限和广告弹窗"):
                await agent.ai_action("点击允许按钮")
                await agent.ai_action("关闭广告弹窗")
            with allure.step("下滑到商品列表底部并断言展示"):
                await agent.ai_action("在商品列表向下滑动")
                await agent.ai_assert("列表显示商品卡片")
            with allure.step("左右滑动轮播图"):
                await agent.ai_action("在轮播区域向左滑动")
                await agent.ai_action("在轮播区域向右滑动")
            print("✅ Android home screen passed")

        if __name__ == "__main__":
            asyncio.run(test_home_screen())
        ```

        **数据驱动示例：**
        ```python
        @pytest.mark.parametrize("username,password", [("user1","pwd1"), ("user2","pwd2")])
        @pytest.mark.asyncio
        async def test_login_ddt(username, password):
            with SeleniumWebPage.create(headless=False) as page:
                agent = Agent(page)
                await page.navigate_to("https://example.com/login")
                await agent.ai_action(f"在用户名输入框输入 '{username}'")
                await agent.ai_action(f"在密码输入框输入 '{password}'")
                await agent.ai_action("点击登录按钮")
                await agent.ai_assert("登录成功或出现错误提示")
                allure.attach(str({"username": username}), "params", allure.attachment_type.TEXT)
        ```

        **iOS (IOSAgent) 关键能力参考：**
        - 设备封装：`IOSDevice` 支持 `tap/long_press/drag/type_text/key_press/hotkey`
        - 滚动与手势：`scroll_up/scroll_down/scroll_left/scroll_right`，`pull_down`（下拉刷新）、`pull_up`（上拉加载），`scroll_until_top/bottom/left/right`
        - AI 操作：`IOSAgent.ai_tap("点击返回按钮")`、`ai_input("在手机号输入框输入", "138****8888")`、`ai_query("页面的主标题是什么")`
        - 断言：使用 `await setup.agent.ai_assert("页面显示订单列表")`（或在同级封装中使用 ai_query/ai_action + assert 逻辑）
        - 异常/弹窗处理：在用例步骤中显式添加 `ai_tap("点击允许")`、`ai_tap("关闭广告弹窗")`、`ai_tap("关闭崩溃提示")`

请严格按照以上要求生成 midscene 格式的测试脚本："""
        return prompt
    
    def _build_enhanced_prompt(
        self,
        scenarios: List[Dict[str, Any]],
        platform: str,
        project_config: Optional[Dict[str, Any]]
    ) -> str:
        """构建增强的提示词（使用GPT-5-Codex生成脚本）"""
        
        # 获取首页信息
        home_page = project_config.get('home_page', {}) if project_config else {}
        home_url = self._safe_text(home_page.get('url', ''))
        home_activity = self._safe_text(home_page.get('activity', ''))
        
        # 构建场景描述（包含组件唯一标识和操作类型）
        # 控制提示长度：限制元素/交互/截图数量，避免 token 过长
        scenario_descriptions = []
        max_scenarios = min(len(scenarios), 5)
        for idx, scenario in enumerate(scenarios[:max_scenarios]):
            scenario_name_raw = scenario.get('scenario_name', scenario.get('page_title', f'场景{idx+1}'))
            scenario_name = self._safe_text(scenario_name_raw)
            ocr_text_clean = "\\n".join(clean_texts((scenario.get('ocr_text') or "").splitlines(), max_len=120))
            # 基础清洗：去重、截断
            raw_elements = scenario.get('elements') or []
            seen_text = set()
            elements = []
            for elem in raw_elements:
                text_val = self._safe_text((elem.get('text') or elem.get('description') or ""), max_length=80)
                if text_val in seen_text:
                    continue
                seen_text.add(text_val)
                elements.append(elem)
                if len(elements) >= 12:
                    break
            screenshots = (scenario.get('screenshots') or [])[:5]
            interactions_raw = scenario.get('interactions') or []
            interactions = []
            for inter in interactions_raw:
                inter_desc_clean = self._safe_text(inter.get('description', ''), max_length=120)
                inter_target_clean = self._safe_text(inter.get('target', ''), max_length=80)
                if not inter_desc_clean and not inter_target_clean:
                    continue
                inter_clean = dict(inter)
                inter_clean['description'] = inter_desc_clean
                inter_clean['target'] = inter_target_clean
                interactions.append(inter_clean)
                if len(interactions) >= 10:
                    break
            
            scenario_desc = f"""
场景 {idx + 1}: {scenario_name}
- 场景描述: {self._safe_text(scenario.get('description', ''))}
- 页面数量: {len(screenshots)}
- UI元素数量: {len(elements)}
- OCR文本摘要: {ocr_text_clean or '无'}
- 关键元素（包含唯一标识和可操作类型）:
"""
            seen_elem_text = set()
            for elem_idx, elem in enumerate(elements):  # 已截断到12
                elem_text, elem_type, _elem_desc = self._summarize_element_for_prompt(elem, elem_idx)
                if elem_text in seen_elem_text:
                    continue
                seen_elem_text.add(elem_text)
                possible_actions = elem.get('possible_actions', [])
                selector_candidates = elem.get('selector_candidates', [])
                
                # 显示最佳选择器
                best_selector = selector_candidates[0] if selector_candidates else {}
                selector_info = ""
                if best_selector:
                    selector_type = best_selector.get('selector_type', 'unknown')
                    selector_strategy = best_selector.get('strategy', 'unknown')
                    selector_info = f" [{selector_type}:{selector_strategy}]"
                
                sanitized_actions = [
                    self._safe_text(action) for action in possible_actions[:5]
                ] if possible_actions else []
                actions_str = ", ".join(sanitized_actions) if sanitized_actions else "click"
                scenario_desc += f"  - {elem_type}: {elem_text}{selector_info} (可操作: {actions_str})\n"
            
            # 列出页面标题和跳转关系
            if screenshots:
                scenario_desc += "- 页面流程:\n"
                for page_idx, screenshot in enumerate(screenshots, 1):
                    page_title = self._safe_text(screenshot.get('page_title', f'页面{page_idx}'))
                    page_url = self._safe_text(screenshot.get('page_url', ''))
                    scenario_desc += f"  {page_idx}. {page_title}"
                    if page_url:
                        scenario_desc += f" ({page_url})"
                    scenario_desc += "\n"
            
            # 追加交互摘要（限 10 条）
            if interactions:
                scenario_desc += "- 关键交互:\n"
                for inter in interactions:
                    inter_type = self._safe_text(inter.get('type', 'unknown'))
                    inter_target = self._safe_text(inter.get('target', ''))
                    inter_desc = self._safe_text(inter.get('description', ''), max_length=120)
                    scenario_desc += f"  - {inter_type}: 目标=\"{inter_target}\" 描述=\"{inter_desc}\"\n"
            
            scenario_descriptions.append(scenario_desc)

        # 如果提示过长，降级为轻量版（截断场景描述）
        combined_len = len("".join(scenario_descriptions))
        logger.info(f"Prompt scenes={max_scenarios}, length={combined_len}")
        logger.debug(f'prompt_metric: scenes={max_scenarios}, length={combined_len}')
        try:
            with open("prompt_metrics.log", "a", encoding="utf-8") as f:
                f.write(f"{combined_len}\t{max_scenarios}\n")
        except Exception:
            pass
        if combined_len > 8000:
            scenario_descriptions = [
                desc[:2000] + "\n(已截断，建议生成轻量版脚本)"
                for desc in scenario_descriptions[:3]
            ]
            logger.info(f"Prompt length {combined_len} exceeds threshold, downgraded to lite version.")
        
        # 构建完整的提示词（必须使用 midscene 格式）
        if platform == "web":
            framework = "midscene-python with SeleniumWebPage 或 PlaywrightWebPage"
            import_example = "from midscene import Agent\nfrom midscene.web import SeleniumWebPage"
        elif platform == "android":
            framework = "midscene-python with AndroidAgent"
            import_example = "from midscene.android import AndroidAgent"
        elif platform == "ios":
            # iOS 使用独立的 midscene-python-ios SDK
            framework = "midscene.ios with IOSAgent"
            import_example = "from midscene.ios import IOSAgent"
        else:
            framework = "midscene-python with SeleniumWebPage"
            import_example = "from midscene import Agent\nfrom midscene.web import SeleniumWebPage"
        
        web_reference_script = WEB_REFERENCE_SNIPPET
        android_reference_script = ANDROID_REFERENCE_SNIPPET
        ios_reference_script = IOS_REFERENCE_SNIPPET
        web_helpers = WEB_HELPERS_SNIPPET
        android_helpers = ANDROID_HELPERS_SNIPPET
        ios_helpers = IOS_HELPERS_SNIPPET
        common_helpers = COMMON_HELPERS_SNIPPET

        prompt = f"""你是一个专业的自动化测试工程师，请根据以下场景信息生成基于 midscene-python 的自动化测试脚本。

如场景数量 > 3 或 token 受限，请优先生成“轻量版”脚本；若 key_only=True 则仅生成最小操作/关键断言（最小登录/导航/核心断言），可选附加操作用注释说明；在资源充足时再输出完整版。

**重要：必须使用 midscene-python 格式，禁止使用 Playwright 或 Appium 的原生 API！**

## 项目配置
- 平台: {platform}
- 首页URL/Activity: {home_url or home_activity}
- 使用框架: {framework}
- 导入示例: {import_example}

## 测试场景（按页面标题组织）
{''.join(scenario_descriptions)}

## 核心要求（必须严格遵守）

### 1. 基本结构和导入（必须使用 midscene）

**Web 平台：**
```python
from midscene import Agent
from midscene.web import SeleniumWebPage  # 或 PlaywrightWebPage

import pytest
import allure
import logging
import asyncio

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
```

**Android 平台：**
```python
from midscene.android import AndroidAgent

import pytest
import allure
import logging
import asyncio

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
```

**iOS 平台（MidScene + pytest + Allure）：**
- 参照“iOS我的页面功能自动化测试”示例（见下方 iOS 平台示例），使用 `IOSMyPageTest` 管理状态、`TestIOSMyPage` + pytest fixture 组织多测试方法
- 允许 `async def` / `pytest.mark.asyncio`，统一通过 `setup.agent` 与 `IOSAgent` 交互
- 必须覆盖权限弹窗、页面断言、滑动手势、家庭活动、导航恢复，并通过 Allure 步骤输出业务语义

    ### 2. 测试函数 / 测试类结构（必须使用 midscene 格式）
    - 使用 pytest 和 allure 装饰器；
    - **iOS 平台**：允许 `async def` + `pytest.mark.asyncio`，必须使用 `IOSMyPageTest`（或场景命名的状态类）管理初始化/权限/导航，再由 `TestIOSMyPage`（或场景命名的 pytest 测试类）组织多个测试方法；
    - **对于同一业务场景中的每张截图，必须至少生成一个独立的测试类**，类名中包含该截图标题的关键字，如 `TestPlanPageAddPlanGenerate`, `TestProfileMyPlanChangePlan`；
    - **每个测试类内部可以包含多个测试方法**，用于覆盖该截图界面上所有可操作的 UI 组件（按钮、输入框、Tab、列表项、滑动手势等）；
    - 使用 @allure.suite、@allure.feature、@allure.story、@allure.title 组织测试用例，保证报告结构清晰，以"场景-截图-测试类-测试方法"层级展现；
    - 不允许生成类似 `async def ios_unknown_scene_test()` 这类脚本式 demo，也不允许在类名/方法名中出现"unknown 场景""场景1"等模糊命名，必须使用业务含义明确的中文或英文短语（如"计划页面-今日目标"、"个人中心-我的计划-更改计划"）。

**Web 平台：**
- **必须使用** `with SeleniumWebPage.create(headless=False) as page:` 创建页面
- **必须使用** `agent = Agent(page)` 创建智能代理
- **导航使用** `await page.navigate_to("URL")`（page 的方法）
- **所有操作必须使用** agent 的方法，禁止直接使用 page 的原生方法

**Android 平台：**
- **必须使用** `agent = await AndroidAgent.create()` 直接创建代理
- **启动应用使用** `await agent.launch_app("包名")`
- **所有操作必须使用** agent 的方法

**iOS 平台：**
- **必须使用** `IOSMyPageTest`（或等价状态类）初始化 `IOSAgent` 并封装权限弹窗、首页校验等逻辑
- **通过 `setup.agent` / `self.agent` 调用** `ai_action`、`ai_assert`、`ai_extract`，并结合 `await asyncio.sleep()` 控制异步节奏
- **所有滑动、权限处理、导航恢复** 都应使用示例中的协程方法和 Allure 步骤描述

### 3. Midscene 核心 API（必须使用）
- 推荐在脚本开头粘贴共用辅助函数片段：COMMON_HELPERS_SNIPPET (包含 handle_popups / wait_for_stable / list_navigation)

**Web 平台（Selenium）：**
- **`with SeleniumWebPage.create(headless=False) as page:`** - 创建页面实例
- **`agent = Agent(page)`** - 创建智能代理
- **`await page.navigate_to("URL")`** - 导航到页面（page 的方法）
- **`await agent.ai_action("操作描述")`** - 执行操作（点击、输入、滚动等）
- **`await agent.ai_extract({{...}})`** - 提取数据（支持字典格式）
- **`await agent.ai_assert("断言描述")`** - 智能断言

**Web 平台（Playwright）：**
- **`async with await PlaywrightWebPage.create(headless=False) as page:`** - 创建页面实例
- **`agent = Agent(page)`** - 创建智能代理
- **`await page.navigate_to("URL")`** - 导航到页面
- 其他 API 与 Selenium 相同

**Android 平台：**
- **`agent = await AndroidAgent.create()`** - 直接创建 Android 代理（不需要先创建 page）
- **`await agent.launch_app("包名")`** - 启动应用
- **`await agent.ai_action("操作描述")`** - 执行操作
- **`await agent.ai_extract({{...}})`** - 提取数据
- **`await agent.back()`** - 返回上一页

### 4. 场景化组织和Setup/Teardown
- **每个场景必须以首页开始（setup），场景结束以回到首页结尾（teardown）**
- 使用 @pytest.fixture(autouse=True) 实现setup和teardown
- 使用 @allure.suite、@allure.story 和 @allure.title 组织测试用例
- 每个场景是一个独立的测试类或测试方法
- Setup示例：
  ```python
  @pytest.fixture(autouse=True)
  def setup(self, page):
      # 每个测试从首页开始
      self.home_page = HomePage(page)
      self.home_page.navigate_to_home()
      yield
      # 每个测试结束后回到首页
      self.home_page.navigate_to_home()
  ```

### 5. 完整示例（Web平台 - Selenium）
```python
import pytest
import allure
import logging
import asyncio
from midscene import Agent
from midscene.web import SeleniumWebPage

logging.basicConfig(level=logging.INFO)

@allure.suite("登录流程测试")
@allure.story("用户登录")
class TestLoginFlow:
    
    @pytest.mark.asyncio
    @allure.title("测试用户登录功能")
    async def test_user_login(self):
        with SeleniumWebPage.create(headless=False) as page:
            agent = Agent(page)
            
            with allure.step("打开登录页面"):
                # 导航到登录页面（使用 page 的方法）
                await page.navigate_to("https://example.com/login")
            
            with allure.step("执行登录操作"):
                # 执行操作（使用 agent 的方法）
                await agent.ai_action("点击登录按钮")
                await agent.ai_action("在用户名输入框输入 'test@example.com'")
                await agent.ai_action("在密码输入框输入 'password123'")
                await agent.ai_action("点击提交按钮")
            
            with allure.step("验证登录结果"):
                # 数据提取（支持字典格式）
                user_info = await agent.ai_extract({{
                    "username": "用户名",
                    "email": "邮箱地址",
                    "last_login": "最后登录时间"
                }})
                print(f"提取的用户信息: {{user_info}}")
                
                # 断言验证
                await agent.ai_assert("页面显示欢迎信息")
                await agent.ai_assert("用户已成功登录")
```

### 5. Helper Snippets（优先使用 import，无法 import 时可粘贴）
- 通用：
```python
from app.ai.script_helpers import handle_popups, wait_for_stable, list_navigation
```
- Web：
```python
{web_helpers}
```
- Android：
```python
{android_helpers}
```
- iOS：
```python
{ios_helpers}
```
- 若执行环境无法 import，可直接粘贴 COMMON_HELPERS_SNIPPET 等内联片段。

### 6. Web 平台示例（Playwright，请严格参考以下结构与风格）
```python
{web_reference_script}
```

### 7. Android 平台示例（请严格参考以下结构与风格）
```python
{android_reference_script}
```

### 8. iOS 平台示例（请严格参考以下结构与风格）
```python
{ios_reference_script}
```

### 9. iOS 专属配置文件（ios_config.py）
```python
{IOS_CONFIG_TEMPLATE}
```

### 10. requirements_ios.txt
```
{IOS_REQUIREMENTS}
```

### 11. iOS 运行说明
```bash
{IOS_RUN_INSTRUCTIONS}
```

### 12. iOS 主要特性
{IOS_FEATURE_HIGHLIGHTS}

### 13. 关键要求
- **禁止使用** `page.click()`, `page.fill()`, `page.locator()` 等 Playwright 原生 API
- **禁止使用** `driver.find_element()`, `driver.tap()` 等 Appium 原生 API
- **必须使用** `await agent.ai_action("操作描述")` 替代所有操作
- **必须使用** `await agent.ai_extract({{...}})` 进行数据提取（支持字典格式）
- **必须使用** `await agent.ai_assert("断言描述")` 进行断言验证
- **注意**：导航使用 `await page.navigate_to("URL")`（page 的方法），其他操作使用 agent 的方法

### 14. 错误处理
- 使用 try-except 捕获异常
- 失败时截图并保存到 allure 报告
- 记录详细日志

### 15. 智能等待
- Midscene 会自动处理等待，无需手动添加等待逻辑

### 16. 代码质量
- 代码结构清晰，易于维护
- 添加详细的中文注释
- 每个操作步骤使用 `with allure.step()` 包装

## 输出要求
1. **直接输出完整的 Python 代码，不要包含 markdown 代码块标记**
2. **所有平台**：必须导入 `import asyncio` 并使用 `async/await` 管理步骤；iOS 场景允许 `pytest.mark.asyncio` 与异步测试方法。
3. **Web 平台必须包含** `from midscene import Agent` 和 `from midscene.web import SeleniumWebPage`（或 `PlaywrightWebPage`）
4. **Android 平台必须包含** `from midscene.android import AndroidAgent`
5. **iOS 平台必须包含** `from midscene.ios import IOSAgent`（以及示例中的辅助导入），并显式初始化 `IOSMyPageTest` 管理对象。
6. **Web 平台（Selenium）必须使用** `with SeleniumWebPage.create(headless=False) as page:` 创建页面
7. **Web 平台（Playwright）必须使用** `async with await PlaywrightWebPage.create(headless=False) as page:` 创建页面
8. **Android 平台必须使用** `agent = await AndroidAgent.create()` 创建代理
9. **iOS 平台必须使用** 示例中的 `pytest.fixture` 生命周期（`setup`）来管理设备连接，并通过 `setup.agent` 调用 `IOSAgent`
10. **导航使用** `await page.navigate_to("URL")`（Web）/ `await agent.launch_app("包名")`（Android）/ `await setup.agent.ai_action("点击某入口")`（iOS）
11. **所有操作必须使用** `await agent.ai_action()`, `await agent.ai_extract({{...}})`, `await agent.ai_assert()`（iOS 对应 `setup.agent`）
12. **每个场景必须生成可直接执行的测试函数/方法，函数名以 `test_` 开头，且函数体内至少包含一条断言**（如 `await agent.ai_assert("...")` 或 `await setup.agent.ai_assert("...")`）；否则视为无效脚本
13. **Web/Android 平台**：每个场景一个 `async def` 测试函数，只包含与当前截图页面相关的操作，并在文件底部使用 `if __name__ == "__main__": asyncio.run(...)`；  
    **iOS 平台**：每个场景生成 `pytest` 测试类方法（参考 `TestIOSMyPage`），可结合 `pytest.mark.asyncio`，并保留 `test_run_all_ios_tests()` + `asyncio.run(main())` 总控示例。
14. **所有平台**：可使用 `print("✅ ... completed successfully!")` 输出执行状态，确保 Allure 步骤覆盖关键节点。
15. 所有平台代码都要可以在相应测试框架中直接运行，并严格依据场景/元素数据生成，不得杜撰 UI 或流程。
16. 所有平台禁止在类名、函数名或场景名中使用 `"unknown"` 或 `"场景1"` 等模糊命名：
    - 如果解析到的场景名为 `unknown` 或为空，必须根据页面标题 / OCR 文本生成有业务含义的名称，
      如 `"计划页面-今日目标"`、`"个人中心-我的计划-更改计划"` 等。
17. **必须严格按照** qwen-vl-ocr 和 qwen-vl-plus 解析并存储到 Neo4j、Redis、MySQL 的数据生成脚本，禁止自己猜想或添加不存在的元素。

请严格按照以上要求生成 midscene 格式的测试脚本："""
        
        return prompt
    
    def _clean_script(self, script: str) -> str:
        """清理脚本代码"""
        # 移除 markdown 代码块标记
        if script.startswith("```python"):
            script = script[9:]
        elif script.startswith("```"):
            script = script[3:]
        
        if script.endswith("```"):
            script = script[:-3]
        
        return script.strip()

    def _is_html_like_ocr(self, text: str) -> bool:
        """
        简单判断 OCR 文本是否主要是 HTML / 源码片段。
        
        特征：包含多个典型 HTML 标签，如 <!DOCTYPE html>、<html>、<head>、<meta>、<script> 等。
        这种情况下，说明当前截图更像是源码 / 日志，而不是常规可操作 UI。
        """
        if not text:
            return False
        lowered = text.lower()
        tokens = [
            "<!doctype html",
            "<html", "</html>",
            "<head", "</head>",
            "<body", "</body>",
            "<meta ",
            "<script ", "</script>",
            "<title>", "</title>",
            "<link ", "<style ", "</style>"
        ]
        hit_count = sum(1 for t in tokens if t in lowered)
        # 命中 2 个以上标签，认为是 HTML 风格文本
        return hit_count >= 2

    async def _enhance_script(self, script: str, platform: str) -> str:
        """
        增强脚本，添加错误处理、智能等待等功能
        
        注意：
        - 对已经是 midscene-python 风格的脚本，不再做任何结构性的改写，
          以避免破坏用户期望的脚本结构（pytest + allure + midscene）。
        """
        # 如果脚本已经显式使用了 midscene-python，则直接返回原脚本
        # 典型特征：包含 `from midscene import Agent`、`from midscene.web`、
        #           或 `from midscene.android import AndroidAgent` 等导入语句
        if "from midscene" in script:
            return script

        try:
            # 使用 SafeTestEnhancer 增强非 midscene 脚本
            enhanced = await safe_test_enhancer.enhance_test_safety(
                test_suite={'test_cases': script},
                platform=platform
            )
            script_with_safety = enhanced.get('test_cases', script)
        except Exception as e:
            logger.warning(f"Script enhancement failed: {e}, using original script")
            script_with_safety = script
        
        # 对 Web 平台注入 Midscene 集成（如果尚未包含）
        if platform == "web":
            try:
                script_with_safety = self._inject_midscene_into_web_script(script_with_safety)
            except Exception as e:
                logger.warning(f"Injecting Midscene into script failed: {e}, using safety-enhanced script")
        
        return script_with_safety

    def _inject_midscene_into_web_script(self, script: str) -> str:
        """
        在生成的 Web 脚本中注入 Midscene 集成：
        - 添加 Agent 和 PlaywrightWebPage 的导入（带 ImportError 兼容）
        - 添加 midscene_agent(page: Page) Fixture
        - 将 def test_xxx(page: Page) 的签名改为 def test_xxx(page: Page, midscene_agent)

        这样用户在前端"编辑脚本"时，就可以直接使用 midscene_agent.ai_action(...) 等能力。
        """
        # 如果脚本中已经显式使用 midscene，则不重复注入
        if "from midscene" in script or "midscene_agent(" in script:
            return script
        
        lines = script.splitlines()
        
        # 1. 找到最后一个 import 语句的位置，便于插入 Midscene 导入和 fixture
        last_import_idx = -1
        for idx, line in enumerate(lines):
            stripped = line.strip()
            if stripped.startswith("import ") or stripped.startswith("from "):
                last_import_idx = idx
        
        midscene_import_block = [
            "",
            "try:",
            "    from midscene import Agent",
            "    from midscene.web import PlaywrightWebPage",
            "except ImportError:",
            "    # Midscene Python SDK 未安装时，提供兼容占位符",
            "    Agent = None",
            "    PlaywrightWebPage = None",
            "",
        ]
        
        fixture_block = [
            "@pytest.fixture(scope=\"function\")",
            "def midscene_agent(page: Page):",
            "    \"\"\"Midscene Agent fixture.",
            "",
            "    如果 midscene-python 未安装，则返回 None；",
            "    用户可以在测试脚本中这样使用：",
            "        if midscene_agent:",
            "            await midscene_agent.ai_action(\"点击登录按钮\")",
            "            await midscene_agent.ai_extract({\"username\": \"用户名\"})",
            "            await midscene_agent.ai_assert(\"页面显示欢迎信息\")",
            "    \"\"\"",
            "    if Agent is None or PlaywrightWebPage is None:",
            "        # 不强制依赖 Midscene，方便在未安装 SDK 时仍可运行脚本",
            "        yield None",
            "        return",
            "",
            "    # 创建 PlaywrightWebPage 实例",
            "    try:",
            "        # 创建 Playwright 页面并转换为 midscene agent",
            "        async def create_midscene_agent():",
            "            async with await PlaywrightWebPage.create(headless=False) as playwright_page:",
            "                return Agent(playwright_page)",
            "        ",
            "        # 在 fixture 中创建 agent",
            "        import asyncio",
            "        loop = asyncio.get_event_loop()",
            "        agent = loop.run_until_complete(create_midscene_agent())",
            "        yield agent",
            "    except Exception as e:",
            "        import logging",
            "        logger = logging.getLogger(__name__)",
            "        logger.warning(f\"Failed to create Midscene agent: {e}\")",
            "        yield None",
            "",
        ]
        
        # 如果没发现 import，就在开头插入
        insert_idx = last_import_idx + 1 if last_import_idx >= 0 else 0
        
        new_lines = []
        for idx, line in enumerate(lines):
            new_lines.append(line)
            if idx == insert_idx - 1:
                # 在所有 import 之后插入 Midscene 导入和 fixture
                new_lines.extend(midscene_import_block)
                new_lines.extend(fixture_block)
        
        if insert_idx == 0 and last_import_idx == -1:
            # 没有任何 import，直接在最前面插入
            new_lines = midscene_import_block + fixture_block + [""] + lines
        
        # 3. 更新测试函数签名，注入 midscene_agent 参数
        adjusted_lines = []
        for line in new_lines:
            stripped = line.lstrip()
            if stripped.startswith("def test_") and "page: Page" in line and "midscene_agent" not in line:
                # 简单字符串替换，保持缩进不变
                line = line.replace("page: Page", "page: Page, midscene_agent")
            adjusted_lines.append(line)
        
        return "\n".join(adjusted_lines)
    
    async def generate_with_midscene(
        self,
        screenshot_path: str,
        action_description: str,
        platform: str
    ) -> Dict[str, Any]:
        """
        使用 Midscene 执行操作并生成对应的测试代码
        
        Args:
            screenshot_path: 截图路径
            action_description: 操作描述（如"点击登录按钮"）
            platform: 平台类型
            
        Returns:
            操作结果和生成的代码片段
        """
        try:
            # 初始化 Midscene
            if platform == "web":
                await self.midscene.initialize_web()
            elif platform == "android":
                await self.midscene.initialize_android()
            elif platform == "ios":
                await self.midscene.initialize_ios()
            
            # 使用 Qwen-VL 识别元素
            element_info = await self.qwen_vl.identify_element_with_screenshot(
                screenshot_path, action_description, platform
            )
            
            if not element_info.get('found'):
                return {
                    "success": False,
                    "error": "Element not found",
                    "code": None
                }
            
            # 生成对应的测试代码
            code_snippet = self._generate_action_code(
                action_description, element_info, platform
            )
            
            return {
                "success": True,
                "element_info": element_info,
                "code": code_snippet
            }
            
        except Exception as e:
            logger.error(f"Error generating with Midscene: {e}")
            return {
                "success": False,
                "error": str(e),
                "code": None
            }
    
    def _generate_action_code(
        self,
        action_description: str,
        element_info: Dict[str, Any],
        platform: str
    ) -> str:
        """根据操作描述和元素信息生成代码片段"""
        action_type = "click"  # 默认操作
        if "输入" in action_description or "填写" in action_description:
            action_type = "fill"
        elif "滚动" in action_description or "滑动" in action_description:
            action_type = "scroll"
        
        position = element_info.get('position', {})
        selector_suggestions = element_info.get('selector_suggestions', [])
        
        if platform == "web":
            selector = selector_suggestions[0] if selector_suggestions else "/* 需要手动指定选择器 */"
            
            if action_type == "click":
                return f"""
        with allure.step("{action_description}"):
            try:
                await page.wait_for_selector("{selector}", timeout=10000)
                await page.click("{selector}")
                logger.info("成功执行: {action_description}")
            except Exception as e:
                screenshot = await page.screenshot()
                allure.attach(screenshot, name="error_click", attachment_type=allure.attachment_type.PNG)
                logger.error(f"操作失败: {{e}}")
                raise
"""
            elif action_type == "fill":
                return f"""
        with allure.step("{action_description}"):
            try:
                await page.wait_for_selector("{selector}", timeout=10000)
                await page.fill("{selector}", "{{test_data}}")
                logger.info("成功执行: {action_description}")
            except Exception as e:
                screenshot = await page.screenshot()
                allure.attach(screenshot, name="error_fill", attachment_type=allure.attachment_type.PNG)
                logger.error(f"操作失败: {{e}}")
                raise
"""
        else:  # Android/iOS
            # 使用坐标或选择器
            if position and position.get('x') and position.get('y'):
                x, y = position['x'], position['y']
                if action_type == "click":
                    return f"""
        with allure.step("{action_description}"):
            try:
                # 使用坐标点击（视觉定位）
                driver.tap([({x}, {y})])
                logger.info("成功执行: {action_description}")
            except Exception as e:
                screenshot = driver.get_screenshot_as_png()
                allure.attach(screenshot, name="error_tap", attachment_type=allure.attachment_type.PNG)
                logger.error(f"操作失败: {{e}}")
                raise
"""
        
        return f"# {action_description} - 需要手动实现"
    
    async def generate_with_enhanced_analysis(
        self,
        screenshot_paths: List[str],
        platform: str = "web",
        vision_model: str = settings.VISION_MODEL,  # 使用 qwen-vl-plus
        use_midscene: bool = True,
        use_cache: bool = True,
        project_config: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        使用增强的分析流程生成测试脚本
        
        流程：截图 → OCR识别 → 多模态分析 → 存储到Redis/Neo4j → 生成脚本
        
        Args:
            screenshot_paths: 截图路径列表
            platform: 平台类型 (web, android, ios)
            vision_model: 视觉模型名称 (qwen-vl-plus 或 gemini-2.0-flash)
            use_midscene: 是否使用 midscene-python 生成脚本
            use_cache: 是否使用缓存的分析结果
            project_config: 项目配置
            
        Returns:
            包含脚本和分析结果的字典
        """
        logger.info(f"Generating script with enhanced analysis for {len(screenshot_paths)} screenshots")
        
        try:
            # 1. 执行增强的UI分析（OCR + 视觉分析 + 存储）
            analysis_result = await self.enhanced_analysis.analyze_screenshot_collection(
                screenshot_paths=screenshot_paths,
                platform=platform,
                vision_model=vision_model,
                use_cache=use_cache
            )
            
            if not analysis_result.get("success"):
                return {
                    "success": False,
                    "error": "Failed to analyze screenshots",
                    "script": None,
                    "analysis_result": analysis_result
                }
            
            # 2. 根据 use_midscene 选择生成方式
            if use_midscene:
                # 使用 midscene-python 生成脚本
                midscene_result = await self.midscene_generator.generate_midscene_script(
                    screenshot_paths=screenshot_paths,
                    platform=platform,
                    vision_model=vision_model,
                    use_cache=True  # 使用刚分析的结果
                )
                
                if midscene_result.get("success"):
                    script = midscene_result.get("script")
                else:
                    logger.warning("Midscene script generation failed, falling back to GPT-5-Codex")
                    script = await self._generate_with_deepseek_from_analysis(
                        analysis_result, platform, project_config
                    )
            else:
                # 直接使用 GPT-5-Codex 生成脚本
                script = await self._generate_with_deepseek_from_analysis(
                    analysis_result, platform, project_config
                )
            
            # 3. 增强脚本
            enhanced_script = await self._enhance_script(script, platform)
            
            return {
                "success": True,
                "script": enhanced_script,
                "analysis_result": analysis_result,
                "midscene_used": use_midscene
            }
            
        except Exception as e:
            logger.error(f"Error in enhanced analysis script generation: {e}")
            return {
                "success": False,
                "error": str(e),
                "script": None
            }
    
    async def _generate_with_deepseek_from_analysis(
        self,
        analysis_result: Dict[str, Any],
        platform: str,
        project_config: Optional[Dict[str, Any]],
        batch_size: int = 5
    ) -> str:
        """
        基于分析结果使用 GPT-5-Codex 生成midscene格式的脚本
        如果截图信息太多，会分批发送给GPT-5-Codex，然后合并结果
        
        Args:
            analysis_result: 分析结果
            platform: 平台类型
            project_config: 项目配置
            batch_size: 每批处理的截图数量，默认5张
        """
        try:
            results = analysis_result.get("results", [])
            ui_info_list = analysis_result.get("ui_info_list", [])
            
            # 如果提供了ui_info_list，优先使用（从Redis/Neo4j获取的数据）
            # 这是主要的数据来源，包含从qwen-vl-ocr和qwen-vl-plus解析的完整数据
            if ui_info_list:
                return await self._generate_with_batch_processing(
                    ui_info_list=ui_info_list,
                    platform=platform,
                    project_config=project_config,
                    batch_size=batch_size
                )
            
            # 否则使用原有的results逻辑，但也要转换为midscene格式
            # 构建场景数据（从分析结果中提取）
            scenarios = []
            for result in results:
                if result.get("error"):
                    continue
                
                screenshot_path = result.get("screenshot_path", "")
                ocr_result = result.get("ocr_result", {})
                vision_result = result.get("vision_result", {})
                
                # 提取组件信息（来自qwen-vl-plus）
                components = vision_result.get("components", [])
                layout = vision_result.get("layout_structure", {})
                interactions = vision_result.get("interactions", [])
                
                # 提取OCR文本（来自qwen-vl-ocr）
                ocr_text = ocr_result.get("full_text", "")[:500]

                # 如果既没有组件也没有交互，且 OCR 文本看起来是 HTML 源码，
                # 则认为该截图不包含可测试的 UI，跳过，避免生成无意义脚本。
                if not components and not interactions and self._is_html_like_ocr(ocr_text):
                    logger.warning(
                        "Skipping screenshot %s in analysis results because OCR text looks like raw HTML "
                        "and no UI components/interactions were detected.",
                        screenshot_path,
                    )
                    continue
                
                scenario = {
                    "screenshot_path": screenshot_path,
                    "page_title": layout.get("page_type", "unknown"),
                    "elements": components,  # 来自qwen-vl-plus
                    "interactions": interactions,  # 来自qwen-vl-plus
                    "ocr_text": ocr_text,  # 来自qwen-vl-ocr
                    "layout_structure": layout  # 来自qwen-vl-plus
                }
                scenarios.append(scenario)
            
            # 如果场景太多，分批处理
            if len(scenarios) > batch_size:
                return await self._generate_with_batch_processing(
                    scenarios=scenarios,
                    platform=platform,
                    project_config=project_config,
                    batch_size=batch_size
                )
            
            # 使用batch processing方法生成midscene格式的脚本
            # 跳过场景用例生成，直接生成midscene自动化测试脚本
            return await self._generate_with_batch_processing(
                scenarios=scenarios,
                platform=platform,
                project_config=project_config,
                batch_size=batch_size
            )
            
        except Exception as e:
            logger.error(f"Error generating with GPT-5-Codex from analysis: {e}")
            return f"# Error generating script: {str(e)}"
    
    async def _generate_with_batch_processing(
        self,
        platform: str,
        project_config: Optional[Dict[str, Any]],
        batch_size: int = 5,
        ui_info_list: Optional[List[Dict[str, Any]]] = None,
        scenarios: Optional[List[Dict[str, Any]]] = None
    ) -> str:
        """
        分批发送给GPT-5-Codex生成脚本，然后合并结果
        
        Args:
            platform: 平台类型
            project_config: 项目配置
            batch_size: 每批处理的截图数量
            ui_info_list: 从Redis/Neo4j获取的UI信息列表
            scenarios: 场景列表（如果未提供ui_info_list则使用）
        """
        logger.info(f"Starting batch processing with batch_size={batch_size}")
        
        # 准备数据列表
        if ui_info_list:
            data_list = ui_info_list
            use_ui_info = True
        elif scenarios:
            data_list = scenarios
            use_ui_info = False
        else:
            return "# Error: No data provided for batch processing"
        
        total_batches = (len(data_list) + batch_size - 1) // batch_size
        batch_scripts = []
        
        for batch_idx in range(total_batches):
            start_idx = batch_idx * batch_size
            end_idx = min(start_idx + batch_size, len(data_list))
            batch_data = data_list[start_idx:end_idx]
            
            logger.info(f"Processing batch {batch_idx + 1}/{total_batches} ({len(batch_data)} items)")
            
            try:
                # 将UI信息转换为场景格式，并从Redis/Neo4j获取embedding和rerank信息
                if use_ui_info:
                    batch_scenarios = []
                    graphrag_context = []  # GraphRAG上下文信息
                    
                    for ui_info in batch_data:
                        screenshot_id = ui_info.get("screenshot_id")
                        ui_data = ui_info.get("ui_info", {})
                        relationship_data = ui_info.get("relationship_info", {})
                        
                        # 从Redis获取embedding和rerank信息
                        import hashlib
                        screenshot_path = ui_data.get("screenshot_path") or ui_data.get("minio_path") or ""
                        if screenshot_path:
                            screenshot_hash = hashlib.md5(screenshot_path.encode()).hexdigest()
                            embedding_key = f"ui_embedding:{screenshot_hash}"
                            
                            # 从Redis获取embedding和rerank数据
                            embedding_data = None
                            try:
                                await self.enhanced_analysis.init_redis()
                                if self.enhanced_analysis.redis_client:
                                    cached_data = await self.enhanced_analysis._get_from_cache(embedding_key)
                                    if cached_data:
                                        embedding_data = cached_data
                            except Exception as e:
                                logger.warning(f"Failed to get embedding data from Redis: {e}")
                        
                        # 优先使用rerank后的组件和交互（如果可用）
                        components = []
                        interactions = []
                        ocr_text = ""
                        
                        # 从embedding_data或ui_data中获取OCR文本
                        if screenshot_path:
                            from app.services.enhanced_ui_analysis import enhanced_ui_analysis_service
                            try:
                                await enhanced_ui_analysis_service.init_redis()
                                if enhanced_ui_analysis_service.redis_client:
                                    # 获取完整的分析结果（包含OCR）
                                    analysis_cache_key = enhanced_ui_analysis_service._generate_cache_key(screenshot_path, "ocr")
                                    ocr_result = await enhanced_ui_analysis_service._get_from_cache(analysis_cache_key)
                                    if ocr_result and ocr_result.get("success"):
                                        ocr_text = ocr_result.get("full_text", "")[:500]
                                        logger.info(f"Retrieved OCR text ({len(ocr_text)} chars) for screenshot {screenshot_id}")
                            except Exception as e:
                                logger.warning(f"Failed to get OCR text from cache: {e}")
                        
                        # 如果还没有OCR文本，从ui_data中获取
                        if not ocr_text and ui_data:
                            ocr_text = ui_data.get("ocr_text", "")[:500]
                        
                        # 获取组件和交互
                        if embedding_data and embedding_data.get("vision_reranked"):
                            reranked = embedding_data.get("vision_reranked", {})
                            components = reranked.get("components", [])
                            interactions = reranked.get("interactions", [])
                            logger.info(f"Using reranked components ({len(components)}) and interactions ({len(interactions)}) for screenshot {screenshot_id}")
                        elif ui_data:
                            # 如果没有rerank数据，尝试从vision_result中获取
                            vision_result = ui_data.get("vision_result", {})
                            if vision_result:
                                components = vision_result.get("components", [])
                                interactions = vision_result.get("interactions", [])
                            else:
                                # 使用ui_data中的直接数据
                                components = ui_data.get("components", [])
                                interactions = ui_data.get("interactions", [])
                        
                        # 如果仍然没有组件，尝试从Redis获取完整的vision结果
                        if not components and screenshot_path:
                            try:
                                await enhanced_ui_analysis_service.init_redis()
                                if enhanced_ui_analysis_service.redis_client:
                                    vision_cache_key = enhanced_ui_analysis_service._generate_cache_key(screenshot_path, "vision_qwen-vl-plus")
                                    vision_result = await enhanced_ui_analysis_service._get_from_cache(vision_cache_key)
                                    if vision_result and vision_result.get("success"):
                                        components = vision_result.get("components", [])
                                        interactions = vision_result.get("interactions", [])
                                        logger.info(f"Retrieved vision components ({len(components)}) from cache for screenshot {screenshot_id}")
                            except Exception as e:
                                logger.warning(f"Failed to get vision result from cache: {e}")
                        
                        # 从UI信息中提取场景数据，使用截图名称而不是ID
                        screenshot_name = ui_data.get("page_title") if ui_data else None
                        if not screenshot_name and screenshot_path:
                            screenshot_name = Path(screenshot_path).stem
                        if not screenshot_name:
                            screenshot_name = f"screenshot_{screenshot_id}"

                        # 如果没有检测到任何可操作组件 / 交互，且 OCR 文本高度类似 HTML 源码，
                        # 说明当前截图更像是技术页 / 源码，不适合作为自动化测试页面，直接跳过，
                        # 避免生成一堆对 HTML 片段“点击/长按”的无效脚本。
                        if not components and not interactions and self._is_html_like_ocr(ocr_text):
                            logger.warning(
                                "Skipping screenshot %s (%s) because OCR text looks like raw HTML "
                                "and no UI components/interactions were detected.",
                                screenshot_id,
                                screenshot_name,
                            )
                            continue

                        scenario = {
                            "screenshot_id": screenshot_id,
                            "screenshot_name": screenshot_name,  # 添加截图名称
                            "page_title": screenshot_name,
                            "elements": components,  # 使用rerank后的组件或从vision_result获取的组件
                            "interactions": interactions,  # 使用rerank后的交互或从vision_result获取的交互
                            "ocr_text": ocr_text,  # 确保OCR文本被正确传递
                            "relationships": relationship_data
                        }
                        
                        # 记录数据完整性
                        logger.info(
                            "Scenario data for screenshot %s: components=%s, interactions=%s, ocr_text_length=%s",
                            screenshot_id,
                            len(components),
                            len(interactions),
                            len(ocr_text),
                        )
                        batch_scenarios.append(scenario)
                        
                        # 构建GraphRAG上下文信息，使用截图名称而不是ID
                        if embedding_data or relationship_data:
                            context_item = {
                                "screenshot_id": screenshot_id,
                                "screenshot_name": screenshot_name,  # 添加截图名称
                                "page_title": screenshot_name,
                                "has_embedding": bool(embedding_data),
                                "has_reranked": bool(embedding_data and embedding_data.get("vision_reranked")),
                                "reranked_components_count": len(components),
                                "reranked_interactions_count": len(interactions),
                                "relationships": relationship_data
                            }
                            graphrag_context.append(context_item)
                else:
                    batch_scenarios = batch_data
                    graphrag_context = []
                
                # 如果当前批次中没有任何有效场景（例如全部是 HTML 源码截图），
                # 则不再向大模型请求脚本，直接返回说明信息，避免生成无意义代码。
                if not batch_scenarios:
                    logger.warning(
                        "No valid scenarios found in batch %s (all screenshots may be HTML/log pages). "
                        "Skipping script generation for this batch.",
                        batch_idx + 1,
                    )
                    batch_script = (
                        "# Error: 当前批次的截图未检测到可操作的 UI 组件，"
                        "可能是纯 HTML 源码页面或技术日志页面，请检查上传的截图是否正确。"
                    )
                else:
                    # 构建包含GraphRAG上下文的提示词
                    enhanced_prompt = self._build_prompt_with_graphrag_context(
                        batch_scenarios=batch_scenarios,
                        graphrag_context=graphrag_context,
                        platform=platform,
                        project_config=project_config
                    )
                    
                    # 使用 GPT-5.1 生成脚本（直接使用提示词，而不是通过generate_scenario_based_script）
                    batch_script = await self.deepseek.generate(
                        prompt=enhanced_prompt,
                        max_tokens=8000,
                        temperature=0.1
                    )
                
                # 清理脚本
                batch_script = self._clean_script(batch_script)
                
                batch_scripts.append({
                    "batch_index": batch_idx + 1,
                    "script": batch_script,
                    "item_count": len(batch_data)
                })
                
                logger.info(f"Batch {batch_idx + 1}/{total_batches} completed")
                
            except Exception as e:
                logger.error(f"Error processing batch {batch_idx + 1}: {e}")
                batch_scripts.append({
                    "batch_index": batch_idx + 1,
                    "script": f"# Error in batch {batch_idx + 1}: {str(e)}",
                    "item_count": len(batch_data)
                })
        
        # 合并所有批次的脚本
        merged_script = self._merge_batch_scripts(batch_scripts, platform)
        
        logger.info(f"Batch processing completed. Merged {len(batch_scripts)} batches into final script")
        
        return merged_script
    
    def _merge_batch_scripts(
        self,
        batch_scripts: List[Dict[str, Any]],
        platform: str
    ) -> str:
        """
        合并多个批次的脚本结果
        
        Args:
            batch_scripts: 批次脚本列表
            platform: 平台类型
            
        Returns:
            合并后的完整脚本
        """
        if not batch_scripts:
            return "# Error: No batch scripts to merge"

        # 如果只有一个批次，直接返回该批次的脚本，避免不必要的合并和头部注入，
        # 这样可以完整保留模型生成的 pytest + allure + midscene 结构。
        if len(batch_scripts) == 1:
            return batch_scripts[0].get("script", "")
        
        # 提取公共部分（imports, fixtures等）
        first_script = batch_scripts[0]["script"]
        
        # 提取imports和公共配置
        imports_section = []
        config_section = []
        test_classes = []
        
        lines = first_script.split('\n')
        in_imports = True
        in_config = False
        current_class = []
        in_class = False
        
        for line in lines:
            if in_imports:
                if line.strip().startswith('import ') or line.strip().startswith('from '):
                    imports_section.append(line)
                elif line.strip() and not line.strip().startswith('#'):
                    in_imports = False
                    if 'conftest' in line.lower() or 'fixture' in line.lower() or 'pytest' in line.lower():
                        in_config = True
                        config_section.append(line)
                    elif line.strip().startswith('class ') or line.strip().startswith('def test_'):
                        in_class = True
                        current_class.append(line)
                else:
                    imports_section.append(line)
            elif in_config:
                if line.strip().startswith('class ') or line.strip().startswith('def test_'):
                    in_config = False
                    in_class = True
                    current_class.append(line)
                else:
                    config_section.append(line)
            elif in_class:
                current_class.append(line)
                if line.strip() and not line.strip().startswith(' ') and not line.strip().startswith('\t'):
                    if line.strip().startswith('class ') or line.strip().startswith('def '):
                        if current_class:
                            test_classes.append('\n'.join(current_class[:-1]))
                            current_class = [line]
        
        if current_class:
            test_classes.append('\n'.join(current_class))
        
        # 合并所有批次的测试类
        all_test_classes = []
        for batch in batch_scripts:
            script = batch["script"]
            # 提取测试类和方法
            lines = script.split('\n')
            current_class = []
            in_class = False
            
            for line in lines:
                if line.strip().startswith('class ') or line.strip().startswith('def test_'):
                    if current_class and in_class:
                        all_test_classes.append('\n'.join(current_class))
                        current_class = []
                    in_class = True
                    current_class.append(line)
                elif in_class:
                    current_class.append(line)
            
            if current_class:
                all_test_classes.append('\n'.join(current_class))
        
        # 构建合并后的脚本
        merged_lines = []
        
        # 添加imports（去重）
        seen_imports = set()
        for imp in imports_section:
            if imp.strip() and imp.strip() not in seen_imports:
                merged_lines.append(imp)
                seen_imports.add(imp.strip())
        
        merged_lines.append('')
        
        # 添加配置部分
        for config in config_section:
            if config.strip():
                merged_lines.append(config)
        
        merged_lines.append('')
        merged_lines.append('# ===== Merged Test Scripts =====')
        merged_lines.append(f'# Total batches: {len(batch_scripts)}')
        merged_lines.append('')
        
        # 添加所有测试类
        for test_class in all_test_classes:
            merged_lines.append(test_class)
            merged_lines.append('')
        
        return '\n'.join(merged_lines)
    
    async def generate_by_interface_with_midscene(
        self,
        screenshot_path: str,
        platform: str = "web",
        vision_model: str = "qwen-vl-plus"
    ) -> str:
        """
        以界面为单位生成 midscene 测试脚本
        
        Args:
            screenshot_path: 截图路径
            platform: 平台类型
            vision_model: 视觉模型名称
            
        Returns:
            生成的测试脚本
        """
        try:
            # 分析单个截图
            analysis_result = await self.enhanced_analysis.analyze_screenshot_collection(
                screenshot_paths=[screenshot_path],
                platform=platform,
                vision_model=vision_model,
                use_cache=True
            )
            
            if not analysis_result.get("success") or not analysis_result.get("results"):
                return "# Error: Failed to analyze screenshot"
            
            # 获取分析结果
            interface_analysis = analysis_result.get("results", [])[0]
            
            # 生成脚本
            script = await self.midscene_generator.generate_by_interface(
                interface_analysis=interface_analysis,
                platform=platform
            )
            
            return script
            
        except Exception as e:
            logger.error(f"Error generating interface script: {e}")
            return f"# Error generating script: {str(e)}"

    def generate_screenshot_test_class(
        self,
        analysis: ScreenshotAnalysis,
        class_name_prefix: str = "TestScreenshot"
    ) -> str:
        """
        Generate a comprehensive test class for a single screenshot

        Args:
            analysis: Screenshot analysis result
            class_name_prefix: Prefix for class name

        Returns:
            Generated test class code
        """
        logger.info(f"Generating test class for screenshot: {analysis.screenshot_id}")

        # Generate unique class name
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        class_name = f"{class_name_prefix}_{analysis.screenshot_id[:8]}_{timestamp}"

        # Group elements by type for better organization
        element_groups = self._group_elements_by_type(analysis.elements)

        if analysis.platform == PlatformType.WEB:
            return self._generate_web_test_class(class_name, analysis, element_groups)
        elif analysis.platform == PlatformType.ANDROID:
            return self._generate_android_test_class(class_name, analysis, element_groups)
        elif analysis.platform == PlatformType.IOS:
            return self._generate_ios_test_class(class_name, analysis, element_groups)
        else:
            raise ValueError(f"Unsupported platform: {analysis.platform}")

    def _group_elements_by_type(self, elements: List[ElementInfo]) -> Dict[str, List[ElementInfo]]:
        """Group elements by their type"""
        groups = {}
        for element in elements:
            element_type = element.type or 'unknown'
            if element_type not in groups:
                groups[element_type] = []
            groups[element_type].append(element)
        return groups

    def _generate_web_test_class(
        self,
        class_name: str,
        analysis: ScreenshotAnalysis,
        element_groups: Dict[str, List[ElementInfo]]
    ) -> str:
        """Generate web test class using Midscene web APIs"""

        imports = [
            "import asyncio",
            "import pytest",
            "import allure",
            "from typing import Dict, Any, Optional",
            "from midscene import Agent",
            "from midscene.web import PlaywrightWebPage",
        ]

        class_docstring = f"""Test class for screenshot {analysis.screenshot_id}

Platform: {analysis.platform.value}
Elements: {len(analysis.elements)}
Page Context: {analysis.page_context or 'Unknown'}
Business Context: {analysis.business_context or 'Unknown'}
        """

        methods = []

        # Setup method
        methods.append(self._generate_web_setup_method())

        # Test methods for each element group
        for element_type, elements in element_groups.items():
            for i, element in enumerate(elements):
                method_name = f"test_{element_type}_{i:02d}"
                methods.append(self._generate_web_element_test_method(method_name, element, i))

        # Comprehensive test method covering all elements
        methods.append(self._generate_web_comprehensive_test(analysis.elements))

        # Business flow test
        if analysis.business_context:
            methods.append(self._generate_web_business_flow_test(analysis))

        class_code = f"""{'\\n'.join(imports)}

class {class_name}:
    \"\"\"{class_docstring}\"\"\"

    async def setup_class(self):
        \"\"\"Setup test class\"\"\"
        self.page = await PlaywrightWebPage.create(headless=False)
        self.agent = Agent(self.page)
        self.screenshot_id = "{analysis.screenshot_id}"

    async def teardown_class(self):
        \"\"\"Cleanup after tests\"\"\"
        if self.page:
            await self.page.close()

{'\\n\\n'.join(methods)}

if __name__ == "__main__":
    async def main():
        test_instance = {class_name}()
        await test_instance.setup_class()

        # Run all test methods
        test_methods = [method for method in dir(test_instance) if method.startswith('test_')]
        for method_name in test_methods:
            try:
                method = getattr(test_instance, method_name)
                await method()
                print(f"✅ {method_name} completed successfully!")
            except Exception as e:
                print(f"❌ {method_name} failed: {e}")

        await test_instance.teardown_class()

    asyncio.run(main())
"""
        return class_code

    def _generate_android_test_class(
        self,
        class_name: str,
        analysis: ScreenshotAnalysis,
        element_groups: Dict[str, List[ElementInfo]]
    ) -> str:
        """Generate Android test class using Midscene Android APIs"""

        imports = [
            "import asyncio",
            "import pytest",
            "import allure",
            "from typing import Dict, Any, Optional",
            "from midscene.android import AndroidAgent",
        ]

        class_docstring = f"""Test class for screenshot {analysis.screenshot_id}

Platform: {analysis.platform.value}
Elements: {len(analysis.elements)}
Business Context: {analysis.business_context or 'Unknown'}
        """

        methods = []

        # Setup method
        methods.append(self._generate_android_setup_method())

        # Test methods for each element group
        for element_type, elements in element_groups.items():
            for i, element in enumerate(elements):
                method_name = f"test_{element_type}_{i:02d}"
                methods.append(self._generate_android_element_test_method(method_name, element, i))

        # Comprehensive test method
        methods.append(self._generate_android_comprehensive_test(analysis.elements))

        class_code = f"""{'\\n'.join(imports)}

class {class_name}:
    \"\"\"{class_docstring}\"\"\"

    async def setup_class(self):
        \"\"\"Setup test class\"\"\"
        self.agent = await AndroidAgent.create()
        self.screenshot_id = "{analysis.screenshot_id}"

{'\\n\\n'.join(methods)}

if __name__ == "__main__":
    async def main():
        test_instance = {class_name}()
        await test_instance.setup_class()

        # Run all test methods
        test_methods = [method for method in dir(test_instance) if method.startswith('test_')]
        for method_name in test_methods:
            try:
                method = getattr(test_instance, method_name)
                await method()
                print(f"✅ {method_name} completed successfully!")
            except Exception as e:
                print(f"❌ {method_name} failed: {e}")

    asyncio.run(main())
"""
        return class_code

    def _generate_ios_test_class(
        self,
        class_name: str,
        analysis: ScreenshotAnalysis,
        element_groups: Dict[str, List[ElementInfo]]
    ) -> str:
        """Generate iOS test class using midscene-python-ios APIs"""

        imports = [
            "import asyncio",
            "import pytest",
            "import allure",
            "from typing import Dict, Any, Optional",
            "from midscene_ios.agent import IOSAgent",
            "from midscene_ios.device import IOSDevice",
        ]

        class_docstring = f"""Test class for screenshot {analysis.screenshot_id}

Platform: {analysis.platform.value}
Elements: {len(analysis.elements)}
Business Context: {analysis.business_context or 'Unknown'}
        """

        methods = []

        # Setup method
        methods.append(self._generate_ios_setup_method())

        # Test methods for each element group
        for element_type, elements in element_groups.items():
            for i, element in enumerate(elements):
                method_name = f"test_{element_type}_{i:02d}"
                methods.append(self._generate_ios_element_test_method(method_name, element, i))

        # Comprehensive test method
        methods.append(self._generate_ios_comprehensive_test(analysis.elements))

        class_code = f"""{'\\n'.join(imports)}

class {class_name}:
    \"\"\"{class_docstring}\"\"\"

    async def setup_class(self):
        \"\"\"Setup test class\"\"\"
        self.device = await IOSDevice.create()
        # You'll need to implement LLMClient for your specific provider
        # self.agent = IOSAgent(self.device, your_llm_client)
        self.screenshot_id = "{analysis.screenshot_id}"

{'\\n\\n'.join(methods)}

if __name__ == "__main__":
    async def main():
        test_instance = {class_name}()
        await test_instance.setup_class()

        # Run all test methods
        test_methods = [method for method in dir(test_instance) if method.startswith('test_')]
        for method_name in test_methods:
            try:
                method = getattr(test_instance, method_name)
                await method()
                print(f"✅ {method_name} completed successfully!")
            except Exception as e:
                print(f"❌ {method_name} failed: {e}")

    asyncio.run(main())
"""
        return class_code

    def _generate_web_setup_method(self) -> str:
        """Generate web setup method"""
        return """    async def setup_method(self):
        \"\"\"Setup before each test method\"\"\"
        # Navigate to the target URL if needed
        # await self.page.navigate_to("https://example.com")
        await self.page.wait_for_load_state('networkidle')"""

    def _generate_android_setup_method(self) -> str:
        """Generate Android setup method"""
        return """    async def setup_method(self):
        \"\"\"Setup before each test method\"\"\"
        # Launch app if needed
        # await self.agent.launch_app("com.example.app")
        pass"""

    def _generate_ios_setup_method(self) -> str:
        """Generate iOS setup method"""
        return """    async def setup_method(self):
        \"\"\"Setup before each test method\"\"\"
        # Launch app if needed
        # await self.device.launch_app("com.example.app")
        pass"""

    def _generate_web_element_test_method(self, method_name: str, element: ElementInfo, index: int) -> str:
        """Generate web test method for a specific element"""
        element_desc = element.text or element.description or f"Element {index}"
        safe_desc = re.sub(r'[^a-zA-Z0-9_]', '_', element_desc)

        actions = []

        # Generate actions based on element type and possible actions
        if element.possible_actions:
            for action in element.possible_actions[:3]:  # Limit to 3 actions per element
                if action == 'click' or action == 'tap':
                    actions.append(f'        await self.agent.ai_action("点击{element_desc}")')
                elif action == 'type_text' or action == 'fill':
                    actions.append(f'        await self.agent.ai_action("在{element_desc}输入测试数据")')
                elif action == 'verify_visible':
                    actions.append(f'        await self.agent.ai_assert("{element_desc}是可见的")')
                elif action == 'verify_enabled':
                    actions.append(f'        await self.agent.ai_assert("{element_desc}是可用的")')
        else:
            # Default action based on element type
            if element.type in ['button', 'link']:
                actions.append(f'        await self.agent.ai_action("点击{element_desc}")')
            elif element.type in ['input', 'text_field']:
                actions.append(f'        await self.agent.ai_action("在{element_desc}输入测试数据")')
            else:
                actions.append(f'        await self.agent.ai_assert("{element_desc}是可见的")')

        # Add element information extraction
        actions.append(f'        element_info = await self.agent.ai_extract({{"{safe_desc}_info": "{element_desc}的详细信息"}})')
        actions.append(f'        assert element_info is not None')

        return f"""    async def {method_name}(self):
        \"\"\"Test element: {element_desc}\"\"\"
        element_id = "{element.element_id}"
        element_type = "{element.type}"

{'\\n'.join(actions)}"""

    def _generate_android_element_test_method(self, method_name: str, element: ElementInfo, index: int) -> str:
        """Generate Android test method for a specific element"""
        element_desc = element.text or element.description or f"Element {index}"

        actions = []

        if element.possible_actions:
            for action in element.possible_actions[:3]:
                if action in ['click', 'tap']:
                    actions.append(f'        await self.agent.ai_action("点击{element_desc}")')
                elif action in ['type_text', 'fill']:
                    actions.append(f'        await self.agent.ai_action("在{element_desc}输入测试数据")')
                elif action == 'verify_visible':
                    actions.append(f'        await self.agent.ai_assert("{element_desc}是可见的")')
        else:
            # Default Android actions
            if element.type in ['button', 'checkbox']:
                actions.append(f'        await self.agent.ai_action("点击{element_desc}")')
            elif element.type in ['input', 'text_field']:
                actions.append(f'        await self.agent.ai_action("在{element_desc}输入测试数据")')

        return f"""    async def {method_name}(self):
        \"\"\"Test Android element: {element_desc}\"\"\"
        element_id = "{element.element_id}"

{'\\n'.join(actions)}"""

    def _generate_ios_element_test_method(self, method_name: str, element: ElementInfo, index: int) -> str:
        """Generate iOS test method for a specific element"""
        element_desc = element.text or element.description or f"Element {index}"

        actions = []

        if element.possible_actions:
            for action in element.possible_actions[:3]:
                if action == 'click' or action == 'tap':
                    actions.append(f'        self.agent.ai_tap("点击{element_desc}")')
                elif action == 'type_text' or action == 'fill':
                    actions.append(f'        self.agent.ai_input("{element_desc}", "测试数据")')
                elif action == 'verify_visible':
                    result = f'        result = self.agent.ai_query("{element_desc}是否可见？")'
                    actions.append(result)
                    actions.append('        assert "是" in result or "visible" in result.lower()')
        else:
            # Default iOS actions
            if element.type in ['button', 'link']:
                actions.append(f'        self.agent.ai_tap("点击{element_desc}")')
            elif element.type in ['input', 'text_field']:
                actions.append(f'        self.agent.ai_input("{element_desc}", "测试数据")')

        return f"""    async def {method_name}(self):
        \"\"\"Test iOS element: {element_desc}\"\"\"
        element_id = "{element.element_id}"

{'\\n'.join(actions)}"""

    def _generate_web_comprehensive_test(self, elements: List[ElementInfo]) -> str:
        """Generate comprehensive web test covering all elements"""
        element_count = len(elements)

        return f"""    async def test_comprehensive_element_coverage(self):
        \"\"\"Comprehensive test covering all {element_count} elements\"\"\"
        # Test overall page state
        await self.agent.ai_assert("页面加载完成")

        # Extract all visible elements information
        all_elements_info = await self.agent.ai_extract({{
            "page_summary": "页面摘要信息",
            "interactive_elements": ["可交互元素列表"],
            "text_content": "主要文本内容"
        }})

        assert all_elements_info is not None
        assert "page_summary" in all_elements_info

        # Verify key elements are present
        key_elements = [e for e in elements if e.type in ['button', 'input', 'link']]
        for element in key_elements[:5]:  # Test first 5 key elements
            element_desc = element.text or element.description or f"Element {element.element_id}"
            await self.agent.ai_assert(f"{element_desc}存在且可见")"""

    def _generate_android_comprehensive_test(self, elements: List[ElementInfo]) -> str:
        """Generate comprehensive Android test covering all elements"""
        element_count = len(elements)

        return f"""    async def test_comprehensive_element_coverage(self):
        \"\"\"Comprehensive test covering all {element_count} elements\"\"\"
        # Extract current screen information
        screen_info = await self.agent.ai_extract({{
            "screen_summary": "屏幕摘要",
            "visible_elements": ["可见元素列表"],
            "navigation_options": "导航选项"
        }})

        assert screen_info is not None

        # Test key interactive elements
        interactive_elements = [e for e in elements if e.type in ['button', 'input', 'checkbox']]
        for element in interactive_elements[:3]:
            element_desc = element.text or element.description or f"Element {element.element_id}"
            await self.agent.ai_assert(f"{element_desc}是可见的")"""

    def _generate_ios_comprehensive_test(self, elements: List[ElementInfo]) -> str:
        """Generate comprehensive iOS test covering all elements"""
        element_count = len(elements)

        return f"""    async def test_comprehensive_element_coverage(self):
        \"\"\"Comprehensive test covering all {element_count} elements\"\"\"
        # Query screen information
        screen_info = self.agent.ai_query("屏幕上显示哪些主要元素和控件？")

        assert screen_info is not None
        assert len(screen_info) > 0

        # Test key elements
        key_elements = [e for e in elements if e.type in ['button', 'input', 'link']]
        for element in key_elements[:3]:
            element_desc = element.text or element.description or f"Element {element.element_id}"
            result = self.agent.ai_query(f"{element_desc}是否可见？")
            assert result is not None"""

    def _generate_web_business_flow_test(self, analysis: ScreenshotAnalysis) -> str:
        """Generate web business flow test"""
        business_context = analysis.business_context or "通用业务流程"

        return f"""    async def test_business_flow(self):
        \"\"\"Test business flow: {business_context}\"\"\"
        # Extract business context information
        business_info = await self.agent.ai_extract({{
            "business_context": "{business_context}",
            "user_actions": ["用户可执行的操作"],
            "expected_outcomes": ["预期结果"]
        }})

        # Perform business flow actions
        if "login" in "{business_context}".lower():
            await self.agent.ai_action("执行登录流程")
        elif "search" in "{business_context}".lower():
            await self.agent.ai_action("执行搜索操作")
        elif "form" in "{business_context}".lower():
            await self.agent.ai_action("填写表单")

        # Verify business outcome
        await self.agent.ai_assert("业务流程执行成功")"""

    def calculate_screenshot_md5(self, screenshot_data: bytes) -> str:
        """Calculate MD5 hash for screenshot data"""
        return hashlib.md5(screenshot_data).hexdigest()

    def generate_test_suite_code(
        self,
        analyses: List[ScreenshotAnalysis],
        suite_name: str = "GeneratedTestSuite"
    ) -> str:
        """Generate a complete test suite with multiple test classes"""

        test_classes = []
        for analysis in analyses:
            test_class = self.generate_screenshot_test_class(analysis)
            test_classes.append(test_class)

        header = f"""\"\"\"
Auto-generated test suite: {suite_name}
Generated at: {datetime.now().isoformat()}
Total screenshots: {len(analyses)}
\"\"\"

"""

        footer = f"""

if __name__ == "__main__":
    import asyncio
    import pytest

    # Run tests with pytest
    pytest.main(["-v", __file__])
"""

        return header + "\n\n".join(test_classes) + footer


# 创建全局实例
enhanced_script_generator = EnhancedScriptGenerator()
