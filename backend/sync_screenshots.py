#!/usr/bin/env python3
"""
截图数据一致性检查和清理脚本
确保数据库记录和MinIO文件保持同步
"""
import os
import sys
import asyncio
import aiomysql
from minio import Minio
from datetime import datetime

# 添加项目路径
sys.path.append('/app')

class ScreenshotSync:
    def __init__(self):
        self.minio_client = Minio(
            'minio:9000',
            access_key='uitest_user',
            secret_key='uitest123456',
            secure=False
        )
        self.bucket_name = 'uitest-screenshots'

    async def check_and_clean(self):
        """检查数据一致性并清理无效记录"""
        print("🔍 开始检查截图数据一致性...")

        # 连接数据库
        conn = await aiomysql.connect(
            host='mysql',
            port=3306,
            user='root',
            password='123456',
            db='uitest'
        )

        try:
            # 1. 获取所有数据库记录
            async with conn.cursor() as cursor:
                await cursor.execute('SELECT id, minio_path, file_path FROM screenshots')
                db_records = await cursor.fetchall()

                print(f"📊 数据库中有 {len(db_records)} 条截图记录")

            # 2. 检查每个记录的文件是否存在
            invalid_records = []
            valid_records = []

            for record in db_records:
                screenshot_id, minio_path, file_path = record

                # 检查MinIO中的文件
                try:
                    if minio_path:
                        self.minio_client.stat_object(self.bucket_name, minio_path)
                        valid_records.append(record)
                    else:
                        invalid_records.append(record)
                except Exception as e:
                    print(f"❌ 截图 {screenshot_id} 文件不存在: {e}")
                    invalid_records.append(record)

            # 3. 清理无效记录
            if invalid_records:
                print(f"\n🗑️  发现 {len(invalid_records)} 条无效记录，开始清理...")

                for record in invalid_records:
                    screenshot_id = record[0]
                    await self._delete_screenshot_record(conn, screenshot_id)
                    print(f"  ✅ 删除无效记录: {screenshot_id}")

            # 4. 统计结果
            print(f"\n📋 清理结果:")
            print(f"  原始记录数: {len(db_records)}")
            print(f"  有效记录数: {len(valid_records)}")
            print(f"  清理记录数: {len(invalid_records)}")
            print(f"  最终记录数: {len(valid_records)}")

            # 5. 检查MinIO中有但数据库中没有的文件
            await self._check_orphaned_files(conn, valid_records)

        finally:
            conn.close()

    async def _delete_screenshot_record(self, conn, screenshot_id):
        """删除截图记录"""
        async with conn.cursor() as cursor:
            await cursor.execute('DELETE FROM screenshots WHERE id = %s', (screenshot_id,))
            await conn.commit()

    async def _check_orphaned_files(self, conn, valid_records):
        """检查孤立的MinIO文件"""
        print(f"\n🔍 检查孤立的MinIO文件...")

        # 获取数据库中所有的MinIO路径
        db_minio_paths = {record[1] for record in valid_records if record[1]}

        # 列出MinIO中的所有文件
        try:
            minio_files = set()
            for obj in self.minio_client.list_objects(self.bucket_name, recursive=True):
                minio_files.add(obj.object_name)

            orphaned_files = minio_files - db_minio_paths

            if orphaned_files:
                print(f"🗂️  发现 {len(orphaned_files)} 个孤立文件:")
                for file_path in list(orphaned_files)[:10]:  # 只显示前10个
                    print(f"  - {file_path}")

                if len(orphaned_files) > 10:
                    print(f"  ... 还有 {len(orphaned_files) - 10} 个文件")

                # 删除孤立文件
                print(f"\n🗑️  开始清理孤立文件...")
                deleted_count = 0
                failed_count = 0

                for file_path in orphaned_files:
                    try:
                        self.minio_client.remove_object(self.bucket_name, file_path)
                        deleted_count += 1
                        if deleted_count % 10 == 0:
                            print(f"  ✅ 已删除 {deleted_count} 个文件...")
                    except Exception as e:
                        failed_count += 1
                        print(f"  ❌ 删除失败 {file_path}: {e}")

                print(f"🎉 清理完成!")
                print(f"  成功删除: {deleted_count} 个文件")
                print(f"  删除失败: {failed_count} 个文件")
                print(f"  释放空间: 约 {deleted_count * 100} KB")
            else:
                print("✅ 没有发现孤立文件")

        except Exception as e:
            print(f"❌ 检查MinIO文件失败: {e}")

async def main():
    """主函数"""
    sync = ScreenshotSync()
    await sync.check_and_clean()

    print(f"\n🎉 截图数据一致性检查完成!")
    print(f"💡 提示: 前端界面可能需要刷新以显示最新数据")

if __name__ == "__main__":
    asyncio.run(main())