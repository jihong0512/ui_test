"""
Independent debug without Celery dependencies
"""
import asyncio
import json
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy import select
from app.core.config import settings
from app.models.screenshot import Screenshot
from app.ai.enhanced_script_generator import enhanced_script_generator
from app.utils.ai_models import deepseek_client


async def get_screenshot_data_from_db(project_id: int):
    """Get screenshot data directly from database"""

    # Create async engine
    engine = create_async_engine(settings.DATABASE_URL)
    SessionLocal = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async with SessionLocal() as db:
        try:
            result = await db.execute(
                select(Screenshot).where(Screenshot.project_id == project_id)
            )
            screenshots = result.scalars().all()

            analyzed_screenshots = []
            for screenshot in screenshots:
                meta_data = screenshot.meta_data or {}

                # Check if analysis completed
                if meta_data.get("analysis_status") != "completed":
                    continue

                analysis_result = meta_data.get("analysis_result")
                if not analysis_result:
                    continue

                ocr_result = analysis_result.get("ocr_result", {})
                vision_result = analysis_result.get("vision_result", {})

                screenshot_data = {
                    "screenshot_id": screenshot.id,
                    "screenshot_name": screenshot.page_title or "Unknown",
                    "screenshot_path": screenshot.file_path,
                    "minio_path": screenshot.minio_path,
                    "platform": screenshot.platform.value if hasattr(screenshot.platform, "value") else str(screenshot.platform),
                    "page_title": screenshot.page_title,
                    "ocr_text": ocr_result.get("full_text", ""),
                    "elements": vision_result.get("components", []),
                    "interactions": vision_result.get("interactions", []),
                    "layout_structure": vision_result.get("layout_structure", {}),
                    "business_context": meta_data.get("business_context"),
                    "is_duplicate": meta_data.get("is_duplicate", False)
                }

                analyzed_screenshots.append(screenshot_data)

            await engine.dispose()
            return analyzed_screenshots

        except Exception as e:
            print(f"Error getting data: {e}")
            await engine.dispose()
            return []


async def test_script_generation_direct():
    """Test script generation with sample data"""

    # Create sample data that matches "跳绳标签管理"
    sample_screenshots = [
        {
            "screenshot_id": 1,
            "screenshot_name": "跳绳标签管理",
            "screenshot_path": "/tmp/test.png",
            "platform": "web",
            "page_title": "跳绳标签管理",
            "ocr_text": "跳绳标签管理 添加标签 编辑 删除 搜索 标签名称 创建时间 标签类型 运动类型 训练目标",
            "elements": [
                {
                    "type": "button",
                    "text": "添加标签",
                    "description": "添加新标签按钮",
                    "possible_actions": ["click"],
                    "selector": "button:has-text('添加标签')"
                },
                {
                    "type": "input",
                    "text": "搜索",
                    "description": "搜索输入框",
                    "possible_actions": ["type_text", "fill"],
                    "selector": "input[placeholder='搜索']"
                },
                {
                    "type": "table",
                    "text": "标签列表",
                    "description": "标签数据表格",
                    "possible_actions": ["click", "verify_row_count"],
                    "selector": "table"
                },
                {
                    "type": "button",
                    "text": "编辑",
                    "description": "编辑标签按钮",
                    "possible_actions": ["click"],
                    "selector": "button:has-text('编辑')"
                },
                {
                    "type": "button",
                    "text": "删除",
                    "description": "删除标签按钮",
                    "possible_actions": ["click"],
                    "selector": "button:has-text('删除')"
                }
            ],
            "interactions": [
                {
                    "type": "click",
                    "target": "添加标签按钮",
                    "description": "点击添加新标签"
                },
                {
                    "type": "type_text",
                    "target": "搜索输入框",
                    "description": "在搜索框输入标签名称"
                },
                {
                    "type": "click",
                    "target": "编辑按钮",
                    "description": "编辑现有标签"
                }
            ],
            "layout_structure": {"page_type": "management_page"},
            "is_duplicate": False
        }
    ]

    print("=== TESTING SCRIPT GENERATION WITH SAMPLE DATA ===\n")

    for platform in ["web", "android", "ios"]:
        print(f"\n--- Testing {platform.upper()} Platform ---")

        try:
            # Format data for the generator
            formatted_data = []
            for screenshot in sample_screenshots:
                formatted_screenshot = {
                    "screenshot_id": screenshot.get("screenshot_id"),
                    "screenshot_path": screenshot.get("screenshot_path"),
                    "page_title": screenshot.get("page_title", "unknown"),
                    "platform": platform,
                    "ocr_result": {
                        "full_text": screenshot.get("ocr_text", "")
                    },
                    "vision_result": {
                        "components": screenshot.get("elements", []),
                        "interactions": screenshot.get("interactions", []),
                        "layout_structure": screenshot.get("layout_structure", {})
                    },
                    "screenshot_name": screenshot.get("screenshot_name", "unknown")
                }
                formatted_data.append(formatted_screenshot)

            print(f"Formatted data for {len(formatted_data)} screenshots")

            # Test prompt generation first
            prompt = enhanced_script_generator._build_enhanced_prompt(
                scenarios=formatted_data,
                platform=platform,
                project_config={}
            )

            print(f"Generated prompt length: {len(prompt)}")

            # Check if prompt contains our specific data
            if "跳绳" in prompt and "标签" in prompt:
                print("✅ Prompt contains specific screenshot data")
            else:
                print("❌ Prompt missing specific screenshot data")

            # Test DeepSeek generation
            print("Calling DeepSeek...")
            script = await deepseek_client.generate(
                prompt=prompt,
                max_tokens=3000,
                temperature=0.1
            )

            print(f"Generated script length: {len(script)}")
            print("\n=== GENERATED SCRIPT ===")
            print(script)
            print("=== END SCRIPT ===\n")

            # Validate script quality
            validation_results = {
                "has_imports": "import" in script,
                "has_midscene": "from midscene" in script or "Agent" in script,
                "has_actions": "ai_" in script or "agent." in script,
                "has_elements": any(word in script for word in ["跳绳", "标签", "添加", "编辑", "删除"]),
                "has_structure": "async def" in script or "def test_" in script,
                "is_meaningful": len(script) > 500 and not "TODO" in script
            }

            print("=== VALIDATION RESULTS ===")
            for key, result in validation_results.items():
                status = "✅" if result else "❌"
                print(f"{status} {key}: {result}")

            all_good = all(validation_results.values())
            if all_good:
                print("🎉 Script generation is working correctly!")
            else:
                print("⚠️  Script generation has issues")

        except Exception as e:
            print(f"❌ Error in {platform} generation: {e}")
            import traceback
            traceback.print_exc()


async def main():
    """Main function"""
    await test_script_generation_direct()


if __name__ == "__main__":
    asyncio.run(main())