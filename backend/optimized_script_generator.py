"""
优化的脚本生成器
目标：减少70%的DeepSeek token消耗，同时保证脚本质量
- 每个截图一个类
- 覆盖所有可操作UI元素
- 自动生成智能断言
"""
import json
from typing import List, Dict, Any
from datetime import datetime

class OptimizedScriptGenerator:
    """优化的脚本生成器"""

    def __init__(self):
        # 预定义的模板，减少重复内容
        self.templates = {
            "web": {
                "imports": """import asyncio
import pytest
import allure
from midscene import Agent
from midscene.web import PlaywrightWebPage""",
                "setup": """async with await PlaywrightWebPage.create(headless=False) as page:
    agent = Agent(page)
    await page.navigate_to("https://example.com")""",
                "action": "await agent.ai_action",
                "assert": "await agent.ai_assert"
            },
            "android": {
                "imports": """import asyncio
import pytest
import allure
from midscene.android import AndroidAgent""",
                "setup": """agent = await AndroidAgent.create()""",
                "action": "await agent.ai_action",
                "assert": "await agent.ai_assert"
            },
            "ios": {
                "imports": """import asyncio
import pytest
import allure
from midscene_ios.agent import IOSAgent
from midscene_ios.device import IOSDevice""",
                "setup": """device = await IOSDevice.create()
agent = IOSAgent(device, your_llm_client)""",
                "action": "agent.ai_tap",
                "input": "agent.ai_input",
                "assert": "agent.ai_query"
            }
        }

    def compress_ui_data(self, screenshot_data: List[Dict]) -> Dict[str, Any]:
        """压缩UI数据，只保留关键信息"""
        compressed = {
            "scenes": [],
            "total_elements": 0,
            "total_interactions": 0
        }

        for i, screenshot in enumerate(screenshot_data):
            # 提取关键信息
            ocr_text = screenshot.get("ocr_text", "")
            elements = screenshot.get("elements", [])
            interactions = screenshot.get("interactions", [])

            # 压缩元素信息 - 只保留可操作的元素
            actionable_elements = []
            for elem in elements:
                text = elem.get("text", "").strip()
                actions = elem.get("possible_actions", [])
                elem_type = elem.get("type", "")

                if text and actions and elem_type in ["button", "input", "link", "checkbox", "dropdown"]:
                    actionable_elements.append({
                        "t": text[:20],  # 限制文本长度
                        "a": actions[:2],  # 限制操作数量
                        "type": elem_type[:5]  # 缩短类型名称
                    })

            # 压缩交互信息
            compressed_interactions = []
            for inter in interactions[:5]:  # 限制交互数量
                target = inter.get("target", "").strip()[:30]
                action_type = inter.get("type", "")[:10]
                if target and action_type:
                    compressed_interactions.append({
                        "target": target,
                        "action": action_type
                    })

            # 提取OCR关键信息（前100字符）
            key_ocr = ocr_text[:100].replace('\n', ' ').strip()

            compressed["scenes"].append({
                "id": i + 1,
                "title": screenshot.get("page_title", f"Scene_{i+1}")[:20],
                "ocr": key_ocr,
                "elements": actionable_elements,
                "interactions": compressed_interactions
            })

            compressed["total_elements"] += len(actionable_elements)
            compressed["total_interactions"] += len(compressed_interactions)

        return compressed

    def build_ultra_compact_prompt(self, compressed_data: Dict, platform: str, test_purpose: str = "") -> str:
        """构建超紧凑的prompt，目标减少70%token"""

        # 获取平台模板
        template = self.templates.get(platform, self.templates["web"])

        # 构建核心prompt
        prompt = f"""Generate midscene {platform} test. Each scene=class, all actionable elements covered, smart assertions.

## Data
Scenes: {len(compressed_data['scenes'])}
Elements: {compressed_data['total_elements']}
Purpose: {test_purpose[:50] if test_purpose else 'UI automation test'}

## Scenes
"""

        # 紧凑的场景描述
        for scene in compressed_data["scenes"]:
            prompt += f"""
S{scene['id']}: {scene['title']}
OCR: {scene['ocr']}
Elements: {len(scene['elements'])}
"""
            # 只列出关键元素
            for elem in scene['elements'][:8]:  # 限制每个场景最多8个元素
                prompt += f"- {elem['type']}:{elem['t']} ({elem['a'][0] if elem['a'] else 'click'})\n"

        # 紧凑的代码要求
        prompt += f"""

## Code Requirements
- Use {template['imports']}
- Each scene = separate class with test methods
- Cover ALL actionable elements
- Auto-generate smart assertions
- Use: {template['action']}("action description")
- Use: {template['assert']}("assertion description")

## Output Format
```python
# {template['imports']}

class TestScene{compressed_data['scenes'][0]['id'] if compressed_data['scenes'] else 1}:
    @allure.title("Scene {compressed_data['scenes'][0]['id'] if compressed_data['scenes'] else 1} - UI Test")
    @pytest.mark.asyncio
    async def test_ui_operations(self):
        \"\"\"Test all UI elements in scene {compressed_data['scenes'][0]['id'] if compressed_data['scenes'] else 1}\"\"\"
        {template['setup']}

        # Test all elements with smart assertions
        ...
```

Generate complete Python code for all scenes."""

        return prompt

    def build_structured_prompt(self, compressed_data: Dict, platform: str, test_purpose: str = "") -> str:
        """构建结构化的prompt，平衡token消耗和质量"""

        template = self.templates.get(platform, self.templates["web"])

        prompt = f"""As an expert QA engineer, generate comprehensive midscene {platform} automation tests.

## Requirements
- Each screenshot = separate test class
- Cover ALL actionable UI elements (buttons, inputs, links, etc.)
- Auto-generate smart assertions for validation
- Use proper midscene API methods

## Test Context
Platform: {platform}
Purpose: {test_purpose or 'UI functionality test'}
Scenes: {len(compressed_data['scenes'])}
Total Elements: {compressed_data['total_elements']}

## Scene Details
"""

        # 详细的场景信息
        for scene in compressed_data["scenes"]:
            prompt += f"""
### Scene {scene['id']}: {scene['title']}
**OCR Text:** {scene['ocr']}
**Actionable Elements ({len(scene['elements'])}):**
"""
            for elem in scene['elements']:
                actions_str = ', '.join(elem['a'])
                prompt += f"- {elem['type']} '{elem['t']}' (Actions: {actions_str})\n"

            if scene['interactions']:
                prompt += f"**Interactions:**\n"
                for inter in scene['interactions']:
                    prompt += f"- {inter['action']}: {inter['target']}\n"

        # 代码模板
        prompt += f"""

## Code Template
```python
{template['imports']}

class TestScene1:
    \"\"\"Test class for Scene 1\"\"\"

    @allure.title("Scene 1 - Complete UI Test")
    @pytest.mark.asyncio
    async def test_complete_ui_flow(self):
        \"\"\"Test all UI elements with smart assertions\"\"\"
        {template['setup']}

        # Example: Test button click
        {template['action']}("click on 'Login' button")
        {template['assert']}("'Login' button is clickable")

        # Example: Test input field
        {template['action']}("type 'test@example.com' in email input")
        {template['assert']}("email input contains 'test@example.com'")
```

## Instructions
1. Create separate class for each scene
2. Include ALL actionable elements in test methods
3. Generate smart assertions for each action
4. Use descriptive action and assertion text
5. Follow midscene best practices

Generate complete test code for all {len(compressed_data['scenes'])} scenes."""

        return prompt

    def generate_optimized_script(self, screenshot_data: List[Dict], platform: str,
                                test_purpose: str = "", compression_level: str = "compact") -> str:
        """生成优化的脚本

        Args:
            screenshot_data: 截图数据
            platform: 平台类型 (web/android/ios)
            test_purpose: 测试目的
            compression_level: 压缩级别 (compact/structured/ultra)
        """

        # 压缩UI数据
        compressed_data = self.compress_ui_data(screenshot_data)

        if not compressed_data['scenes']:
            return "# No UI elements found for test generation"

        # 根据压缩级别选择prompt
        if compression_level == "ultra":
            prompt = self.build_ultra_compact_prompt(compressed_data, platform, test_purpose)
        elif compression_level == "compact":
            prompt = self.build_structured_prompt(compressed_data, platform, test_purpose)
        else:
            # 使用原有的详细prompt作为fallback
            return self._build_detailed_prompt(screenshot_data, platform, test_purpose)

        return prompt

    def _build_detailed_prompt(self, screenshot_data: List[Dict], platform: str, test_purpose: str) -> str:
        """构建详细的prompt（原有方式）"""
        # 这里保留原有的详细prompt构建逻辑作为fallback
        return "Detailed prompt generation not implemented in optimized version"

