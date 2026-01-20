"""
数据库和数据存储完整性验证工具
验证：ChromaDB、Redis、MySQL、MinIO、文件存储
"""
import asyncio
import os
import json
import hashlib
from pathlib import Path
from typing import Dict, Any, List
from datetime import datetime
from loguru import logger

try:
    import redis.asyncio as redis
except ImportError:
    logger.warning("Redis not available, using mock")
    redis = None

try:
    import chromadb
    from chromadb.config import Settings
except ImportError:
    logger.warning("ChromaDB not available, using mock")
    chromadb = None

try:
    import aiomysql
except ImportError:
    logger.warning("MySQL not available, using mock")
    aiomysql = None

try:
    from minio import Minio
    from minio.error import S3Error
except ImportError:
    logger.warning("MinIO not available, using mock")
    Minio = None

from app.core.config import settings

class DataIntegrityValidator:
    """数据完整性验证器"""

    def __init__(self):
        self.results = {
            "mysql": {"status": "unknown", "details": {}},
            "redis": {"status": "unknown", "details": {}},
            "chromadb": {"status": "unknown", "details": {}},
            "minio": {"status": "unknown", "details": {}},
            "file_storage": {"status": "unknown", "details": {}}
        }

    async def validate_mysql(self) -> Dict[str, Any]:
        """验证MySQL数据库"""
        logger.info("Validating MySQL database...")

        try:
            if not aiomysql:
                return {
                    "status": "unavailable",
                    "details": {"error": "MySQL driver not installed"},
                    "tables": {},
                    "records": {}
                }

            # 解析连接字符串
            import re
            match = re.match(r"mysql\+aiomysql://([^:]+):([^@]+)@([^:]+):(\d+)/(.+)", settings.DATABASE_URL)
            if not match:
                return {
                    "status": "error",
                    "details": {"error": "Invalid database URL format"},
                    "tables": {},
                    "records": {}
                }

            user, password, host, port, database = match.groups()

            # 连接数据库
            conn = await aiomysql.connect(
                host=host,
                port=int(port),
                user=user,
                password=password,
                db=database,
                autocommit=True
            )

            async with conn.cursor() as cursor:
                # 检查表是否存在
                await cursor.execute("SHOW TABLES")
                tables = [row[0] for row in await cursor.fetchall()]

                table_details = {}
                total_records = 0

                for table in tables:
                    await cursor.execute(f"SELECT COUNT(*) FROM {table}")
                    count = await cursor.fetchone()
                    table_details[table] = count[0]
                    total_records += count[0]

                await conn.close()

                return {
                    "status": "connected",
                    "details": {
                        "host": f"{host}:{port}",
                        "database": database,
                        "connection": "successful"
                    },
                    "tables": table_details,
                    "total_records": total_records
                }

        except Exception as e:
            return {
                "status": "error",
                "details": {"error": str(e)},
                "tables": {},
                "records": {}
            }

    async def validate_redis(self) -> Dict[str, Any]:
        """验证Redis缓存"""
        logger.info("Validating Redis...")

        try:
            if not redis:
                return {
                    "status": "unavailable",
                    "details": {"error": "Redis client not installed"},
                    "keys": 0,
                    "memory": "unknown"
                }

            # 解析连接字符串
            import re
            match = re.match(r"redis://:([^@]+)@([^:]+):(\d+)/(\d+)", settings.REDIS_URL)
            if not match:
                return {
                    "status": "error",
                    "details": {"error": "Invalid Redis URL format"},
                    "keys": 0,
                    "memory": "unknown"
                }

            password, host, port, db = match.groups()

            # 连接Redis
            redis_client = redis.Redis(
                host=host,
                port=int(port),
                password=password,
                db=int(db),
                decode_responses=True
            )

            # 测试连接
            await redis_client.ping()

            # 获取信息
            info = await redis_client.info()
            keys_count = await redis_client.dbsize()

            # 获取截图分析相关的键
            screenshot_keys = await redis_client.keys("screenshot_analysis:*")
            analysis_count = len(screenshot_keys)

            await redis_client.close()

            return {
                "status": "connected",
                "details": {
                    "host": f"{host}:{port}",
                    "database": db,
                    "memory_used": info.get("used_memory_human", "unknown"),
                    "connection": "successful"
                },
                "keys": keys_count,
                "screenshot_analysis_keys": analysis_count
            }

        except Exception as e:
            return {
                "status": "error",
                "details": {"error": str(e)},
                "keys": 0,
                "memory": "unknown"
            }

    async def validate_chromadb(self) -> Dict[str, Any]:
        """验证ChromaDB向量数据库"""
        logger.info("Validating ChromaDB...")

        try:
            if not chromadb:
                return {
                    "status": "unavailable",
                    "details": {"error": "ChromaDB not installed"},
                    "collections": 0,
                    "embeddings": 0
                }

            # 连接ChromaDB
            if settings.CHROMADB_PERSIST_DIRECTORY:
                client = chromadb.PersistentClient(
                    path=settings.CHROMADB_PERSIST_DIRECTORY,
                    settings=Settings(anonymized_telemetry=False)
                )
            else:
                client = chromadb.Client(settings=Settings(anonymized_telemetry=False))

            # 获取集合信息
            collections = client.list_collections()
            collection_count = len(collections)
            total_embeddings = 0

            collection_details = {}
            for collection in collections:
                try:
                    count = collection.count()
                    collection_details[collection.name] = count
                    total_embeddings += count
                except Exception as e:
                    collection_details[collection.name] = f"error: {e}"

            return {
                "status": "connected",
                "details": {
                    "persist_directory": settings.CHROMADB_PERSIST_DIRECTORY,
                    "collection_name": settings.CHROMADB_COLLECTION_NAME,
                    "connection": "successful"
                },
                "collections": collection_count,
                "embeddings": total_embeddings,
                "collection_details": collection_details
            }

        except Exception as e:
            return {
                "status": "error",
                "details": {"error": str(e)},
                "collections": 0,
                "embeddings": 0
            }

    async def validate_minio(self) -> Dict[str, Any]:
        """验证MinIO对象存储"""
        logger.info("Validating MinIO...")

        try:
            if not Minio:
                return {
                    "status": "unavailable",
                    "details": {"error": "MinIO client not installed"},
                    "buckets": 0,
                    "objects": 0
                }

            # 连接MinIO
            client = Minio(
                settings.MINIO_ENDPOINT,
                access_key=settings.MINIO_ACCESS_KEY,
                secret_key=settings.MINIO_SECRET_KEY,
                secure=settings.MINIO_SECURE
            )

            # 测试连接
            buckets = client.list_buckets()
            bucket_count = len(buckets)

            # 检查指定存储桶
            target_objects = 0
            bucket_details = {}

            for bucket in buckets:
                try:
                    objects = list(client.list_objects(bucket.name))
                    obj_count = len(objects)
                    bucket_details[bucket.name] = obj_count

                    if bucket.name == settings.MINIO_BUCKET:
                        target_objects = obj_count
                except Exception as e:
                    bucket_details[bucket.name] = f"error: {e}"

            return {
                "status": "connected",
                "details": {
                    "endpoint": settings.MINIO_ENDPOINT,
                    "public_endpoint": settings.MINIO_PUBLIC_ENDPOINT,
                    "target_bucket": settings.MINIO_BUCKET,
                    "connection": "successful"
                },
                "buckets": bucket_count,
                "target_bucket_objects": target_objects,
                "bucket_details": bucket_details
            }

        except Exception as e:
            return {
                "status": "error",
                "details": {"error": str(e)},
                "buckets": 0,
                "objects": 0
            }

    async def validate_file_storage(self) -> Dict[str, Any]:
        """验证文件存储"""
        logger.info("Validating file storage...")

        try:
            storage_dir = Path(settings.LOCAL_SCREENSHOT_DIR)

            if not storage_dir.exists():
                return {
                    "status": "error",
                    "details": {"error": f"Storage directory not found: {storage_dir}"},
                    "files": 0,
                    "size": 0
                }

            # 统计文件
            total_files = 0
            total_size = 0
            file_types = {}
            platform_distribution = {}

            for file_path in storage_dir.rglob("*"):
                if file_path.is_file():
                    total_files += 1
                    file_size = file_path.stat().st_size
                    total_size += file_size

                    # 文件类型统计
                    ext = file_path.suffix.lower()
                    file_types[ext] = file_types.get(ext, 0) + 1

                    # 平台分布统计
                    path_parts = file_path.parts
                    if "ios" in path_parts:
                        platform_distribution["ios"] = platform_distribution.get("ios", 0) + 1
                    elif "android" in path_parts:
                        platform_distribution["android"] = platform_distribution.get("android", 0) + 1
                    elif "web" in path_parts:
                        platform_distribution["web"] = platform_distribution.get("web", 0) + 1

            # 检查分析结果文件
            analysis_dir = storage_dir / "analysis"
            analysis_files = 0
            if analysis_dir.exists():
                analysis_files = len(list(analysis_dir.glob("**/*.json")))

            return {
                "status": "connected",
                "details": {
                    "storage_path": str(storage_dir),
                    "analysis_path": str(analysis_dir),
                    "connection": "successful"
                },
                "files": total_files,
                "size_bytes": total_size,
                "size_mb": round(total_size / (1024 * 1024), 2),
                "file_types": file_types,
                "platform_distribution": platform_distribution,
                "analysis_files": analysis_files
            }

        except Exception as e:
            return {
                "status": "error",
                "details": {"error": str(e)},
                "files": 0,
                "size": 0
            }

    async def validate_all(self) -> Dict[str, Any]:
        """验证所有存储系统"""
        logger.info("Starting comprehensive data integrity validation...")

        # 并行验证所有系统
        tasks = [
            self.validate_mysql(),
            self.validate_redis(),
            self.validate_chromadb(),
            self.validate_minio(),
            self.validate_file_storage()
        ]

        results = await asyncio.gather(*tasks, return_exceptions=True)

        self.results["mysql"] = results[0] if not isinstance(results[0], Exception) else {"status": "error", "details": {"error": str(results[0])}}
        self.results["redis"] = results[1] if not isinstance(results[1], Exception) else {"status": "error", "details": {"error": str(results[1])}}
        self.results["chromadb"] = results[2] if not isinstance(results[2], Exception) else {"status": "error", "details": {"error": str(results[2])}}
        self.results["minio"] = results[3] if not isinstance(results[3], Exception) else {"status": "error", "details": {"error": str(results[3])}}
        self.results["file_storage"] = results[4] if not isinstance(results[4], Exception) else {"status": "error", "details": {"error": str(results[4])}}

        # 生成完整性报告
        return await self.generate_integrity_report()

    async def generate_integrity_report(self) -> Dict[str, Any]:
        """生成完整性报告"""
        report = {
            "timestamp": datetime.utcnow().isoformat(),
            "overall_status": "unknown",
            "systems": self.results,
            "summary": {
                "total_systems": 5,
                "connected": 0,
                "errors": 0,
                "unavailable": 0
            },
            "recommendations": []
        }

        # 统计状态
        for system, result in self.results.items():
            status = result.get("status", "unknown")
            if status == "connected":
                report["summary"]["connected"] += 1
            elif status == "error":
                report["summary"]["errors"] += 1
            elif status == "unavailable":
                report["summary"]["unavailable"] += 1

        # 确定整体状态
        if report["summary"]["connected"] == report["summary"]["total_systems"]:
            report["overall_status"] = "healthy"
        elif report["summary"]["connected"] > 0:
            report["overall_status"] = "partial"
        else:
            report["overall_status"] = "critical"

        # 生成建议
        if self.results["mysql"]["status"] == "error":
            report["recommendations"].append("MySQL连接失败，请检查数据库服务状态和连接配置")

        if self.results["redis"]["status"] == "error":
            report["recommendations"].append("Redis连接失败，请检查Redis服务状态")

        if self.results["chromadb"]["status"] == "error":
            report["recommendations"].append("ChromaDB初始化失败，请检查存储目录权限")

        if self.results["minio"]["status"] == "error":
            report["recommendations"].append("MinIO连接失败，请检查对象存储服务")

        # 数据一致性检查
        file_count = self.results["file_storage"].get("files", 0)
        analysis_files = self.results["file_storage"].get("analysis_files", 0)

        if file_count > 0 and analysis_files == 0:
            report["recommendations"].append("发现截图文件但缺少分析结果，建议运行批量分析处理")

        return report

