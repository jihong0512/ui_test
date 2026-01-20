#!/usr/bin/env python3
"""
将Redis中的分析结果同步到MySQL数据库
"""
import asyncio
import sys
import os

# 添加项目路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

import redis
import json
from sqlalchemy import select, update
from app.core.database import AsyncSessionLocal
from app.models.screenshot import Screenshot
from loguru import logger

async def sync_redis_to_mysql():
    """将Redis中的分析结果同步到MySQL"""
    r = redis.from_url('redis://:redis123456@redis:6379/0', decode_responses=True)

    synced_count = 0
    error_count = 0

    logger.info("Starting Redis to MySQL sync...")

    # 收集所有需要更新的数据
    updates = []

    for screenshot_id in range(48, 63):
        key = f'screenshot:{screenshot_id}'
        data = r.get(key)

        if not data:
            logger.warning(f'ID {screenshot_id}: NOT FOUND in Redis')
            continue

        try:
            d = json.loads(data)
            analysis_result = d.get('analysis_result', {})

            # 检查是否有有效的分析结果
            ocr_result = analysis_result.get('ocr_result')
            vision_result = analysis_result.get('vision_result')

            if not ocr_result and not vision_result:
                logger.warning(f'ID {screenshot_id}: No valid analysis result')
                continue

            component_count = len(vision_result.get('components', [])) if vision_result else 0

            # 构建meta_data JSON片段
            meta_data = {
                "analysis_status": "completed",
                "analysis_timestamp": d.get('created_at') or None,
                "ocr_result": ocr_result,
                "vision_result": vision_result,
                "ocr_embedding": analysis_result.get('ocr_embedding'),
                "vision_embedding": analysis_result.get('vision_embedding'),
                "storage_targets": ["redis", "neo4j"]
            }

            updates.append({
                'id': screenshot_id,
                'meta_data': meta_data,
                'component_count': component_count
            })

        except Exception as e:
            error_count += 1
            logger.error(f'ID {screenshot_id}: ERROR - {e}')

    r.close()

    # 使用单个会话批量更新
    async with AsyncSessionLocal() as db:
        for update_data in updates:
            try:
                # 同时更新meta_data和component_count
                await db.execute(
                    update(Screenshot)
                    .where(Screenshot.id == update_data['id'])
                    .values(
                        meta_data=update_data['meta_data'],
                        component_count=update_data['component_count']
                    )
                )
                synced_count += 1
                logger.info(f'ID {update_data["id"]}: SYNCED - {update_data["component_count"]} components')
            except Exception as e:
                error_count += 1
                logger.error(f'ID {update_data["id"]}: UPDATE ERROR - {e}')

        # 一次性提交所有更新
        await db.commit()

    logger.info(f'=== SYNC COMPLETE ===')
    logger.info(f'Synced: {synced_count}')
    logger.info(f'Errors: {error_count}')

if __name__ == "__main__":
    asyncio.run(sync_redis_to_mysql())
