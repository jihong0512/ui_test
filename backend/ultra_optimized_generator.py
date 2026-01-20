"""
超级优化的脚本生成器
目标：减少70%+的DeepSeek token消耗
策略：
1. 极简数据表示
2. 代码模板复用
3. 智能断言自动化
4. 结构化输出格式
"""
import json
from typing import List, Dict, Any

class UltraOptimizedGenerator:
    """超级优化的脚本生成器"""

    def __init__(self):
        # 预定义极简模板
        self.code_templates = {
            "web": {
                "imports": "import asyncio, pytest, allure\nfrom midscene import Agent\nfrom midscene.web import PlaywrightWebPage",
                "class": "class TestScene{scene_id}:",
                "method": "async def test_ui(self):",
                "setup": "async with await PlaywrightWebPage.create() as page:\n    agent = Agent(page)",
                "action": "await agent.ai_action",
                "assert": "await agent.ai_assert"
            },
            "android": {
                "imports": "import asyncio, pytest, allure\nfrom midscene.android import AndroidAgent",
                "class": "class TestScene{scene_id}:",
                "method": "async def test_ui(self):",
                "setup": "agent = await AndroidAgent.create()",
                "action": "await agent.ai_action",
                "assert": "await agent.ai_assert"
            },
            "ios": {
                "imports": "import asyncio, pytest, allure\nfrom midscene_ios.agent import IOSAgent",
                "class": "class TestScene{scene_id}:",
                "method": "async def test_ui(self):",
                "setup": "device = await IOSDevice.create()\nagent = IOSAgent(device)",
                "action": "agent.ai_tap",
                "assert": "agent.ai_query"
            }
        }

    def extract_minimal_data(self, screenshot_data: List[Dict]) -> List[Dict]:
        """提取最小必要数据"""
        minimal_scenes = []

        for i, screenshot in enumerate(screenshot_data):
            # 提取关键信息
            ocr_words = screenshot.get("ocr_text", "").split()[:10]  # 只取前10个词
            elements = screenshot.get("elements", [])

            # 只保留可操作元素，极度简化
            actionable = []
            for elem in elements:
                text = elem.get("text", "").strip()[:15]  # 限制15字符
                actions = elem.get("possible_actions", [])
                elem_type = elem.get("type", "")[:5]  # 限制5字符

                if text and actions and elem_type:
                    # 取第一个动作，简化
                    action = "click" if "click" in actions else actions[0][:5]
                    actionable.append(f"{elem_type}:{text}:{action}")

            minimal_scenes.append({
                "id": i + 1,
                "title": (screenshot.get("page_title", f"S{i+1}"))[:10],
                "ocr": " ".join(ocr_words),
                "elements": actionable[:6]  # 每个场景最多6个元素
            })

        return minimal_scenes

    def build_micro_prompt(self, minimal_data: List[Dict], platform: str, purpose: str = "") -> str:
        """构建微型prompt"""

        template = self.code_templates[platform]

        # 极简数据表示
        scenes_json = json.dumps(minimal_data, ensure_ascii=False, separators=(',', ':'))

        prompt = f"""Generate midscene {platform} tests. Format:

```python
{template['imports']}

# Scene 1
{template['class'].format(scene_id=1)}
    @allure.title("UI Test")
    @pytest.mark.asyncio
    {template['method']}
        {template['setup']}
        # Test elements
        {template['action']}("action description")
        {template['assert']}("assertion description")

# Scene 2
{template['class'].format(scene_id=2)}
    # ... similar structure
```

Requirements:
- Each scene = separate class
- Test ALL elements with actions+assertions
- Use element text in action/assert descriptions

Data: {scenes_json}
Purpose: {purpose[:20]}

Generate complete Python code."""

        return prompt

    def build_token_optimized_prompt(self, minimal_data: List[Dict], platform: str, purpose: str = "") -> str:
        """构建token优化的prompt - 进一步压缩"""

        template = self.code_templates[platform]

        # 更紧凑的数据格式
        scene_str = "|".join([
            f"S{s['id']}:{s['title']}:{';'.join(s['elements'][:4])}"
            for s in minimal_data
        ])

        prompt = f"""midscene {platform} test.

Template:
```python
{template['imports']}

{template['class'].format(scene_id='N')}
    @pytest.mark.asyncio
    {template['method']}
        {template['setup']}
        # Test: element_text
        {template['action']}("element action")
        {template['assert']}("element state")
```

Scenes: {scene_str}
Goal: {purpose[:15]}

Generate code for all scenes. Each element needs action+assert."""

        return prompt

    def generate_ultra_compact_script(self, screenshot_data: List[Dict], platform: str,
                                   test_purpose: str = "", level: str = "micro") -> str:
        """生成超级压缩的脚本"""

        # 提取最小数据
        minimal_data = self.extract_minimal_data(screenshot_data)

        if not minimal_data:
            return "# No testable elements found"

        # 根据级别选择prompt
        if level == "ultra":
            return self.build_token_optimized_prompt(minimal_data, platform, test_purpose)
        else:
            return self.build_micro_prompt(minimal_data, platform, test_purpose)

    def estimate_token_savings(self, original_prompt: str, optimized_prompt: str) -> Dict[str, float]:
        """估算token节省情况"""
        # 粗略估算：1个中文字符≈2个token，1个英文单词≈1个token
        chinese_chars = len([c for c in original_prompt if '\u4e00' <= c <= '\u9fff'])
        english_words = len(original_prompt.replace('\n', ' ').split())

        original_tokens = chinese_chars * 2 + english_words

        chinese_chars_opt = len([c for c in optimized_prompt if '\u4e00' <= c <= '\u9fff'])
        english_words_opt = len(optimized_prompt.replace('\n', ' ').split())

        optimized_tokens = chinese_chars_opt * 2 + english_words_opt

        savings = {
            "original_tokens": original_tokens,
            "optimized_tokens": optimized_tokens,
            "savings_tokens": original_tokens - optimized_tokens,
            "savings_percent": ((original_tokens - optimized_tokens) / original_tokens * 100) if original_tokens > 0 else 0,
            "compression_ratio": optimized_tokens / original_tokens if original_tokens > 0 else 1
        }

        return savings

