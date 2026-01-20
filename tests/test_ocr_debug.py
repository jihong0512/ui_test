#!/usr/bin/env python3

import asyncio
import sys
import os

# Add the backend directory to Python path
sys.path.append('/Users/mac/AITestProject/uitest/backend')

from app.utils.ai_models import QwenOCRClient
from app.core.config import settings

async def test_ocr():
    """Test OCR functionality with a known screenshot"""
    print(f"Testing OCR with:")
    print(f"  API Key: {settings.QWEN_API_KEY[:10]}...")
    print(f"  Base URL: {settings.QWEN_BASE_URL}")
    print(f"  OCR Model: {settings.OCR_MODEL}")

    ocr_client = QwenOCRClient()

    # Test with a sample image URL since local file isn't available
    print("Testing OCR with a sample image URL...")

    try:
        # Test using base64 encoding of a simple test image or use a remote URL
        import base64
        import requests
        from io import BytesIO
        from PIL import Image

        # Create a simple test image
        img = Image.new('RGB', (200, 100), color='white')
        from PIL import ImageDraw, ImageFont
        draw = ImageDraw.Draw(img)

        # Try to add some text
        try:
            # Try to use a default font
            draw.text((10, 10), "Test OCR Text", fill='black')
            draw.text((10, 40), "Hello World", fill='black')
            draw.text((10, 70), "Test Button", fill='black')
        except:
            # If font loading fails, just draw basic text
            draw.text((10, 10), "Test OCR Text", fill='black')

        # Save to bytes
        img_bytes = BytesIO()
        img.save(img_bytes, format='PNG')
        img_bytes.seek(0)

        # Convert to base64 for API
        img_base64 = base64.b64encode(img_bytes.read()).decode('utf-8')

        # Test with the base64 image
        result = ocr_client.extract_text(image_path=None, image_base64=img_base64, prompt="请识别并提取图片中的所有文本内容")
        print(f"OCR Result:")
        print(f"  Success: {result.get('success')}")
        print(f"  Full Text: {result.get('full_text', 'N/A')}")
        if not result.get('success'):
            print(f"  Error: {result.get('error', 'Unknown error')}")
    except Exception as e:
        print(f"OCR Exception: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(test_ocr())