# 使用示例和测试
def test_optimization():
    """测试优化效果"""
    generator = OptimizedScriptGenerator()

    # 模拟截图数据
    test_data = [
        {
            "page_title": "登录页面",
            "ocr_text": "用户名 密码 登录 忘记密码？ 注册新账户",
            "elements": [
                {"text": "用户名", "type": "input", "possible_actions": ["type"]},
                {"text": "密码", "type": "input", "possible_actions": ["type"]},
                {"text": "登录", "type": "button", "possible_actions": ["click"]},
                {"text": "忘记密码？", "type": "link", "possible_actions": ["click"]},
                {"text": "注册新账户", "type": "button", "possible_actions": ["click"]}
            ],
            "interactions": [
                {"target": "登录按钮", "type": "click"}
            ]
        }
    ]

    # 测试不同压缩级别
    for level in ["ultra", "compact"]:
        print(f"\n=== {level.upper()} COMPRESSION ===")
        prompt = generator.generate_optimized_script(test_data, "web", "用户登录测试", level)
        print(f"Prompt length: {len(prompt)} characters")
        print("Prompt preview:")
        print(prompt[:500] + "..." if len(prompt) > 500 else prompt)
        print("-" * 60)

    # 计算压缩率
    ultra_prompt = generator.generate_optimized_script(test_data, "web", "用户登录测试", "ultra")
    compact_prompt = generator.generate_optimized_script(test_data, "web", "用户登录测试", "compact")

    print(f"\n=== COMPRESSION ANALYSIS ===")
    print(f"Ultra compact: {len(ultra_prompt)} chars")
    print(f"Structured: {len(compact_prompt)} chars")
    if len(compact_prompt) > 0:
        reduction = (1 - len(ultra_prompt) / len(compact_prompt)) * 100
        print(f"Reduction: {reduction:.1f}%")

if __name__ == "__main__":
    test_optimization()