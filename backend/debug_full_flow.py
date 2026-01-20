"""
Full end-to-end debug of script generation flow
"""
import asyncio
import json
from app.tasks.test_script_generation import get_analyzed_screenshots, generate_script_from_analyzed_data


async def debug_full_flow(project_id: int):
    """Debug the complete script generation flow"""

    print(f"=== DEBUG FULL FLOW FOR PROJECT {project_id} ===\n")

    # Step 1: Get analyzed screenshots
    print("Step 1: Getting analyzed screenshots...")
    analyzed_screenshots = await get_analyzed_screenshots(project_id)

    print(f"Found {len(analyzed_screenshots)} analyzed screenshots")

    if not analyzed_screenshots:
        print("❌ No analyzed screenshots found!")
        return

    # Step 2: Check the actual data structure
    print(f"\nStep 2: Examining screenshot data structure...")
    for i, screenshot in enumerate(analyzed_screenshots[:1]):  # Only check first one
        print(f"\n--- Screenshot {i+1} ---")
        print(f"Keys in screenshot data: {list(screenshot.keys())}")

        # Check each field
        for key, value in screenshot.items():
            if isinstance(value, (list, dict)):
                print(f"{key}: {type(value).__name__} (length: {len(value)})")
            else:
                print(f"{key}: {type(value).__name__} = {value}")

        # Detailed element and interaction info
        elements = screenshot.get("elements", [])
        interactions = screenshot.get("interactions", [])
        ocr_text = screenshot.get("ocr_text", "")

        print(f"Elements count: {len(elements)}")
        if elements:
            print("Sample elements:")
            for j, elem in enumerate(elements[:3]):
                print(f"  {j+1}. {elem}")

        print(f"Interactions count: {len(interactions)}")
        if interactions:
            print("Sample interactions:")
            for j, inter in enumerate(interactions[:3]):
                print(f"  {j+1}. {inter}")

        print(f"OCR text length: {len(ocr_text)}")
        print(f"OCR text preview: {ocr_text[:200]}...")

    # Step 3: Test script generation with actual data
    print(f"\nStep 3: Testing script generation with actual data...")

    for platform in ["web", "android", "ios"]:
        print(f"\n--- Testing {platform} ---")

        try:
            # Convert to the expected format
            formatted_data = []
            for screenshot in analyzed_screenshots:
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

            # Test prompt generation
            from app.ai.enhanced_script_generator import enhanced_script_generator
            prompt = enhanced_script_generator._build_enhanced_prompt(
                scenarios=formatted_data,
                platform=platform,
                project_config={}
            )

            print(f"Generated prompt length: {len(prompt)}")
            print(f"Prompt preview (first 500 chars): {prompt[:500]}...")

            # Check if prompt contains the actual data
            has_screenshot_data = any(
                key in prompt.lower()
                for key in ["跳绳", "标签", "管理", "button", "input"]
            )
            print(f"Prompt contains actual data: {has_screenshot_data}")

            # Test DeepSeek generation
            from app.utils.ai_models import deepseek_client
            script = await deepseek_client.generate(
                prompt=prompt,
                max_tokens=2000,
                temperature=0.1
            )

            print(f"DeepSeek response length: {len(script)}")
            print(f"Response preview (first 500 chars): {script[:500]}...")

            # Check if script is meaningful
            has_imports = "import" in script
            has_agent = "Agent" in script or "agent" in script
            has_actions = "ai_" in script
            has_elements = any(
                element in script
                for element in ["跳绳", "标签", "button", "click", "tap"]
            )

            print(f"Script has imports: {has_imports}")
            print(f"Script has agent: {has_agent}")
            print(f"Script has actions: {has_actions}")
            print(f"Script has element references: {has_elements}")

            if has_imports and has_agent and has_actions and has_elements:
                print("✅ Script generation appears successful!")
            else:
                print("❌ Script generation returned placeholder")

        except Exception as e:
            print(f"❌ Error in {platform}: {e}")
            import traceback
            traceback.print_exc()

    print(f"\n=== END DEBUG ===")


if __name__ == "__main__":
    # Replace with your actual project ID
    project_id = 1  # Change this to your actual project ID
    asyncio.run(debug_full_flow(project_id))