async def main():
    """主函数"""
    validator = DataIntegrityValidator()

    print("=" * 80)
    print("数据存储完整性验证")
    print("=" * 80)

    report = await validator.validate_all()

    print(f"\n验证时间: {report['timestamp']}")
    print(f"整体状态: {report['overall_status'].upper()}")
    print(f"系统状态: {report['summary']['connected']}/{report['summary']['total_systems']} 已连接")

    print("\n" + "=" * 40)
    print("各系统详细状态")
    print("=" * 40)

    for system, result in report["systems"].items():
        status = result.get("status", "unknown").upper()
        details = result.get("details", {})

        print(f"\n{system.upper()}:")
        print(f"  状态: {status}")

        if status == "CONNECTED":
            if system == "mysql":
                print(f"  数据库: {details.get('database')}")
                print(f"  表数量: {len(result.get('tables', {}))}")
                print(f"  总记录数: {result.get('total_records', 0)}")
            elif system == "redis":
                print(f"  键数量: {result.get('keys', 0)}")
                print(f"  截图分析键: {result.get('screenshot_analysis_keys', 0)}")
            elif system == "chromadb":
                print(f"  集合数量: {result.get('collections', 0)}")
                print(f"  嵌入数量: {result.get('embeddings', 0)}")
            elif system == "minio":
                print(f"  存储桶数量: {result.get('buckets', 0)}")
                print(f"  目标存储桶对象: {result.get('target_bucket_objects', 0)}")
            elif system == "file_storage":
                print(f"  文件数量: {result.get('files', 0)}")
                print(f"  总大小: {result.get('size_mb', 0)} MB")
                print(f"  分析文件: {result.get('analysis_files', 0)}")
        else:
            error = details.get("error", "Unknown error")
            print(f"  错误: {error}")

    if report["recommendations"]:
        print("\n" + "=" * 40)
        print("建议")
        print("=" * 40)
        for i, rec in enumerate(report["recommendations"], 1):
            print(f"{i}. {rec}")

    # 保存报告
    report_path = "data_integrity_report.json"
    with open(report_path, 'w', encoding='utf-8') as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    print(f"\n详细报告已保存: {report_path}")

if __name__ == "__main__":
    asyncio.run(main())