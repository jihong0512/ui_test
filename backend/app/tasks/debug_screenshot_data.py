"""
Debug tool to check screenshot analysis data
Helps troubleshoot script generation issues
"""
import asyncio
import json
from typing import Dict, Any, List
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from loguru import logger

from app.core.database import AsyncSessionLocal
from app.models.screenshot import Screenshot
from app.models.project import Project


async def debug_screenshot_data(project_id: int, screenshot_ids: List[int] = None):
    """
    Debug screenshot analysis data to understand what's available for script generation

    Args:
        project_id: Project ID
        screenshot_ids: Optional specific screenshot IDs
    """
    print(f"\n=== DEBUG: Analyzing screenshot data for project {project_id} ===\n")

    async with AsyncSessionLocal() as db:
        # 1. Get project info
        project_result = await db.execute(select(Project).where(Project.id == project_id))
        project = project_result.scalar_one_or_none()
        if project:
            print(f"Project: {project.name}")
            print(f"Config: {json.dumps(project.config or {}, indent=2)}")

        # 2. Get screenshots
        query = select(Screenshot).where(Screenshot.project_id == project_id)
        if screenshot_ids:
            query = query.where(Screenshot.id.in_(screenshot_ids))
        query = query.order_by(Screenshot.created_at)

        result = await db.execute(query)
        screenshots = result.scalars().all()

        print(f"\nTotal screenshots: {len(screenshots)}")

        for i, screenshot in enumerate(screenshots):
            print(f"\n--- Screenshot {i+1} ---")
            print(f"ID: {screenshot.id}")
            print(f"File Path: {screenshot.file_path}")
            print(f"MinIO Path: {screenshot.minio_path}")
            print(f"Platform: {screenshot.platform}")
            print(f"Page Title: {screenshot.page_title}")
            print(f"File Hash: {screenshot.file_hash}")
            print(f"Created At: {screenshot.created_at}")

            # Check meta data
            meta_data = screenshot.meta_data or {}
            print(f"Analysis Status: {meta_data.get('analysis_status', 'unknown')}")
            print(f"Is Duplicate: {meta_data.get('is_duplicate', False)}")

            # Check analysis result
            analysis_result = meta_data.get("analysis_result")
            if analysis_result:
                print(f"Analysis Result Available: True")

                # OCR result
                ocr_result = analysis_result.get("ocr_result", {})
                ocr_text = ocr_result.get("full_text", "")
                print(f"OCR Text Length: {len(ocr_text)} chars")
                print(f"OCR Text Preview: {ocr_text[:200]}...")

                # Vision result
                vision_result = analysis_result.get("vision_result", {})
                components = vision_result.get("components", [])
                interactions = vision_result.get("interactions", [])

                print(f"Components Count: {len(components)}")
                print(f"Interactions Count: {len(interactions)}")

                # Show first few components
                if components:
                    print("Sample Components:")
                    for j, comp in enumerate(components[:3]):
                        print(f"  {j+1}. Type: {comp.get('type')}, Text: {comp.get('text', '')[:50]}, Actions: {comp.get('possible_actions', [])}")

                # Show first few interactions
                if interactions:
                    print("Sample Interactions:")
                    for j, inter in enumerate(interactions[:3]):
                        print(f"  {j+1}. Type: {inter.get('type')}, Target: {inter.get('target', '')[:50]}, Description: {inter.get('description', '')[:50]}")

                # Layout structure
                layout = vision_result.get("layout_structure", {})
                if layout:
                    print(f"Layout Type: {layout.get('page_type', 'unknown')}")

            else:
                print("Analysis Result: Not Available")

            # Check if it's a duplicate
            duplicate_info = meta_data.get("duplicate_info")
            if duplicate_info:
                print(f"Duplicate Info: {duplicate_info}")

        print(f"\n=== END DEBUG ===\n")


async def check_script_generation_input(project_id: int):
    """
    Check the exact data format that would be sent to script generation
    """
    print(f"\n=== DEBUG: Script Generation Input for project {project_id} ===\n")

    from app.tasks.test_script_generation import get_analyzed_screenshots

    analyzed_screenshots = await get_analyzed_screenshots(project_id)

    print(f"Analyzed Screenshots Count: {len(analyzed_screenshots)}")

    for i, screenshot_data in enumerate(analyzed_screenshots):
        print(f"\n--- Screenshot Data {i+1} ---")
        print(json.dumps(screenshot_data, indent=2, ensure_ascii=False)[:1000] + "...")
        print(f"\nTotal data length: {len(json.dumps(screenshot_data, ensure_ascii=False))} chars")

    print(f"\n=== END DEBUG ===\n")


# Function to run debug from command line
async def main():
    import sys

    if len(sys.argv) < 2:
        print("Usage: python debug_screenshot_data.py <project_id> [screenshot_id1,screenshot_id2,...]")
        return

    project_id = int(sys.argv[1])
    screenshot_ids = None

    if len(sys.argv) > 2:
        screenshot_ids = [int(x) for x in sys.argv[2].split(",")]

    await debug_screenshot_data(project_id, screenshot_ids)
    await check_script_generation_input(project_id)


if __name__ == "__main__":
    asyncio.run(main())