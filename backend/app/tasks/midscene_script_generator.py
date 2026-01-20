"""
Midscene脚本生成器
支持iOS、Web、Android三个平台
使用正确的Midscene API生成pytest+allure测试脚本
确保100%元素覆盖和智能断言
"""
from typing import List, Dict, Any
from datetime import datetime


class MidsceneScriptGenerator:
    """Midscene脚本生成器 - 三个平台统一接口"""

    # 平台特定配置
    PLATFORM_CONFIGS = {
        "ios": {
            "imports": """import asyncio
import pytest
import allure
from midscene_ios.agent import IOSAgent
from midscene_ios.device import IOSDevice
from typing import Optional""",
            "setup_code": """async def setup_ios_agent(self):
    '''Setup iOS agent with device'''
    device = IOSDevice()
    device.connect()
    return IOSAgent(device)  # 需要提供LLM客户端""",
            "test_setup": """        # 初始化iOS设备和代理
        self.agent = await setup_ios_agent(self)
        # 将agent赋值给类实例，测试方法中可以直接使用self.agent""",
            "teardown": """        # 清理资源
        if hasattr(self, 'agent'):
            self.agent.device.destroy()""",
            "action_template": "await agent.ai_tap(\"{action}\")",  # 使用agent而不是self.agent
            "input_template": """        # 输入文本到字段
        await agent.ai_input(\"{field}\", \"{text}\")""",
            "assert_template": "result = await agent.ai_query(\"{assertion}\")\n        assert result, \"{assertion}\"",
            "scroll_template": "agent.device.scroll(\"{direction}\")",
            "back_template": "agent.device.back()",
        },
        "web": {
            "imports": """import asyncio
import pytest
import allure
from midscene import Agent
from midscene.web import PlaywrightWebPage""",
            "setup_code": "",
            "test_setup": """        # 初始化Playwright浏览器和代理
        self.page = await PlaywrightWebPage.create()
        self.agent = Agent(self.page)
        # 将agent赋值给类实例，测试方法中可以直接使用self.agent""",
            "teardown": """        # 清理浏览器
        await self.page.close()""",
            "action_template": "await agent.ai_action(\"{action}\")",  # 使用agent
            "input_template": """        # 输入文本
        await agent.ai_action(\"在{field}中输入'{text}'\")""",
            "assert_template": "await agent.ai_assert(\"{assertion}\")",
            "scroll_template": "await self.page.scroll(\"{direction}\")",
            "back_template": "await self.page.evaluate(\"window.history.back()\")",
        },
        "android": {
            "imports": """import asyncio
import pytest
import allure
from midscene import Agent
from midscene.android import AndroidAgent""",
            "setup_code": "",
            "test_setup": """        # 初始化Android设备和代理
        self.agent = await AndroidAgent.create()
        # 将agent赋值给类实例，测试方法中可以直接使用self.agent""",
            "teardown": """        # 清理Android agent
        if hasattr(self, 'agent'):
            await self.agent.close()""",
            "action_template": "await agent.ai_action(\"{action}\")",  # 使用agent
            "input_template": """        # 输入文本
        await agent.ai_action(\"在{field}中输入'{text}'\")""",
            "assert_template": "await agent.ai_assert(\"{assertion}\")",
            "scroll_template": "await agent.ai_action(\"向{direction}滑动\")",
            "back_template": "await agent.back()",
        }
    }

    # 元素类型到操作模板的映射
    ELEMENT_ACTION_TEMPLATES = {
        "input": {
            "action": "在'{element_text}'输入框中输入测试数据",
            "assertion": "'{element_text}'输入框显示正确",
            "needs_input": True
        },
        "button": {
            "action": "点击'{element_text}'按钮",
            "assertion": "'{element_text}'按钮操作成功",
            "needs_input": False
        },
        "link": {
            "action": "点击'{element_text}'链接",
            "assertion": "'{element_text}'链接可访问",
            "needs_input": False
        },
        "checkbox": {
            "action": "勾选'{element_text}'复选框",
            "assertion": "'{element_text}'复选框已选中",
            "needs_input": False
        },
        "radio": {
            "action": "选择'{element_text}'单选按钮",
            "assertion": "'{element_text}'单选按钮已选中",
            "needs_input": False
        },
        "dropdown": {
            "action": "从'{element_text}'下拉菜单选择选项",
            "assertion": "'{element_text}'下拉菜单选项已选择",
            "needs_input": False
        },
        "image": {
            "action": "检查'{element_text}'图片",
            "assertion": "'{element_text}'图片显示正确",
            "needs_input": False
        },
        "text": {
            "action": "检查'{element_text}'文本内容",
            "assertion": "'{element_text}'文本显示正确",
            "needs_input": False
        },
        "container": {
            "action": "检查'{element_text}'容器区域",
            "assertion": "'{element_text}'容器显示正确",
            "needs_input": False
        },
        "list": {
            "action": "检查'{element_text}'列表",
            "assertion": "'{element_text}'列表显示正确",
            "needs_input": False
        },
        "switch": {
            "action": "切换'{element_text}'开关",
            "assertion": "'{element_text}'开关状态正确",
            "needs_input": False
        },
        "slider": {
            "action": "操作'{element_text}'滑块",
            "assertion": "'{element_text}'滑块位置正确",
            "needs_input": False
        },
        "default": {
            "action": "操作'{element_text}'元素",
            "assertion": "'{element_text}'元素显示正确",
            "needs_input": False
        }
    }

    def __init__(self):
        """初始化脚本生成器"""
        pass

    def generate_script(
        self,
        screenshot_data: List[Dict[str, Any]],
        platform: str = "web",
        test_purpose: str = "UI自动化测试",
        project_name: str = "TestProject"
    ) -> str:
        """
        生成Midscene测试脚本

        Args:
            screenshot_data: 截图数据列表，包含elements数组
            platform: 平台类型 (ios/web/android)
            test_purpose: 测试目的描述
            project_name: 项目名称

        Returns:
            完整的pytest测试脚本代码
        """
        # 验证平台
        if platform not in self.PLATFORM_CONFIGS:
            raise ValueError(f"不支持的平台: {platform}，支持的平台: {list(self.PLATFORM_CONFIGS.keys())}")

        config = self.PLATFORM_CONFIGS[platform]

        # 收集所有元素
        all_elements = []
        page_titles = []
        for screenshot in screenshot_data:
            elements = screenshot.get("elements", [])
            all_elements.extend(elements)
            page_title = screenshot.get("page_title", "")
            if page_title:
                page_titles.append(page_title)

        if not all_elements:
            return self._generate_no_elements_script(platform, test_purpose)

        # 生成脚本
        script_lines = []
        script_lines.extend([
            '"""',
            f'{test_purpose}',
            '',
            f'平台: {platform.upper()}',
            f'生成时间: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}',
            f'元素数量: {len(all_elements)}',
            '"""',
            '',
            config["imports"],
            '',
            '',
        ])

        # 添加setup函数（如果需要）
        if config.get("setup_code"):
            script_lines.extend([
                config["setup_code"],
                '',
                '',
            ])

        # 生成测试类
        class_name = self._sanitize_class_name(f"Test{project_name}_{platform}")
        script_lines.extend([
            f'@allure.feature("{platform.upper()}自动化测试")',
            f'class {class_name}:',
            ''
        ])

        # 生成setup方法
        script_lines.extend([
            '    @pytest.fixture(autouse=True)',
            '    async def setup(self):',
            '        """测试前置条件"""',
            config["test_setup"],
            '        yield self.agent  # 将agent返回给测试方法使用',
            config["teardown"],
            '',
            '',
        ])

        # 生成测试方法
        method_name = self._sanitize_method_name(f"test_{test_purpose}")
        # 使用agent作为参数名而不是setup，更清晰
        script_lines.extend([
            f'    @allure.title("{test_purpose}")',
            f'    @allure.description("测试覆盖{len(all_elements)}个UI元素")',
            '    @pytest.mark.asyncio',
            f'    async def {method_name}(self, agent):',  # 接收agent参数
            ''
        ])

        # 添加测试说明
        script_lines.extend([
            '        """',
            f'        {test_purpose}',
            '',
            f'        测试元素: {len(all_elements)}个',
            '        """',
            ''
        ])

        # 添加步骤注释
        script_lines.extend([
            f'        # ============ 测试开始 ============',
            f'        # 目标: 确保100%元素覆盖',
            f'        # 元素总数: {len(all_elements)}',
            ''
        ])

        # 为每个元素生成测试步骤
        covered_count = 0
        for i, element in enumerate(all_elements, 1):
            element_text = element.get("text", "").strip()
            element_type = element.get("type", "unknown").lower()
            element_id = element.get("id", "")

            # 跳过没有文本的元素
            if not element_text:
                continue

            covered_count += 1

            # 获取操作模板
            template = self.ELEMENT_ACTION_TEMPLATES.get(
                element_type,
                self.ELEMENT_ACTION_TEMPLATES["default"]
            )

            # 生成allure步骤
            script_lines.extend([
                f'        # ============ 元素 {i}/{len(all_elements)}: {element_text} ============',
                f'        with allure.step(f"测试元素: {element_text}"):',
            ])

            # 生成操作
            action_desc = template["action"].format(element_text=element_text)
            if template["needs_input"] and platform == "ios":
                # iOS使用ai_input
                script_lines.append(
                    f'            await self.agent.ai_input("{element_text}", "test_data")'
                )
            else:
                # 其他平台使用ai_action
                script_lines.append(
                    f'            {config["action_template"].format(action=action_desc)}'
                )

            # 生成断言
            assert_desc = template["assertion"].format(element_text=element_text)
            if platform == "ios":
                # iOS使用ai_query进行断言
                script_lines.extend([
                    f'            result = await self.agent.ai_query("{assert_desc}")',
                    f'            assert result, "{assert_desc}"',
                    ''
                ])
            else:
                # 其他平台使用ai_assert
                script_lines.append(
                    f'            {config["assert_template"].format(assertion=assert_desc)}'
                )
                script_lines.append('')

        # 添加测试总结
        script_lines.extend([
            f'        # ============ 测试完成 ============',
            f'        # ✅ 完成覆盖: {covered_count}/{len(all_elements)} 个元素',
            f'        print(f"🎉 测试完成: {covered_count}/{len(all_elements)} 元素已测试")',
            ''
        ])

        # 添加主函数入口
        script_lines.extend([
            '',
            '',
            'if __name__ == "__main__":',
            f'    pytest.main([__file__, "-v", "--alluredir=./allure-results"])',
        ])

        return "\n".join(script_lines)

    def generate_multi_screenshot_script(
        self,
        screenshots: List[Dict[str, Any]],
        platform: str = "web",
        test_purpose: str = "UI自动化测试",
        project_name: str = "TestProject"
    ) -> str:
        """
        生成多截图测试脚本，每个截图一个测试方法

        Args:
            screenshots: 截图数据列表
            platform: 平台类型
            test_purpose: 测试目的
            project_name: 项目名称

        Returns:
            完整的pytest测试脚本代码
        """
        config = self.PLATFORM_CONFIGS[platform]

        script_lines = []
        script_lines.extend([
            '"""',
            f'{test_purpose} - 多截图版本',
            f'平台: {platform.upper()}',
            f'截图数量: {len(screenshots)}',
            f'生成时间: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}',
            '"""',
            '',
            config["imports"],
            '',
            '',
        ])

        # 添加setup函数
        if config.get("setup_code"):
            script_lines.extend([
                config["setup_code"],
                '',
                '',
            ])

        # 生成测试类
        class_name = self._sanitize_class_name(f"Test{project_name}_{platform}_Multi")
        script_lines.extend([
            f'@allure.feature("{platform.upper()}自动化测试")',
            f'class {class_name}:',
            ''
        ])

        # 生成setup方法
        script_lines.extend([
            '    @pytest.fixture(autouse=True)',
            '    async def setup(self):',
            '        """测试前置条件"""',
            config["test_setup"],
            '        yield',
            config["teardown"],
            '',
            '',
        ])

        # 为每个截图生成一个测试方法
        for idx, screenshot in enumerate(screenshots, 1):
            page_title = screenshot.get("page_title", f"页面{idx}")
            elements = screenshot.get("elements", [])

            method_name = self._sanitize_method_name(f"test_page_{idx}_{page_title}")
            script_lines.extend([
                f'    @allure.title("{page_title}")',
                f'    @allure.story("页面{idx}")',
                '    @pytest.mark.asyncio',
                f'    async def {method_name}(self, setup):',
                f'        """测试{page_title}"""',
                ''
            ])

            if elements:
                script_lines.extend([
                    f'        # 测试{len(elements)}个元素',
                    ''
                ])

                # 为每个元素生成测试
                for elem_idx, element in enumerate(elements, 1):
                    element_text = element.get("text", "").strip()
                    if not element_text:
                        continue

                    element_type = element.get("type", "unknown").lower()
                    template = self.ELEMENT_ACTION_TEMPLATES.get(
                        element_type,
                        self.ELEMENT_ACTION_TEMPLATES["default"]
                    )

                    action_desc = template["action"].format(element_text=element_text)
                    assert_desc = template["assertion"].format(element_text=element_text)

                    if platform == "ios":
                        script_lines.extend([
                            f'        # 元素{elem_idx}: {element_text}',
                            f'        with allure.step("测试{element_text}"):',
                        ])
                        if template["needs_input"]:
                            script_lines.append(
                                f'            await self.agent.ai_input("{element_text}", "test_data")'
                            )
                        else:
                            script_lines.append(
                                f'            await self.agent.ai_tap("{action_desc}")'
                            )
                        script_lines.extend([
                            f'            result = await self.agent.ai_query("{assert_desc}")',
                            f'            assert result, "{assert_desc}"',
                            ''
                        ])
                    else:
                        script_lines.extend([
                            f'        with allure.step("测试{element_text}"):',
                            f'            await self.agent.ai_action("{action_desc}")',
                            f'            await self.agent.ai_assert("{assert_desc}")',
                            ''
                        ])
            else:
                script_lines.append('        # 该页面没有检测到可操作元素')

            script_lines.append('')

        # 添加主函数
        script_lines.extend([
            '',
            'if __name__ == "__main__":',
            f'    pytest.main([__file__, "-v", "--alluredir=./allure-results"])',
        ])

        return "\n".join(script_lines)

    def _generate_no_elements_script(self, platform: str, test_purpose: str) -> str:
        """生成没有元素时的提示脚本"""
        return f'''"""
{test_purpose} - {platform.upper()}
注意: 未检测到可操作的UI元素
"""

import pytest
import allure

@allure.feature("{platform.upper()}自动化测试")
class TestNoElements:
    """测试类 - 无可操作元素"""

    @allure.title("{test_purpose}")
    @pytest.mark.asyncio
    async def test_no_elements_found(self):
        """没有检测到可操作的UI元素"""
        # 检查截图是否有内容
        with allure.step("检查UI元素"):
            assert False, "未检测到可操作的UI元素，请检查截图质量或AI识别结果"

if __name__ == "__main__":
    pytest.main([__file__, "-v", "--alluredir=./allure-results"])
'''

    def _sanitize_class_name(self, name: str) -> str:
        """清理类名，确保符合Python命名规范"""
        # 只保留ASCII字母、数字和下划线，中文和其他字符替换为下划线
        name = ''.join(c if c.isascii() and (c.isalnum() or c in '_-') else '_' for c in name)
        # 移除连续的下划线
        while '__' in name:
            name = name.replace('__', '_')
        # 确保以字母开头
        if not name or name[0].isdigit() or name[0] == '_':
            name = 'Test_' + name
        return name

    def _sanitize_method_name(self, name: str) -> str:
        """清理方法名，确保符合Python命名规范"""
        # 只保留ASCII字母、数字和下划线，中文和其他字符替换为下划线
        name = ''.join(c if c.isascii() and (c.isalnum() or c in '_-') else '_' for c in name)
        # 转换为小写
        name = name.lower()
        # 移除连续的下划线
        while '__' in name:
            name = name.replace('__', '_')
        # 确保以字母开头
        if not name or name[0].isdigit() or name[0] == '_':
            name = 'test_' + name
        return name

    def validate_coverage(
        self,
        generated_script: str,
        original_elements: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        验证生成的脚本是否覆盖了所有元素

        Args:
            generated_script: 生成的脚本
            original_elements: 原始元素列表

        Returns:
            覆盖验证结果
        """
        all_elements = [elem.get("text", "").strip() for elem in original_elements]
        all_elements = [elem for elem in all_elements if elem]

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


# 便捷函数
def generate_ios_script(screenshot_data, test_purpose="iOS UI测试", project_name="iOSProject"):
    """生成iOS测试脚本"""
    generator = MidsceneScriptGenerator()
    return generator.generate_script(screenshot_data, "ios", test_purpose, project_name)


def generate_web_script(screenshot_data, test_purpose="Web UI测试", project_name="WebProject"):
    """生成Web测试脚本"""
    generator = MidsceneScriptGenerator()
    return generator.generate_script(screenshot_data, "web", test_purpose, project_name)


def generate_android_script(screenshot_data, test_purpose="Android UI测试", project_name="AndroidProject"):
    """生成Android测试脚本"""
    generator = MidsceneScriptGenerator()
    return generator.generate_script(screenshot_data, "android", test_purpose, project_name)


# 测试函数
if __name__ == "__main__":
    # 测试数据
    test_screenshots = [
        {
            "page_title": "登录页面",
            "elements": [
                {"text": "用户名", "type": "input", "id": "username"},
                {"text": "密码", "type": "input", "id": "password"},
                {"text": "登录", "type": "button", "id": "login-btn"},
                {"text": "忘记密码", "type": "link", "id": "forgot-pwd"},
                {"text": "微信登录", "type": "button", "id": "wechat-login"},
                {"text": "QQ登录", "type": "button", "id": "qq-login"},
            ]
        }
    ]

    # 生成iOS脚本
    print("=== iOS脚本 ===")
    ios_script = generate_ios_script(test_screenshots, "用户登录测试", "LoginApp")
    print(ios_script)
    print("\n" + "="*80 + "\n")

    # 生成Web脚本
    print("=== Web脚本 ===")
    web_script = generate_web_script(test_screenshots, "用户登录测试", "WebLogin")
    print(web_script)
    print("\n" + "="*80 + "\n")

    # 生成Android脚本
    print("=== Android脚本 ===")
    android_script = generate_android_script(test_screenshots, "用户登录测试", "AndroidLogin")
    print(android_script)
