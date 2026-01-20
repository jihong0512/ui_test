"""Simple test for script generation"""
import asyncio
from app.ai.enhanced_script_generator import enhanced_script_generator


async def test_simple_generation():
    """Test with minimal sample data"""

    # Sample data matching the expected format
    sample_data = [
        {
            "screenshot_id": 1,
            "screenshot_path": "/tmp/test.png",
            "page_title": "测试页面",
            "platform": "android",
            "ocr_result": {"full_text": "确定 取消 输入框"},
            "vision_result": {
                "components": [
                    {
                        "type": "button",
                        "text": "确定",
                        "description": "确定按钮",
                        "possible_actions": ["click"]
                    },
                    {
                        "type": "button",
                        "text": "取消",
                        "description": "取消按钮",
                        "possible_actions": ["click"]
                    }
                ],
                "interactions": [
                    {
                        "type": "click",
                        "target": "确定按钮",
                        "description": "点击确定按钮"
                    }
                ]
            },
            "screenshot_name": "测试截图"
        }
    ]

    try:
        script = await enhanced_script_generator._generate_with_deepseek_from_analysis(
            analysis_result={
                "results": sample_data,
                "success": True
            },
            platform="android",
            project_config={}
        )

        print("=== Generated Script ===")
        print(script)
        print("=== End Script ===")

        if script and len(script) > 100:
            print("✅ Script generated successfully")
        else:
            print("❌ Script generation failed")

    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(test_simple_generation())