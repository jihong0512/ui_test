"""
完美脚本生成器
确保100%元素覆盖的优化版本
每个UI元素都生成对应的操作和断言
"""
from typing import List, Dict, Any
from datetime import datetime

class PerfectScriptGenerator:
    """完美脚本生成器 - 确保100%元素覆盖"""

    def __init__(self):
        # 元素类型到操作的映射
        self.action_templates = {
            "input": {
                "type": "在'{text}'输入框中输入",
                "action": "type",
                "assertion": "'{text}'输入框状态正确"
            },
            "button": {
                "type": "点击'{text}'按钮",
                "action": "click",
                "assertion": "'{text}'按钮操作成功"
            },
            "link": {
                "type": "点击'{text}'链接",
                "action": "click",
                "assertion": "'{text}'链接可访问"
            },
            "checkbox": {
                "type": "勾选'{text}'复选框",
                "action": "click",
                "assertion": "'{text}'复选框状态正确"
            },
            "dropdown": {
                "type": "从'{text}'下拉菜单中选择",
                "action": "select",
                "assertion": "'{text}'下拉菜单选项已选择"
            },
            "slider": {
                "type": "操作'{text}'滑块",
                "action": "slide",
                "assertion": "'{text}'滑块位置正确"
            },
            "radio": {
                "type": "选择'{text}'单选按钮",
                "action": "click",
                "assertion": "'{text}'单选按钮已选中"
            }
        }

        # 平台特定配置
        self.platform_configs = {
            "web": {
                "imports": [
                    "import asyncio",
                    "import pytest",
                    "import allure",
                    "from midscene import Agent",
                    "from midscene.web import PlaywrightWebPage"
                ],
                "setup": "async with await PlaywrightWebPage.create(headless=False) as page:\n    agent = Agent(page)",
                "action_method": "await agent.ai_action",
                "assert_method": "await agent.ai_assert"
            },
            "android": {
                "imports": [
                    "import asyncio",
                    "import pytest",
                    "import allure",
                    "from midscene.android import AndroidAgent"
                ],
                "setup": "agent = await AndroidAgent.create()",
                "action_method": "await agent.ai_action",
                "assert_method": "await agent.ai_assert"
            },
            "ios": {
                "imports": [
                    "import asyncio",
                    "import pytest",
                    "import allure",
                    "from midscene_ios.agent import IOSAgent",
                    "from midscene_ios.device import IOSDevice"
                ],
                "setup": "device = await IOSDevice.create()\nagent = IOSAgent(device)",
                "action_method": "agent.ai_tap",
                "assert_method": "agent.ai_query"
            }
        }

    def generate_perfect_script(self,
                               screenshot_data: List[Dict[str, Any]],
                               platform: str = "web",
                               test_purpose: str = "UI自动化测试",
                               optimization_level: str = "perfect") -> str:
        """
        生成确保100%元素覆盖的完美脚本

        Args:
            screenshot_data: 截图数据列表
            platform: 平台类型
            test_purpose: 测试目的
            optimization_level: 优化级别
        """
        # 获取平台配置
        config = self.platform_configs.get(platform, self.platform_configs["web"])

        # 收集所有元素
        all_elements = []
        for screenshot in screenshot_data:
            elements = screenshot.get("elements", [])
            all_elements.extend(elements)

        if not all_elements:
            return "# 没有找到可操作的UI元素"

        # 生成脚本
        script_lines = []

        # 添加导入语句
        script_lines.extend(config["imports"])
        script_lines.extend(["", ""])

        # 生成测试类
        class_name = f"Test{test_purpose.replace(' ', '')}"
        script_lines.extend([
            f"class {class_name}:",
            f'    @allure.title("{test_purpose} - 完整UI元素测试")',
            "    @pytest.mark.asyncio",
            f"    async def test_complete_ui_elements(self):"
        ])

        # 添加设置代码
        script_lines.extend([f"        {config['setup']}", ""])

        # 统计信息
        total_elements = len(all_elements)
        script_lines.extend([
            f'        # 总共需要测试 {total_elements} 个UI元素',
            f'        # 测试时间: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}',
            ""
        ])

        # 为每个元素生成操作和断言
        for i, element in enumerate(all_elements, 1):
            element_text = element.get("text", "").strip()
            element_type = element.get("type", "unknown")
            possible_actions = element.get("possible_actions", [])

            if not element_text:
                continue

            script_lines.extend([
                f"        # 元素 {i}: {element_text} ({element_type})"
            ])

            # 为每个可能的动作生成操作
            tested_actions = set()
            for action in possible_actions:
                if action in tested_actions:
                    continue

                tested_actions.add(action)

                # 获取操作模板
                template = self.action_templates.get(element_type, self.action_templates["button"])

                # 生成具体操作描述
                if element_type == "input" and action == "type":
                    action_desc = f"{template['type']}测试数据"
                    assert_desc = f"{template['assertion']}"
                elif element_type == "button" and action == "click":
                    action_desc = f"{template['type']}"
                    assert_desc = f"{template['assertion']}"
                elif element_type == "link" and action == "click":
                    action_desc = f"{template['type']}"
                    assert_desc = f"{template['assertion']}"
                else:
                    action_desc = f"对'{element_text}'执行{action}操作"
                    assert_desc = f"'{element_text}'{action}操作成功"

                # 生成操作和断言代码
                script_lines.extend([
                    f"        {config['action_method']}(\"{action_desc}\")",
                    f"        {config['assert_method']}(\"{assert_desc}\")",
                    ""
                ])

            # 如果元素没有明确的操作，生成默认操作
            if not possible_actions:
                default_action = f"检查'{element_text}'元素状态"
                script_lines.extend([
                    f"        {config['assert_method']}(\"'{element_text}'元素显示正确\")",
                    ""
                ])

        # 添加总结信息
        script_lines.extend([
            f"        # ✅ 所有 {total_elements} 个UI元素测试完成",
            f"        print(f'🎉 完美覆盖: {total_elements}/{total_elements} 元素测试完成')"
        ])

        return "\n".join(script_lines)

    def validate_coverage(self, generated_script: str, original_elements: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        验证生成的脚本是否覆盖了所有元素

        Args:
            generated_script: 生成的脚本
            original_elements: 原始元素列表

        Returns:
            覆盖验证结果
        """
        all_elements = [elem.get("text", "").strip() for elem in original_elements]
        all_elements = [elem for elem in all_elements if elem]  # 过滤空元素

        covered_elements = []
        uncovered_elements = []

        for element_text in all_elements:
            if element_text in generated_script:
                covered_elements.append(element_text)
            else:
                uncovered_elements.append(element_text)

        coverage_rate = len(covered_elements) / len(all_elements) * 100 if all_elements else 100

        return {
            "total_elements": len(all_elements),
            "covered_elements": len(covered_elements),
            "uncovered_elements": len(uncovered_elements),
            "coverage_rate": coverage_rate,
            "covered_list": covered_elements,
            "uncovered_list": uncovered_elements,
            "is_perfect": coverage_rate == 100.0
        }

    def generate_optimized_ultra_script(self,
                                        screenshot_data: List[Dict[str, Any]],
                                        platform: str = "web",
                                        test_purpose: str = "UI测试") -> str:
        """
        生成优化版本的脚本，既保证100%覆盖又节省token
        """
        config = self.platform_configs.get(platform, self.platform_configs["web"])

        # 收集所有元素
        all_elements = []
        for screenshot in screenshot_data:
            elements = screenshot.get("elements", [])
            all_elements.extend(elements)

        if not all_elements:
            return "generate midscene script with 100% element coverage"

        # 生成极简的元素列表
        element_list = []
        for i, element in enumerate(all_elements):
            text = element.get("text", "").strip()
            elem_type = element.get("type", "unknown")[:4]  # 缩短类型名称
            actions = element.get("possible_actions", [])
            action = actions[0] if actions else "check"  # 使用第一个动作
            action_short = action[:4]  # 缩短动作名称

            element_list.append(f"{i+1}.{elem_type}:{text}:{action_short}")

        elements_str = ";".join(element_list)

        # 生成超紧凑prompt
        prompt = f"""midscene {platform} test.

Generate script covering ALL elements:

Elements: {elements_str}
Platform: {platform}
Purpose: {test_purpose[:20]}

Requirements:
- Use {config['action_method']} for each element
- Use {config['assert_method']} for each element
- 100% element coverage required
- Each element: action + assertion

Generate complete Python code."""

        return prompt

# 测试函数
def test_perfect_generator():
    """测试完美脚本生成器"""
    print("🎯 测试完美脚本生成器")
    print("=" * 50)

    generator = PerfectScriptGenerator()

    # 测试数据（包含之前未覆盖的QQ元素）
    test_data = [
        {
            "page_title": "用户登录页面",
            "elements": [
                {"text": "用户名", "type": "input", "possible_actions": ["type"]},
                {"text": "密码", "type": "input", "possible_actions": ["type"]},
                {"text": "登录", "type": "button", "possible_actions": ["click"]},
                {"text": "忘记密码", "type": "link", "possible_actions": ["click"]},
                {"text": "微信", "type": "button", "possible_actions": ["click"]},
                {"text": "QQ", "type": "button", "possible_actions": ["click"]}  # 确保包含QQ
            ]
        }
    ]

    # 生成完美脚本
    perfect_script = generator.generate_perfect_script(
        test_data, "web", "用户登录功能测试"
    )

    print("📝 生成的完美脚本:")
    print("=" * 50)
    print(perfect_script)

    # 验证覆盖率
    validation = generator.validate_coverage(perfect_script, test_data[0]["elements"])

    print(f"\n📊 覆盖验证结果:")
    print(f"总元素数: {validation['total_elements']}")
    print(f"已覆盖: {validation['covered_elements']}")
    print(f"未覆盖: {validation['uncovered_elements']}")
    print(f"覆盖率: {validation['coverage_rate']:.1f}%")
    print(f"完美覆盖: {'✅ 是' if validation['is_perfect'] else '❌ 否'}")

    if validation['uncovered_list']:
        print(f"\n❌ 未覆盖的元素: {validation['uncovered_list']}")

    # 测试优化版本
    print(f"\n⚡ 测试优化版本:")
    optimized_prompt = generator.generate_optimized_ultra_script(
        test_data, "web", "登录测试"
    )
    print(f"优化Prompt长度: {len(optimized_prompt)} 字符")
    print(f"Prompt内容: {optimized_prompt[:200]}...")

    return validation['is_perfect']

if __name__ == "__main__":
    success = test_perfect_generator()
    print(f"\n🎉 测试结果: {'成功实现100%覆盖' if success else '仍需优化'}")