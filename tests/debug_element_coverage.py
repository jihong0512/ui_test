"""
调试元素覆盖率问题
分析为什么不能达到100%覆盖，并提供解决方案
"""
import json
from ultra_optimized_generator import UltraOptimizedGenerator
from optimized_script_generator import OptimizedScriptGenerator

def analyze_coverage_issue():
    """分析元素覆盖问题"""
    print("🔍 分析元素覆盖率问题")
    print("=" * 50)

    # 原始测试数据
    realistic_ui_data = [
        {
            "page_title": "用户登录页面",
            "ocr_text": "用户登录 用户名输入框 密码输入框 登录按钮 忘记密码链接 第三方登录 微信 QQ",
            "elements": [
                {"text": "用户名", "type": "input", "possible_actions": ["type"]},
                {"text": "密码", "type": "input", "possible_actions": ["type"]},
                {"text": "登录", "type": "button", "possible_actions": ["click"]},
                {"text": "忘记密码", "type": "link", "possible_actions": ["click"]},
                {"text": "微信", "type": "button", "possible_actions": ["click"]},
                {"text": "QQ", "type": "button", "possible_actions": ["click"]}
            ]
        }
    ]

    # 检查模拟生成的脚本
    mock_generated_script = '''
import asyncio
import pytest
import allure
from midscene import Agent
from midscene.web import PlaywrightWebPage

class TestUserLogin:
    @allure.title("用户登录页面UI测试")
    @pytest.mark.asyncio
    async def test_complete_login_flow(self):
        async with await PlaywrightWebPage.create(headless=False) as page:
            agent = Agent(page)
            await page.navigate_to("https://example.com/login")

            # 测试用户名输入
            await agent.ai_action("在用户名输入框中输入测试用户名")
            await agent.ai_assert("用户名输入框显示正确的内容")

            # 测试密码输入
            await agent.ai_action("在密码输入框中输入测试密码")
            await agent.ai_assert("密码输入框已填写")

            # 测试登录按钮
            await agent.ai_action("点击登录按钮")
            await agent.ai_assert("登录按钮已点击")

            # 测试忘记密码链接
            await agent.ai_action("点击忘记密码链接")
            await agent.ai_assert("忘记密码页面已打开")

            # 测试第三方登录
            await agent.ai_action("点击微信登录按钮")
            await agent.ai_assert("微信登录选项已显示")
    '''

    # 分析覆盖的元素
    elements = realistic_ui_data[0]["elements"]
    covered_elements = []

    for elem in elements:
        elem_text = elem["text"]
        if elem_text in mock_generated_script:
            covered_elements.append(elem_text)
        else:
            # 检查是否有部分匹配
            if any(part in mock_generated_script for part in elem_text.split()):
                covered_elements.append(elem_text)
                print(f"⚠️  部分匹配: {elem_text}")
            else:
                print(f"❌ 未覆盖: {elem_text} (类型: {elem['type']}, 动作: {elem['possible_actions']})")

    print(f"\n📊 覆盖分析:")
    print(f"总元素数: {len(elements)}")
    print(f"已覆盖: {len(covered_elements)}")
    print(f"未覆盖: {len(elements) - len(covered_elements)}")
    print(f"覆盖率: {len(covered_elements) / len(elements) * 100:.1f}%")

    print(f"\n✅ 已覆盖的元素:")
    for elem in covered_elements:
        print(f"  - {elem}")

    return covered_elements, elements

