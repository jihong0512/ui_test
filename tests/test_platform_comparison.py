import asyncio
from app.ai.enhanced_script_generator import EnhancedScriptGenerator

async def test_platform_comparison():
    generator = EnhancedScriptGenerator()

    # Same scenario data, different platforms
    scenario_data = [{
        "scenario_name": "Test Scene",
        "description": "Test scene description",
        "screenshots": [{
            "screenshot_path": "storage/uploads/ios/3/ios_3_20251222_091435_005882.png",
            "page_title": "Test Screenshot",
            "page_url": ""
        }]
    }]

    print("Testing iOS platform...")
    try:
        ios_result = await generator.generate_scenario_based_script(
            scenarios=scenario_data,
            platform="ios",
            project_config={}
        )
        print(f"iOS result length: {len(ios_result) if ios_result else 0}")
    except Exception as e:
        print(f"iOS error: {e}")
        import traceback
        traceback.print_exc()

    print("\nTesting Web platform...")
    try:
        web_result = await generator.generate_scenario_based_script(
            scenarios=scenario_data,
            platform="web",
            project_config={}
        )
        print(f"Web result length: {len(web_result) if web_result else 0}")
    except Exception as e:
        print(f"Web error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(test_platform_comparison())