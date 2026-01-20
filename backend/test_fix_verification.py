"""
验证脚本生成修复的测试
"""
import asyncio


async def test_script_generation_fix():
    """测试脚本生成修复"""

    # 模拟一个有分析数据的截图对象
    class MockScreenshot:
        def __init__(self):
            self.id = 1
            self.page_title = "计划页面-计划首页"
            self.file_path = "/tmp/test.png"
            self.meta_data = {
                "analysis_status": "completed",
                "analysis_result": {
                    "ocr_result": {
                        "full_text": "计划页面-计划首页 今日计划 本周计划 本月计划 创建计划 查看详情 编辑 删除 计划标题 创建时间 状态"
                    },
                    "vision_result": {
                        "components": [
                            {
                                "type": "button",
                                "text": "创建计划",
                                "description": "创建新计划按钮",
                                "possible_actions": ["click"],
                                "selector": "button:has-text('创建计划')"
                            },
                            {
                                "type": "button",
                                "text": "查看详情",
                                "description": "查看计划详情按钮",
                                "possible_actions": ["click"],
                                "selector": "button:has-text('查看详情')"
                            },
                            {
                                "type": "button",
                                "text": "编辑",
                                "description": "编辑计划按钮",
                                "possible_actions": ["click"],
                                "selector": "button:has-text('编辑')"
                            },
                            {
                                "type": "button",
                                "text": "删除",
                                "description": "删除计划按钮",
                                "possible_actions": ["click"],
                                "selector": "button:has-text('删除')"
                            }
                        ],
                        "interactions": [
                            {
                                "type": "click",
                                "target": "创建计划按钮",
                                "description": "点击创建新计划"
                            }
                        ],
                        "layout_structure": {"page_type": "management_page"}
                    }
                }
            }

    # 创建模拟的场景
    mock_screenshot = MockScreenshot()
    scenario = {
        "scenario_name": "计划页面-计划首页",
        "description": "基于截图 计划页面-计划首页 的测试场景",
        "screenshots": [mock_screenshot],
        "screenshot_ids": [1],
    }

    # 测试各个平台的脚本生成
    platforms = ["web", "android", "ios"]

    for platform in platforms:
        print(f"\n=== 测试 {platform.upper()} 平台脚本生成 ===")

        try:
            # 导入修复后的脚本生成函数
            from app.tasks.script_generation_tasks import _generate_meaningful_script

            # 生成脚本
            script = await _generate_meaningful_script(scenario, platform, project_id=1)

            print(f"脚本长度: {len(script)}")
            print("\n=== 生成的脚本 ===")
            print(script)
            print("=== 脚本结束 ===\n")

            # 验证脚本质量
            validations = {
                "has_imports": "import" in script,
                "has_midscene": "midscene" in script,
                "has_async": "async def" in script or "async with" in script,
                "has_actions": "ai_" in script or "agent." in script,
                "has_specific_elements": any(
                    word in script
                    for word in ["计划", "首页", "创建", "编辑", "删除", "查看"]
                ),
                "is_not_placeholder": "TODO" not in script and "占位断言" not in script,
                "is_meaningful_length": len(script) > 500
            }

            print("=== 验证结果 ===")
            all_good = True
            for key, result in validations.items():
                status = "✅" if result else "❌"
                print(f"{status} {key}: {result}")
                if not result:
                    all_good = False

            if all_good:
                print(f"🎉 {platform.upper()} 平台脚本生成成功！")
            else:
                print(f"⚠️  {platform.upper()} 平台脚本生成有问题")

        except Exception as e:
            print(f"❌ {platform.upper()} 平台测试失败: {e}")
            import traceback
            traceback.print_exc()


if __name__ == "__main__":
    print("开始验证脚本生成修复...")
    asyncio.run(test_script_generation_fix())
    print("\n验证完成！")