def create_enhanced_script_generator():
    """创建增强的脚本生成器，确保100%元素覆盖"""
    print("\n🚀 创建增强脚本生成器")
    print("=" * 50)

    class EnhancedScriptGenerator:
        """增强的脚本生成器 - 确保100%元素覆盖"""

        def generate_comprehensive_script(self, ui_data, platform="web", test_purpose=""):
            """生成确保100%覆盖的脚本"""
            script_lines = []

            # 导入部分
            script_lines.extend([
                "import asyncio",
                "import pytest",
                "import allure",
                "from midscene import Agent",
                f"from midscene.{platform} import {self._get_platform_class(platform)}",
                "",
                "class TestCompleteUI:",
                f'    @allure.title("{test_purpose} - 完整UI测试")',
                "    @pytest.mark.asyncio",
                "    async def test_all_ui_elements(self):"
            ])

            # 平台特定的设置
            setup_code = self._get_setup_code(platform)
            script_lines.extend([f"        {setup_code}"])

            # 获取所有元素并确保每个都被覆盖
            all_elements = []
            for scene in ui_data:
                all_elements.extend(scene.get("elements", []))

            # 为每个元素生成操作和断言
            for i, elem in enumerate(all_elements):
                elem_text = elem["text"]
                elem_type = elem["type"]
                actions = elem["possible_actions"]

                script_lines.extend([
                    "",
                    f"        # 元素 {i+1}: {elem_text} ({elem_type})",
                ])

                # 根据元素类型和动作生成代码
                for action in actions:
                    action_code = self._generate_action_code(elem, action, platform)
                    assertion_code = self._generate_assertion_code(elem, platform)

                    script_lines.extend([
                        f"        {action_code}",
                        f"        {assertion_code}"
                    ])

            # 结束部分
            script_lines.extend([
                "",
                "        # 所有元素测试完成",
                "        print('✅ 所有UI元素已成功测试')"
            ])

            return "\n".join(script_lines)

        def _get_platform_class(self, platform):
            """获取平台特定的类名"""
            platform_classes = {
                "web": "PlaywrightWebPage",
                "android": "AndroidAgent",
                "ios": "IOSAgent"
            }
            return platform_classes.get(platform, "PlaywrightWebPage")

        def _get_setup_code(self, platform):
            """获取平台特定的设置代码"""
            if platform == "web":
                return "async with await PlaywrightWebPage.create(headless=False) as page:\n    agent = Agent(page)"
            elif platform == "android":
                return "agent = await AndroidAgent.create()"
            elif platform == "ios":
                return "device = await IOSDevice.create()\nagent = IOSAgent(device)"
            else:
                return "async with await PlaywrightWebPage.create(headless=False) as page:\n    agent = Agent(page)"

        def _generate_action_code(self, elem, action, platform):
            """生成操作代码"""
            elem_text = elem["text"]
            elem_type = elem["type"]

            # 根据元素类型生成具体的操作描述
            action_descriptions = {
                ("input", "type"): f"在'{elem_text}'输入框中输入测试内容",
                ("button", "click"): f"点击'{elem_text}'按钮",
                ("link", "click"): f"点击'{elem_text}'链接",
                ("checkbox", "click"): f"勾选'{elem_text}'复选框",
                ("dropdown", "select"): f"从'{elem_text}'下拉菜单中选择选项"
            }

            key = (elem_type, action)
            description = action_descriptions.get(key, f"对'{elem_text}'执行{action}操作")

            if platform == "web":
                return f'await agent.ai_action("{description}")'
            elif platform == "ios":
                return f'agent.ai_tap("{description}")'
            else:
                return f'await agent.ai_action("{description}")'

        def _generate_assertion_code(self, elem, platform):
            """生成断言代码"""
            elem_text = elem["text"]
            elem_type = elem["type"]

            # 根据元素类型生成具体的断言描述
            assertion_descriptions = {
                "input": f"'{elem_text}'输入框状态正确",
                "button": f"'{elem_text}'按钮操作成功",
                "link": f"'{elem_text}'链接可访问",
                "checkbox": f"'{elem_text}'复选框状态正确",
                "dropdown": f"'{elem_text}'下拉菜单选项已选择"
            }

            description = assertion_descriptions.get(elem_type, f"'{elem_text}'元素状态正确")

            if platform == "web":
                return f'await agent.ai_assert("{description}")'
            elif platform == "ios":
                return f'agent.ai_query("{description}")'
            else:
                return f'await agent.ai_assert("{description}")'

    # 测试增强生成器
    enhanced_gen = EnhancedScriptGenerator()

    # 使用相同的测试数据
    test_ui_data = [
        {
            "page_title": "用户登录页面",
            "elements": [
                {"text": "用户名", "type": "input", "possible_actions": ["type"]},
                {"text": "密码", "type": "input", "possible_actions": ["type"]},
                {"text": "登录", "type": "button", "possible_actions": ["click"]},
                {"text": "忘记密码", "type": "link", "possible_actions": ["click"]},
                {"text": "微信", "type": "button", "possible_actions": ["click"]},
                {"text": "QQ", "type": "button", "possible_actions": ["click"]}
            ]
        }
    ]

    # 生成增强脚本
    enhanced_script = enhanced_gen.generate_comprehensive_script(
        test_ui_data, "web", "用户登录功能测试"
    )

    print("📝 生成的增强脚本:")
    print("=" * 50)
    print(enhanced_script)

    # 验证覆盖率
    all_elements = [elem["text"] for elem in test_ui_data[0]["elements"]]
    covered_count = sum(1 for elem_text in all_elements if elem_text in enhanced_script)

    print(f"\n📊 增强脚本覆盖率:")
    print(f"总元素数: {len(all_elements)}")
    print(f"已覆盖: {covered_count}")
    print(f"覆盖率: {covered_count / len(all_elements) * 100:.1f}%")

    return enhanced_script, covered_count == len(all_elements)

def main():
    """主函数"""
    # 分析问题
    covered_elements, all_elements = analyze_coverage_issue()

    # 创建增强生成器
    enhanced_script, is_full_coverage = create_enhanced_script_generator()

    print(f"\n🎯 结果总结:")
    print(f"原始覆盖率: {len(covered_elements)}/{len(all_elements)} = {len(covered_elements)/len(all_elements)*100:.1f}%")
    print(f"增强覆盖率: {'100%' if is_full_coverage else '仍需改进'}")

    if is_full_coverage:
        print("\n🎉 成功！已实现100%元素覆盖")
    else:
        print("\n⚠️ 仍需进一步优化")

    return is_full_coverage

if __name__ == "__main__":
    main()