"""
Test fixed OCR using qwen-vl-plus
"""
import asyncio
import base64
from pathlib import Path
from openai import OpenAI

from app.core.config import settings


async def test_fixed_ocr(image_path: str):
    """Test fixed OCR using qwen-vl-plus"""
    print(f"\n=== Testing Fixed OCR with qwen-vl-plus ===")
    print(f"Image: {image_path}")

    if not Path(image_path).exists():
        print(f"❌ Image not found: {image_path}")
        return None

    try:
        client = OpenAI(
            api_key=settings.QWEN_API_KEY,
            base_url=settings.QWEN_BASE_URL,
            timeout=180.0
        )

        # Read image and encode
        with open(image_path, "rb") as f:
            image_data = base64.b64encode(f.read()).decode("utf-8")

        # OCR prompt
        ocr_prompt = """请识别图片中的所有文字内容，包括：
1. 按钮文字
2. 输入框标签
3. 标题和说明文字
4. 链接文字
5. 表格内容
6. 其他任何可见的文字

请返回完整的文本内容，保持原文格式。如果图片中没有文字，请返回空字符串。"""

        response = client.chat.completions.create(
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
                            "text": ocr_prompt
                        }
                    ]
                }
            ],
            max_tokens=4000,
            temperature=0.1
        )

        ocr_result = response.choices[0].message.content.strip()
        print(f"✅ OCR Success: {len(ocr_result)} characters")
        print(f"OCR Text: {ocr_result}")

        if ocr_result and len(ocr_result.strip()) > 0:
            print("✅ OCR extracted meaningful text content")
            return ocr_result
        else:
            print("⚠️ OCR extracted no text content")
            return ""

    except Exception as e:
        print(f"❌ OCR Error: {e}")
        import traceback
        traceback.print_exc()
        return None


async def test_integration():
    """Test integration with enhanced UI analysis"""
    print(f"\n=== Testing Integration with Enhanced UI Analysis ===")

    # Use the same image we tested before
    test_image = "/Users/mac/AITestProject/uitest/backend/storage/uploads/ios/4/ios_4_20251118_122216_618885.png"

    if not Path(test_image).exists():
        print(f"❌ Test image not found: {test_image}")
        return

    print("Testing fixed OCR...")
    ocr_result = await test_fixed_ocr(test_image)

    if ocr_result:
        print("✅ Fixed OCR working! The UI analysis should now work correctly.")
        print("Now screenshot analysis should return meaningful data for script generation.")
    else:
        print("❌ Fixed OCR still not working.")

    print(f"\n=== OCR Text Content ===")
    if ocr_result:
        print(f"Length: {len(ocr_result)} characters")
        print(f"Preview: {ocr_result[:500]}...")
        if len(ocr_result) > 10:
            print("✅ Contains meaningful text")
        else:
            print("⚠️ Very short or empty text")
    else:
        print("Empty")


if __name__ == "__main__":
    asyncio.run(test_integration())