"""
Simple OCR test without dependencies
"""
import asyncio
import json
import base64
from pathlib import Path
from openai import OpenAI

from app.core.config import settings


class SimpleOCRTest:
    def __init__(self):
        """Initialize test with direct API calls"""
        self.ocr_client = OpenAI(
            api_key=settings.QWEN_API_KEY,
            base_url=settings.QWEN_BASE_URL,
            timeout=180.0
        )
        self.vision_client = OpenAI(
            api_key=settings.QWEN_API_KEY,
            base_url=settings.QWEN_BASE_URL,
            timeout=180.0
        )

    def test_ocr_direct(self, image_path: str):
        """Test OCR with direct API call"""
        print(f"\n=== Testing OCR Directly ===")
        print(f"Image: {image_path}")

        if not Path(image_path).exists():
            print(f"❌ Image not found: {image_path}")
            return

        try:
            # Read image and encode
            with open(image_path, "rb") as f:
                image_data = base64.b64encode(f.read()).decode("utf-8")

            # OCR prompt
            ocr_prompt = """请识别图片中的所有文本内容，包括：
1. 按钮文字
2. 输入框标签
3. 标题和说明文字
4. 链接文字
5. 表格内容
6. 其他任何可见的文字

请返回完整的文本内容，保持原文格式。"""

            response = self.ocr_client.chat.completions.create(
                model="qwen-ocr",
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "image_url",
                                "image_url": {
                                    "url": f"data:image/png;base64,{image_data}"
                                }
                            },
                            {
                                "type": "text",
                                "text": ocr_prompt
                            }
                        ]
                    }
                ],
                max_tokens=4000,
                temperature=0.1
            )

            ocr_result = response.choices[0].message.content
            print(f"OCR Success: ✅")
            print(f"OCR Text Length: {len(ocr_result)}")
            print(f"OCR Text: {ocr_result}")

            return ocr_result

        except Exception as e:
            print(f"❌ OCR Error: {e}")
            import traceback
            traceback.print_exc()
            return None

    def test_vision_direct(self, image_path: str, platform: str = "web"):
        """Test Vision with direct API call"""
        print(f"\n=== Testing Vision Directly ===")
        print(f"Image: {image_path}, Platform: {platform}")

        if not Path(image_path).exists():
            print(f"❌ Image not found: {image_path}")
            return

        try:
            # Read image and encode
            with open(image_path, "rb") as f:
                image_data = base64.b64encode(f.read()).decode("utf-8")

            # Vision prompt
            vision_prompt = f"""请分析这张{platform}应用截图，识别所有UI元素并返回JSON格式结果。

请识别以下元素类型：
- button（按钮）
- input（输入框）
- text_field（文本字段）
- link（链接）
- image（图片）
- checkbox（复选框）
- radio（单选按钮）
- dropdown（下拉菜单）
- list（列表）
- table（表格）
- slider（滑块）
- tab（标签页）
- modal（模态框）

对于每个元素，请提供：
- type: 元素类型
- text: 显示的文本
- description: 元素描述
- position: 位置信息（可选）
- possible_actions: 可执行的操作（click, type, select等）
- selector: 选择器信息（可选）

请返回JSON格式的分析结果，包含components数组。"""

            response = self.vision_client.chat.completions.create(
                model="qwen-vl-plus",
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "image_url",
                                "image_url": {
                                    "url": f"data:image/png;base64,{image_data}"
                                }
                            },
                            {
                                "type": "text",
                                "text": vision_prompt
                            }
                        ]
                    }
                ],
                max_tokens=4000,
                temperature=0.1
            )

            vision_result = response.choices[0].message.content
            print(f"Vision Success: ✅")
            print(f"Vision Result Length: {len(vision_result)}")
            print(f"Vision Result: {vision_result}")

            # Try to parse JSON
            try:
                # Extract JSON from response
                import re
                json_match = re.search(r'\{[\s\S]*\}', vision_result)
                if json_match:
                    json_data = json.loads(json_match.group())
                    print(f"Parsed JSON components: {len(json_data.get('components', []))}")

                    # Show sample components
                    components = json_data.get('components', [])
                    for i, comp in enumerate(components[:5]):
                        print(f"Component {i+1}: {comp}")
                else:
                    print("No JSON found in response")
            except Exception as parse_error:
                print(f"JSON parsing failed: {parse_error}")

            return vision_result

        except Exception as e:
            print(f"❌ Vision Error: {e}")
            import traceback
            traceback.print_exc()
            return None


def find_test_images():
    """Find test images"""
    search_dirs = [
        "/Users/mac/AITestProject/uitest",
        "/Users/mac/AITestProject",
        "/tmp"
    ]

    for search_dir in search_dirs:
        if Path(search_dir).exists():
            images = list(Path(search_dir).glob("**/*.png"))
            if images:
                print(f"Found {len(images)} images in {search_dir}")
                for i, img in enumerate(images[:5]):
                    print(f"  {i+1}. {img}")
                return [str(img) for img in images[:3]]

    print("No PNG images found")
    return []


def main():
    """Main function"""
    print("=== OCR and Vision Direct Test ===\n")

    print("Testing Qwen models configuration:")
    print(f"QWEN_API_KEY: {'Set' if settings.QWEN_API_KEY else 'Not set'}")
    print(f"QWEN_BASE_URL: {settings.QWEN_BASE_URL}")
    print(f"VISION_MODEL: {settings.VISION_MODEL}")

    # Find test images
    images = find_test_images()

    if not images:
        print("\nNo test images found. Please provide a path to a PNG file:")
        print("python simple_ocr_test.py <path_to_png_file>")
        return

    # Test with found images
    tester = SimpleOCRTest()

    for img_path in images:
        print(f"\n{'='*60}")
        print(f"TESTING: {img_path}")
        print(f"{'='*60}")

        # Test OCR
        ocr_result = tester.test_ocr_direct(img_path)

        # Test Vision
        vision_result = tester.test_vision_direct(img_path)

        # Summary
        ocr_success = ocr_result and len(ocr_result.strip()) > 0
        vision_success = vision_result and len(vision_result.strip()) > 0

        print(f"\nSUMMARY:")
        print(f"OCR: {'✅ Success' if ocr_success else '❌ Failed'}")
        print(f"Vision: {'✅ Success' if vision_success else '❌ Failed'}")

        if not ocr_success and not vision_success:
            print("Both OCR and Vision failed - check API configuration and image format")


if __name__ == "__main__":
    main()