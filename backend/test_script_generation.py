"""
Test script generation functionality
Used to verify the fixes for script generation issues
"""
import asyncio
import json
from app.tasks.test_script_generation import generate_script_from_analyzed_data
from app.tasks.debug_screenshot_data import debug_screenshot_data, check_script_generation_input


async def test_script_generation():
    """Test script generation with sample data"""

    # Sample analyzed screenshot data (similar to what would be returned from database)
    sample_screenshots = [
        {
            "screenshot_id": 123,
            "screenshot_name": "课程-走步-目标筛选",
            "screenshot_path": "/path/to/screenshot1.png",
            "minio_path": "minio://screenshots/screenshot1.png",
            "platform": "android",
            "page_title": "课程-走步-目标筛选",
            "ocr_text": "课程 走步 目标 筛选 确定 取消 保存 下一步",
            "elements": [
                {
                    "type": "button",
                    "text": "确定",
                    "description": "确定按钮",
                    "possible_actions": ["click"],
                    "selector": "button[text='确定']"
                },
                {
                    "type": "button",
                    "text": "取消",
                    "description": "取消按钮",
                    "possible_actions": ["click"],
                    "selector": "button[text='取消']"
                },
                {
                    "type": "text_field",
                    "text": "目标名称",
                    "description": "目标输入框",
                    "possible_actions": ["type_text", "fill"],
                    "selector": "input[placeholder='目标名称']"
                }
            ],
            "interactions": [
                {
                    "type": "click",
                    "target": "确定按钮",
                    "description": "点击确定按钮"
                },
                {
                    "type": "click",
                    "target": "取消按钮",
                    "description": "点击取消按钮"
                }
            ],
            "layout_structure": {
                "page_type": "form_page"
            },
            "business_context": "目标筛选流程",
            "analysis_timestamp": "2024-01-01T12:00:00",
            "is_duplicate": False
        }
    ]

    # Test script generation
    print("=== Testing Script Generation ===")

    for platform in ["android", "ios", "web"]:
        print(f"\n--- Testing {platform} Platform ---")

        try:
            script = await generate_script_from_analyzed_data(
                project_id=1,
                platform=platform,
                screenshot_data=sample_screenshots,
                project_config={},
                use_deepseek=True
            )

            print(f"Generated script length: {len(script)}")
            print("Script preview:")
            print(script[:1000] if script else "No script generated")

            # Check if script contains real content (not just placeholder)
            if script and len(script) > 500:
                # Check for meaningful content
                has_midscene_imports = "from midscene" in script
                has_actual_actions = "ai_action" in script or "ai_tap" in script
                has_elements = "确定" in script or "取消" in script

                print(f"Has Midscene imports: {has_midscene_imports}")
                print(f"Has actual actions: {has_actual_actions}")
                print(f"Has element references: {has_elements}")

                if has_midscene_imports and has_actual_actions and has_elements:
                    print("✅ Script generation appears successful!")
                else:
                    print("❌ Script generation failed or returned placeholder")
            else:
                print("❌ Script too short or empty")

        except Exception as e:
            print(f"❌ Error generating script: {e}")


if __name__ == "__main__":
    asyncio.run(test_script_generation())