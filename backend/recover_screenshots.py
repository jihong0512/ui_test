#!/usr/bin/env python3
"""
截图数据恢复脚本
将本地截图文件恢复到MinIO和数据库中
"""
import os
import sys
import json
import asyncio
import aiomysql
from minio import Minio
from datetime import datetime
from pathlib import Path

# 添加项目路径
sys.path.append('/app')

class ScreenshotRecovery:
    def __init__(self):
        self.minio_client = Minio(
            'minio:9000',
            access_key='uitest_user',
            secret_key='uitest123456',
            secure=False
        )
        self.bucket_name = 'uitest-screenshots'

    async def recover_screenshots(self):
        """恢复所有截图文件"""
        print("🔄 开始恢复截图数据...")

        # 1. 确保MinIO存储桶存在
        try:
            if not self.minio_client.bucket_exists(self.bucket_name):
                self.minio_client.make_bucket(self.bucket_name)
                print(f"✅ 创建存储桶: {self.bucket_name}")
        except Exception as e:
            print(f"❌ 存储桶操作失败: {e}")
            return

        # 2. 连接数据库
        conn = await aiomysql.connect(
            host='mysql',
            port=3306,
            user='root',
            password='123456',
            db='uitest'
        )

        try:
            # 3. 扫描本地截图文件
            base_path = Path('/app/storage/uploads')
            platforms = ['web', 'android', 'ios']

            total_uploaded = 0
            total_records = 0

            for platform in platforms:
                platform_path = base_path / platform
                if not platform_path.exists():
                    continue

                print(f"\n📱 处理 {platform} 平台截图...")

                # 遍历该平台的所有子目录
                for project_dir in platform_path.iterdir():
                    if not project_dir.is_dir():
                        continue

                    project_id = project_dir.name
                    print(f"  📁 项目 {project_id}")

                    # 上传该项目的所有截图
                    for png_file in project_dir.glob("*.png"):
                        try:
                            # 上传到MinIO
                            minio_path = f"{platform}/{project_id}/{png_file.name}"
                            self.minio_client.fput_object(
                                self.bucket_name,
                                minio_path,
                                str(png_file)
                            )

                            # 创建数据库记录
                            await self._create_screenshot_record(
                                conn, png_file, platform, project_id, minio_path
                            )

                            total_uploaded += 1
                            total_records += 1

                            if total_uploaded % 10 == 0:
                                print(f"    ✅ 已恢复 {total_uploaded} 个截图...")

                        except Exception as e:
                            print(f"    ❌ 恢复 {png_file.name} 失败: {e}")

            print(f"\n🎉 恢复完成!")
            print(f"📊 总计恢复: {total_uploaded} 个截图")
            print(f"🗄️  数据库记录: {total_records} 条")

        finally:
            conn.close()

    async def _create_screenshot_record(self, conn, png_file, platform, project_id, minio_path):
        """创建截图数据库记录"""
        async with conn.cursor() as cursor:
            # 解析文件名获取信息
            filename = png_file.stem  # 去掉.png扩展名

            # 文件名格式: platform_projectId_timestamp_randomId.png
            parts = filename.split('_')
            if len(parts) >= 4:
                timestamp = parts[-2]
                file_size = png_file.stat().st_size

                # 插入数据库记录
                sql = """
                INSERT INTO screenshots (
                    project_id, file_name, file_path, minio_path, file_size,
                    platform, page_title, description, created_at, updated_at
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """

                await cursor.execute(sql, (
                    project_id,
                    png_file.name,
                    str(png_file),
                    minio_path,
                    file_size,
                    platform,
                    f"{platform.upper()}页面截图",
                    f"恢复的截图文件 - {platform}平台",
                    datetime.now(),
                    datetime.now()
                ))

                await conn.commit()

async def main():
    """主函数"""
    recovery = ScreenshotRecovery()
    await recovery.recover_screenshots()

if __name__ == "__main__":
    asyncio.run(main())