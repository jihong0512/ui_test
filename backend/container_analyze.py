#!/usr/bin/env python3

import asyncio
import sys
import os
from datetime import datetime

# Add the backend directory to Python path
sys.path.append('/app')

from app.utils.ai_models import QwenOCRClient, QwenVLClient
from app.core.config import settings
import json
import aiomysql

async def analyze_screenshot_directly(screenshot_id: int, file_path: str):
    """Analyze a single screenshot using direct OCR and Vision clients"""
    print(f"Analyzing screenshot {screenshot_id}: {file_path}")

    try:
        # Initialize clients
        ocr_client = QwenOCRClient()
        vision_client = QwenVLClient()

        # Perform OCR analysis
        print(f"  Performing OCR analysis...")
        ocr_result = ocr_client.extract_text(file_path)
        print(f"  OCR Success: {ocr_result.get('success')}")
        if ocr_result.get('success'):
            text = ocr_result.get('full_text', '')
            print(f"  OCR Text: {text[:100]}..." if len(text) > 100 else f"  OCR Text: {text}")

        # Perform Vision analysis
        print(f"  Performing Vision analysis...")
        vision_result = vision_client.analyze_image(
            image_path=file_path,
            prompt="请详细分析这张Web界面的截图，提取所有可交互的UI元素和组件信息。"
        )
        print(f"  Vision Success: {vision_result.get('success')}")

        # Combine results into metadata format expected by database
        metadata = {
            "ocr_result": ocr_result,
            "vision_result": vision_result,
            "analysis_timestamp": datetime.now().isoformat(),
            "analysis_status": "completed" if ocr_result.get('success') or vision_result.get('success') else "failed"
        }

        return metadata

    except Exception as e:
        print(f"  Error analyzing screenshot: {e}")
        import traceback
        traceback.print_exc()
        return {
            "ocr_result": {"success": False, "error": str(e)},
            "vision_result": {"success": False, "error": str(e)},
            "analysis_timestamp": datetime.now().isoformat(),
            "analysis_status": "failed"
        }

async def update_database_directly():
    """Update database directly with analysis results"""

    # Database connection - use container internal MySQL
    conn = await aiomysql.connect(
        host='mysql',
        port=3306,
        user='root',
        password='123456',
        db='uitest',
        charset='utf8mb4'
    )

    try:
        async with conn.cursor() as cursor:
            # Query screenshots that need analysis
            await cursor.execute(
                "SELECT id, file_path, platform FROM screenshots WHERE id = 1 LIMIT 1"
            )
            screenshots = await cursor.fetchall()

            print(f"Found {len(screenshots)} screenshots to analyze")

            for screenshot in screenshots:
                screenshot_id = screenshot[0]
                file_path = screenshot[1]
                platform = screenshot[2]

                print(f"\nProcessing screenshot ID {screenshot_id}")

                # Check if file exists
                if not os.path.exists(file_path):
                    print(f"  File not found: {file_path}")
                    continue

                # Perform analysis
                metadata = await analyze_screenshot_directly(screenshot_id, file_path)

                # Update database
                await cursor.execute(
                    "UPDATE screenshots SET metadata = %s, updated_at = NOW() WHERE id = %s",
                    (json.dumps(metadata, ensure_ascii=False), screenshot_id)
                )

                await conn.commit()
                print(f"  Updated database for screenshot {screenshot_id}")

            print(f"\nAnalysis completed!")

    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        conn.close()

if __name__ == "__main__":
    print("Starting direct screenshot analysis in container...")
    asyncio.run(update_database_directly())
    print("Analysis process completed!")