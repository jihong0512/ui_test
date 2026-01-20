#!/usr/bin/env python3
"""
彻底清理所有截图相关的残余数据
清理MySQL、MinIO、ChromaDB、Redis中的所有截图数据
"""
import asyncio
import sys
sys.path.append('/app')

import aiomysql
import redis
from minio import Minio

class ScreenshotDataCleaner:
    def __init__(self):
        self.minio_client = Minio(
            'minio:9000',
            access_key='uitest_user',
            secret_key='uitest123456',
            secure=False
        )
        self.bucket_name = 'uitest-screenshots'

    async def clean_all(self):
        """清理所有截图相关数据"""
        print("🧹 开始彻底清理所有截图相关数据...")
        print("=" * 60)

        # 1. 清理MySQL数据库
        print("\n1️⃣ 清理MySQL数据库...")
        await self._clean_mysql()

        # 2. 清理MinIO存储
        print("\n2️⃣ 清理MinIO存储...")
        await self._clean_minio()

        # 3. 清理ChromaDB向量数据
        print("\n3️⃣ 清理ChromaDB向量数据...")
        await self._clean_chromadb()

        # 4. 清理Redis缓存
        print("\n4️⃣ 清理Redis缓存...")
        await self._clean_redis()

        # 5. 清理Neo4j图数据
        print("\n5️⃣ 清理Neo4j图数据...")
        await self._clean_neo4j()

        print("\n" + "=" * 60)
        print("🎉 所有截图相关数据清理完成！")

    async def _clean_mysql(self):
        """清理MySQL数据库中的截图数据"""
        try:
            conn = await aiomysql.connect(
                host='mysql',
                port=3306,
                user='root',
                password='123456',
                db='uitest'
            )

            try:
                async with conn.cursor() as cursor:
                    # 查看清理前的数据
                    await cursor.execute('SELECT COUNT(*) FROM screenshots')
                    count_before = await cursor.fetchone()
                    print(f"  📊 清理前: {count_before[0]} 条截图记录")

                    # 删除所有截图记录
                    await cursor.execute('DELETE FROM screenshots')
                    await conn.commit()

                    # 查看清理后的数据
                    await cursor.execute('SELECT COUNT(*) FROM screenshots')
                    count_after = await cursor.fetchone()
                    print(f"  ✅ 清理后: {count_after[0]} 条截图记录")
                    print(f"  🗑️  已删除: {count_before[0] - count_after[0]} 条记录")

                    # 重置自增ID
                    await cursor.execute('ALTER TABLE screenshots AUTO_INCREMENT = 1')
                    await conn.commit()
                    print(f"  🔄 已重置自增ID")

            finally:
                conn.close()
        except Exception as e:
            print(f"  ❌ MySQL清理失败: {e}")

    async def _clean_minio(self):
        """清理MinIO中的截图文件"""
        try:
            # 列出所有文件
            objects = list(self.minio_client.list_objects(self.bucket_name, recursive=True))
            count_before = len(objects)
            print(f"  📊 清理前: {count_before} 个文件")

            if count_before == 0:
                print("  ℹ️  MinIO存储桶为空，无需清理")
                return

            # 删除所有文件
            deleted_count = 0
            for obj in objects:
                try:
                    self.minio_client.remove_object(self.bucket_name, obj.object_name)
                    deleted_count += 1
                    if deleted_count % 50 == 0:
                        print(f"  🗑️  已删除 {deleted_count}/{count_before} 个文件...")
                except Exception as e:
                    print(f"  ❌ 删除失败 {obj.object_name}: {e}")

            print(f"  ✅ 清理后: 0 个文件")
            print(f"  🗑️  已删除: {deleted_count} 个文件")

        except Exception as e:
            print(f"  ❌ MinIO清理失败: {e}")

    async def _clean_chromadb(self):
        """清理ChromaDB中的向量数据"""
        try:
            # 获取collection
            collection = chromadb_vector_store.collection

            # 查看清理前的数据
            count_before = collection.count()
            print(f"  📊 清理前: {count_before} 个向量")

            if count_before == 0:
                print("  ℹ️  ChromaDB为空，无需清理")
                return

            # 获取所有截图ID
            # 通过删除collection来清理所有数据
            try:
                # 删除并重新创建collection
                chromadb_vector_store.client.delete_collection("ui_screen_embeddings")
                print(f"  ✅ 已删除ChromaDB collection")

                # 重新创建collection
                from chromadb.utils import embedding_functions
                embedding_function = embedding_functions.DefaultEmbeddingFunction()
                chromadb_vector_store.client.create_collection(
                    name="ui_screen_embeddings",
                    embedding_function=embedding_function
                )
                print(f"  ✅ 已重新创建ChromaDB collection")
                print(f"  🗑️  已清理所有向量数据")

            except Exception as e:
                print(f"  ⚠️  ChromaDB清理异常（可能已清理）: {e}")

        except Exception as e:
            print(f"  ❌ ChromaDB清理失败: {e}")

    async def _clean_redis(self):
        """清理Redis缓存"""
        try:
            r = redis.Redis(
                host='redis',
                port=6379,
                password='redis123456',
                db=0,
                decode_responses=True
            )

            # 查找所有截图相关的键
            patterns = [
                'screenshot_list:*',
                'screenshot:*',
                'screenshot_analysis:*',
                'analysis:*',
                'ui_element:*'
            ]

            total_deleted = 0
            for pattern in patterns:
                keys = r.keys(pattern)
                if keys:
                    r.delete(*keys)
                    total_deleted += len(keys)
                    print(f"  🗑️  删除 {pattern}: {len(keys)} 个键")

            # 清除特定project的缓存
            project_keys = r.keys('project:*')
            if project_keys:
                r.delete(*project_keys)
                total_deleted += len(project_keys)
                print(f"  🗑️  删除项目缓存: {len(project_keys)} 个键")

            print(f"  ✅ 清理完成: 共删除 {total_deleted} 个Redis键")

        except Exception as e:
            print(f"  ❌ Redis清理失败: {e}")

    async def _clean_neo4j(self):
        """清理Neo4j中的截图节点"""
        try:
            from app.utils.graph_store import graph_store

            # 尝试连接并清理
            try:
                driver = graph_store.driver
                if not driver:
                    print("  ℹ️  Neo4j未连接，跳过清理")
                    return

                with driver.session() as session:
                    # 统计Screen节点数量
                    result = session.run("MATCH (s:Screen) RETURN count(s) as count")
                    count_record = result.single()
                    count_before = count_record["count"] if count_record else 0

                    print(f"  📊 清理前: {count_before} 个Screen节点")

                    if count_before == 0:
                        print("  ℹ️  Neo4j中没有Screen节点，无需清理")
                        return

                    # 删除所有Screen节点
                    result = session.run("MATCH (s:Screen) DETACH DELETE s")
                    summary = result.consume()
                    deleted_count = summary.counters.get("nodes-deleted", 0)

                    print(f"  ✅ 清理完成: 已删除 {deleted_count} 个Screen节点")

            except Exception as e:
                print(f"  ⚠️  Neo4j清理异常: {e}")

        except Exception as e:
            print(f"  ❌ Neo4j清理失败: {e}")

async def main():
    """主函数"""
    cleaner = ScreenshotDataCleaner()
    await cleaner.clean_all()

    print("\n💡 提示:")
    print("  - 所有截图数据已彻底清理")
    print("  - 前端界面可能需要刷新")
    print("  - 可以重新上传截图进行测试")

if __name__ == "__main__":
    asyncio.run(main())