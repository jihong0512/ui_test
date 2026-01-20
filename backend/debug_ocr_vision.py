"""
Debug OCR and Vision analysis functionality
"""
import asyncio
import json
from pathlib import Path
from loguru import logger
from app.utils.ai_models import qwen_ocr_client, qwen_vl_client
from app.services.enhanced_ui_analysis import EnhancedUIAnalysisService


async def test_ocr_analysis(image_path: str):
    """Test OCR analysis"""
    print(f"\n=== Testing OCR Analysis ===")
    print(f"Image path: {image_path}")

    if not Path(image_path).exists():
        print(f"❌ Image file not found: {image_path}")
        return

    try:
        print("Performing OCR analysis...")
        result = qwen_ocr_client.extract_text(image_path)

        print(f"OCR result success: {result.get('success', False)}")
        print(f"Full text: {result.get('full_text', 'No text extracted')}")
        print(f"Text length: {len(result.get('full_text', ''))}")

        if result.get('success'):
            print("✅ OCR analysis successful")
        else:
            print(f"❌ OCR analysis failed: {result.get('error', 'Unknown error')}")

    except Exception as e:
        print(f"❌ Exception in OCR analysis: {e}")
        import traceback
        traceback.print_exc()


async def test_vision_analysis(image_path: str, platform: str = "web"):
    """Test Vision analysis"""
    print(f"\n=== Testing Vision Analysis ===")
    print(f"Image path: {image_path}")
    print(f"Platform: {platform}")

    if not Path(image_path).exists():
        print(f"❌ Image file not found: {image_path}")
        return

    try:
        print("Performing vision analysis...")
        result = qwen_vl_client.analyze_image(image_path,
            prompt=f"请分析这张{platform}应用截图中的UI元素，包括按钮、输入框、文本标签等。返回详细的分析结果，包含元素类型、位置、可操作属性等。"
        )

        print(f"Vision result success: {result.get('success', False)}")
        print(f"Raw result: {json.dumps(result, indent=2, ensure_ascii=False)}")

        if result.get('success'):
            print("✅ Vision analysis successful")
        else:
            print(f"❌ Vision analysis failed: {result.get('error', 'Unknown error')}")

    except Exception as e:
        print(f"❌ Exception in vision analysis: {e}")
        import traceback
        traceback.print_exc()


async def test_enhanced_ui_analysis(image_path: str, platform: str = "web"):
    """Test Enhanced UI Analysis Service"""
    print(f"\n=== Testing Enhanced UI Analysis Service ===")
    print(f"Image path: {image_path}")
    print(f"Platform: {platform}")

    if not Path(image_path).exists():
        print(f"❌ Image file not found: {image_path}")
        return

    try:
        service = EnhancedUIAnalysisService()
        await service.init_redis()

        print("Performing enhanced UI analysis...")
        result = await service.analyze_screenshot_collection(
            screenshot_paths=[image_path],
            platform=platform,
            vision_model="qwen-vl-plus",
            use_cache=False  # Force fresh analysis
        )

        print(f"Enhanced analysis success: {result.get('success', False)}")

        if result.get('success') and result.get('results'):
            screenshot_result = result['results'][0]
            ocr_result = screenshot_result.get('ocr_result', {})
            vision_result = screenshot_result.get('vision_result', {})

            print(f"OCR full text: {ocr_result.get('full_text', 'No text')}")
            print(f"OCR text length: {len(ocr_result.get('full_text', ''))}")

            print(f"Vision components count: {len(vision_result.get('components', []))}")
            print(f"Vision interactions count: {len(vision_result.get('interactions', []))}")

            # Show some sample data
            if vision_result.get('components'):
                print("\nSample components:")
                for i, comp in enumerate(vision_result['components'][:3]):
                    print(f"  {i+1}. Type: {comp.get('type')}, Text: {comp.get('text', '')}")

            if vision_result.get('interactions'):
                print("\nSample interactions:")
                for i, inter in enumerate(vision_result['interactions'][:3]):
                    print(f"  {i+1}. Type: {inter.get('type')}, Target: {inter.get('target', '')}")

        else:
            print(f"❌ Enhanced analysis failed: {result.get('error', 'Unknown error')}")

    except Exception as e:
        print(f"❌ Exception in enhanced analysis: {e}")
        import traceback
        traceback.print_exc()
    finally:
        if 'service' in locals():
            await service.close_redis()


async def test_with_sample_images():
    """Test with sample images in the project"""

    # Look for sample images
    image_extensions = ['.png', '.jpg', '.jpeg', '.bmp']
    sample_paths = []

    # Common directories to search
    search_dirs = [
        "/Users/mac/AITestProject/uitest/backend",
        "/Users/mac/AITestProject/uitest",
        "/Users/mac/AITestProject"
    ]

    for search_dir in search_dirs:
        if Path(search_dir).exists():
            for ext in image_extensions:
                sample_paths.extend(Path(search_dir).glob(f"**/*{ext}"))

    if sample_paths:
        print(f"Found {len(sample_paths)} sample images")
        # Use first few images for testing
        test_paths = [str(p) for p in sample_paths[:3]]

        for i, img_path in enumerate(test_paths, 1):
            print(f"\n{'='*60}")
            print(f"TESTING SAMPLE IMAGE {i}: {img_path}")
            print(f"{'='*60}")

            # Test with different platforms
            for platform in ["web", "android", "ios"]:
                await test_enhanced_ui_analysis(img_path, platform)
    else:
        print("❌ No sample images found for testing")
        print("Please provide a path to a screenshot file:")
        print("python debug_ocr_vision.py <path_to_image>")


async def main():
    """Main function"""
    import sys

    if len(sys.argv) > 1:
        # Test with provided image path
        image_path = sys.argv[1]
        platform = sys.argv[2] if len(sys.argv) > 2 else "web"

        print(f"Testing with provided image: {image_path}")

        await test_ocr_analysis(image_path)
        await test_vision_analysis(image_path, platform)
        await test_enhanced_ui_analysis(image_path, platform)
    else:
        # Test with sample images
        await test_with_sample_images()


if __name__ == "__main__":
    asyncio.run(main())