# 测试函数
def test_ultra_optimization():
    """测试超级优化效果"""
    generator = UltraOptimizedGenerator()

    # 复杂测试数据
    complex_data = [
        {
            "page_title": "电商购物页面",
            "ocr_text": "搜索框 商品分类 热门推荐 购物车 个人中心 登录 注册 商品价格￥99.9 立即购买 加入购物车 商品评价 4.8分 库存充足",
            "elements": [
                {"text": "搜索框", "type": "input", "possible_actions": ["type", "click"]},
                {"text": "商品分类", "type": "dropdown", "possible_actions": ["select", "click"]},
                {"text": "热门推荐", "type": "button", "possible_actions": ["click"]},
                {"text": "购物车", "type": "button", "possible_actions": ["click"]},
                {"text": "个人中心", "type": "button", "possible_actions": ["click"]},
                {"text": "登录", "type": "button", "possible_actions": ["click"]},
                {"text": "注册", "type": "button", "possible_actions": ["click"]},
                {"text": "立即购买", "type": "button", "possible_actions": ["click"]},
                {"text": "加入购物车", "type": "button", "possible_actions": ["click"]},
                {"text": "商品评价", "type": "link", "possible_actions": ["click"]}
            ],
            "interactions": [
                {"target": "搜索框", "type": "input"},
                {"target": "商品分类", "type": "select"}
            ]
        },
        {
            "page_title": "用户登录页面",
            "ocr_text": "用户名密码登录忘记密码第三方登录微信支付宝手机验证码登录",
            "elements": [
                {"text": "用户名", "type": "input", "possible_actions": ["type"]},
                {"text": "密码", "type": "input", "possible_actions": ["type"]},
                {"text": "登录", "type": "button", "possible_actions": ["click"]},
                {"text": "忘记密码", "type": "link", "possible_actions": ["click"]},
                {"text": "微信登录", "type": "button", "possible_actions": ["click"]},
                {"text": "支付宝登录", "type": "button", "possible_actions": ["click"]},
                {"text": "手机验证码登录", "type": "button", "possible_actions": ["click"]}
            ],
            "interactions": []
        }
    ]

    # 模拟原始详细prompt（估算）
    original_prompt = """
    作为专业的自动化测试工程师，请根据以下UI元素信息生成基于 midscene-python 的自动化测试脚本。

    ## 项目配置
    - 平台: web
    - 使用框架: midscene-python with PlaywrightWebPage
    - 导入示例: from midscene import Agent
    from midscene.web import PlaywrightWebPage

    ## 测试场景（按页面标题组织）

    场景 1: 电商购物页面
    - 页面标题: 电商购物页面
    - OCR识别文本: 搜索框 商品分类 热门推荐 购物车 个人中心 登录 注册 商品价格￥99.9 立即购买 加入购物车 商品评价 4.8分 库存充足
    - UI元素数量: 10
    - OCR文本摘要: 搜索框 商品分类 热门推荐 购物车 个人中心 登录 注册 商品价格￥99.9 立即购买 加入购物车 商品评价 4.8分 库存充足
    - 关键元素（包含唯一标识和可操作类型）:
    - input: 文本="搜索框" [selector:] (可操作: type, click)
    - dropdown: 文本="商品分类" [selector:] (可操作: select, click)
    - button: 文本="热门推荐" [selector:] (可操作: click)
    - button: 文本="购物车" [selector:] (可操作: click)
    - button: 文本="个人中心" [selector:] (可操作: click)
    - button: 文本="登录" [selector:] (可操作: click)
    - button: 文本="注册" [selector:] (可操作: click)
    - button: 文本="立即购买" [selector:] (可操作: click)
    - button: 文本="加入购物车" [selector:] (可操作: click)
    - link: 文本="商品评价" [selector:] (可操作: click)

    [继续更多详细要求...]
    """

    print("=" * 60)
    print("超级优化测试")
    print("=" * 60)

    # 测试不同优化级别
    for level in ["micro", "ultra"]:
        print(f"\n--- {level.upper()} 优化 ---")
        optimized_prompt = generator.generate_ultra_compact_script(
            complex_data, "web", "电商功能测试", level
        )

        print(f"Prompt长度: {len(optimized_prompt)} 字符")
        print("Prompt内容:")
        print(optimized_prompt)
        print("-" * 40)

    # 计算节省情况
    micro_prompt = generator.generate_ultra_compact_script(complex_data, "web", "电商功能测试", "micro")
    ultra_prompt = generator.generate_ultra_compact_script(complex_data, "web", "电商功能测试", "ultra")

    print("\n" + "=" * 40)
    print("优化效果分析")
    print("=" * 40)

    # 相对于原始prompt的节省
    micro_savings = generator.estimate_token_savings(original_prompt, micro_prompt)
    ultra_savings = generator.estimate_token_savings(original_prompt, ultra_prompt)

    print(f"原始prompt估算tokens: {micro_savings['original_tokens']}")
    print(f"Micro优化tokens: {micro_savings['optimized_tokens']}")
    print(f"Ultra优化tokens: {ultra_savings['optimized_tokens']}")
    print(f"Micro节省: {micro_savings['savings_percent']:.1f}%")
    print(f"Ultra节省: {ultra_savings['savings_percent']:.1f}%")

    # 相对节省
    micro_vs_ultra = generator.estimate_token_savings(micro_prompt, ultra_prompt)
    print(f"Ultra相对Micro再节省: {micro_vs_ultra['savings_percent']:.1f}%")

if __name__ == "__main__":
    test_ultra_optimization()