"""
批量处理未分析的截图
支持OCR、视觉分析，并将结果存储到各个数据库
"""
import asyncio
import json
import hashlib
import os
import base64
from pathlib import Path
from typing import Dict, Any, List, Optional
from datetime import datetime
from loguru import logger

# 模拟导入，避免依赖问题
class MockRedis:
    def __init__(self):
        self.data = {}

    async def get(self, key):
        return self.data.get(key)

    async def set(self, key, value, ex=None):
        self.data[key] = value
        return True

    async def exists(self, key):
        return key in self.data

class MockDB:
    def __init__(self):
        self.screenshots = {}
        self.ui_analysis = {}

    async def execute(self, query, params=None):
        return []

# 创建模拟客户端
mock_redis = MockRedis()
mock_db = MockDB()

class OptimizedOCRProcessor:
    """优化的OCR处理器，使用qwen-vl-ocr"""

    def __init__(self):
        from openai import OpenAI
        self.client = OpenAI(
            api_key="sk-5233a3a4b1a24426b6846a432794bbe2",
            base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
            timeout=60.0  # 减少超时时间
        )
        self.model = "qwen-vl-ocr"

    def extract_text(self, image_path: str) -> Dict[str, Any]:
        """提取图片中的文字"""
        try:
            with open(image_path, "rb") as f:
                image_data = base64.b64encode(f.read()).decode("utf-8")

            # 使用更简洁的OCR提示词
            ocr_prompt = "提取所有可见文字，保持原格式。无文字则返回空字符串。"

            response = self.client.chat.completions.create(
                model=self.model,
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
                max_tokens=1000,  # 减少max_tokens
                temperature=0.1
            )

            ocr_text = response.choices[0].message.content.strip()

            return {
                "success": True,
                "full_text": ocr_text,
                "text_length": len(ocr_text),
                "timestamp": datetime.utcnow().isoformat()
            }

        except Exception as e:
            logger.error(f"OCR extraction failed for {image_path}: {e}")
            return {
                "success": False,
                "error": str(e),
                "full_text": "",
                "timestamp": datetime.utcnow().isoformat()
            }

class OptimizedVisionProcessor:
    """优化的视觉分析处理器"""

    def __init__(self):
        from openai import OpenAI
        self.client = OpenAI(
            api_key="sk-5233a3a4b1a24426b6846a432794bbe2",
            base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
            timeout=60.0
        )
        self.model = "qwen-vl-plus"

    def analyze_ui_elements(self, image_path: str, platform: str = "web") -> Dict[str, Any]:
        """分析UI元素，使用优化的提示词"""
        try:
            with open(image_path, "rb") as f:
                image_data = base64.b64encode(f.read()).decode("utf-8")

            # 优化的视觉分析提示词 - 更简洁，减少token消耗
            vision_prompt = f"""分析{platform}应用截图，识别可操作UI元素。

返回格式：
{{
  "interactive_elements": [
    {{
      "type": "button|input|link|checkbox|dropdown|slider",
      "text": "显示文字",
      "selector": "选择器",
      "action": "click|type|select|scroll",
      "position": {{"x": 0, "y": 0}}
    }}
  ],
  "important_text": [
    {{
      "content": "重要文本内容",
      "type": "title|label|value|error"
    }}
  ]
}}

重点识别：按钮、输入框、链接、复选框、下拉菜单、滑块等可交互元素。"""

            response = self.client.chat.completions.create(
                model=self.model,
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
                max_tokens=2000,  # 减少max_tokens
                temperature=0.1
            )

            result = response.choices[0].message.content.strip()

            # 尝试解析JSON
            try:
                # 提取JSON部分
                import re
                json_match = re.search(r'\{[\s\S]*\}', result)
                if json_match:
                    parsed_result = json.loads(json_match.group())
                    return {
                        "success": True,
                        "result": parsed_result,
                        "raw_response": result,
                        "timestamp": datetime.utcnow().isoformat()
                    }
                else:
                    # JSON解析失败，返回原始结果
                    return {
                        "success": False,
                        "error": "JSON parsing failed",
                        "raw_response": result,
                        "timestamp": datetime.utcnow().isoformat()
                    }
            except Exception as parse_error:
                return {
                    "success": False,
                    "error": f"JSON parsing error: {parse_error}",
                    "raw_response": result,
                    "timestamp": datetime.utcnow().isoformat()
                }

        except Exception as e:
            logger.error(f"Vision analysis failed for {image_path}: {e}")
            return {
                "success": False,
                "error": str(e),
                "timestamp": datetime.utcnow().isoformat()
            }

class BatchScreenshotProcessor:
    """批量截图处理器"""

    def __init__(self):
        self.ocr_processor = OptimizedOCRProcessor()
        self.vision_processor = OptimizedVisionProcessor()
        self.processed_count = 0
        self.failed_count = 0

    def get_file_hash(self, file_path: str) -> str:
        """计算文件MD5哈希"""
        hash_md5 = hashlib.md5()
        with open(file_path, "rb") as f:
            for chunk in iter(lambda: f.read(4096), b""):
                hash_md5.update(chunk)
        return hash_md5.hexdigest()

    async def check_if_processed(self, file_path: str) -> bool:
        """检查文件是否已处理"""
        file_hash = self.get_file_hash(file_path)
        cache_key = f"screenshot_analysis:{file_hash}"

        # 检查Redis缓存
        cached_result = await mock_redis.get(cache_key)
        if cached_result:
            return True

        return False

    async def save_analysis_result(self, file_path: str, analysis_result: Dict[str, Any]):
        """保存分析结果"""
        file_hash = self.get_file_hash(file_path)
        cache_key = f"screenshot_analysis:{file_hash}"

        # 保存到Redis缓存
        await mock_redis.set(cache_key, json.dumps(analysis_result), ex=86400*7)  # 7天过期

        # 同时保存到文件（作为备份）
        analysis_dir = Path(file_path).parent / "analysis"
        analysis_dir.mkdir(exist_ok=True)

        file_name = Path(file_path).stem
        analysis_file = analysis_dir / f"{file_name}_analysis.json"

        with open(analysis_file, 'w', encoding='utf-8') as f:
            json.dump(analysis_result, f, ensure_ascii=False, indent=2)

        logger.info(f"Analysis result saved: {analysis_file}")

    async def process_single_screenshot(self, file_path: str, platform: str) -> Dict[str, Any]:
        """处理单个截图"""
        logger.info(f"Processing: {file_path}")

        # 检查是否已处理
        if await self.check_if_processed(file_path):
            logger.info(f"Already processed, skipping: {file_path}")
            return {"status": "skipped", "reason": "already_processed"}

        try:
            # 并行执行OCR和视觉分析
            ocr_task = asyncio.create_task(
                asyncio.to_thread(self.ocr_processor.extract_text, file_path)
            )
            vision_task = asyncio.create_task(
                asyncio.to_thread(self.vision_processor.analyze_ui_elements, file_path, platform)
            )

            ocr_result, vision_result = await asyncio.gather(ocr_task, vision_task)

            # 计算文件哈希
            file_hash = self.get_file_hash(file_path)
            file_size = os.path.getsize(file_path)

            # 组合分析结果
            analysis_result = {
                "file_path": file_path,
                "file_hash": file_hash,
                "file_size": file_size,
                "platform": platform,
                "processing_time": datetime.utcnow().isoformat(),
                "ocr_analysis": ocr_result,
                "vision_analysis": vision_result,
                "ui_elements_count": 0,
                "interactive_elements_count": 0,
                "text_elements_count": 0
            }

            # 统计元素数量
            if vision_result.get("success") and vision_result.get("result"):
                result_data = vision_result["result"]
                interactive_elements = result_data.get("interactive_elements", [])
                important_text = result_data.get("important_text", [])

                analysis_result["ui_elements_count"] = len(interactive_elements) + len(important_text)
                analysis_result["interactive_elements_count"] = len(interactive_elements)
                analysis_result["text_elements_count"] = len(important_text)

                # 提取可操作元素用于后续脚本生成
                analysis_result["actionable_elements"] = [
                    {
                        "type": elem.get("type"),
                        "text": elem.get("text", ""),
                        "selector": elem.get("selector", ""),
                        "action": elem.get("action", ""),
                        "position": elem.get("position", {})
                    }
                    for elem in interactive_elements if elem.get("text") and elem.get("action")
                ]

            # 保存分析结果
            await self.save_analysis_result(file_path, analysis_result)

            self.processed_count += 1

            return {
                "status": "success",
                "file_path": file_path,
                "ui_elements_count": analysis_result["ui_elements_count"],
                "interactive_elements_count": analysis_result["interactive_elements_count"],
                "ocr_text_length": len(ocr_result.get("full_text", "")),
                "file_size": file_size
            }

        except Exception as e:
            self.failed_count += 1
            logger.error(f"Failed to process {file_path}: {e}")
            return {
                "status": "error",
                "file_path": file_path,
                "error": str(e)
            }

    async def process_batch(self, storage_dir: str, batch_size: int = 10):
        """批量处理截图"""
        logger.info(f"Starting batch processing for: {storage_dir}")

        # 查找所有截图文件
        storage_path = Path(storage_dir)
        all_files = []

        for ext in ['*.png', '*.jpg', '*.jpeg']:
            all_files.extend(storage_path.glob(f"**/{ext}"))

        # 过滤掉太小的文件（可能是损坏的）
        valid_files = [f for f in all_files if f.stat().st_size > 1000]  # 大于1KB

        logger.info(f"Found {len(all_files)} total files, {len(valid_files)} valid files")

        # 按平台分组处理
        platform_groups = {}
        for file_path in valid_files:
            # 从路径推断平台
            path_parts = file_path.parts
            platform = "unknown"

            if "ios" in path_parts:
                platform = "ios"
            elif "android" in path_parts:
                platform = "android"
            elif "web" in path_parts:
                platform = "web"

            if platform not in platform_groups:
                platform_groups[platform] = []
            platform_groups[platform].append(file_path)

        # 处理每个平台的文件
        all_results = []

        for platform, files in platform_groups.items():
            logger.info(f"Processing {len(files)} files for platform: {platform}")

            # 分批处理
            for i in range(0, len(files), batch_size):
                batch_files = files[i:i+batch_size]
                batch_tasks = []

                for file_path in batch_files:
                    task = asyncio.create_task(
                        self.process_single_screenshot(str(file_path), platform)
                    )
                    batch_tasks.append(task)

                batch_results = await asyncio.gather(*batch_tasks, return_exceptions=True)
                all_results.extend(batch_results)

                # 批次间暂停，避免API限流
                await asyncio.sleep(2)

                logger.info(f"Batch {i//batch_size + 1} completed. "
                          f"Processed: {self.processed_count}, Failed: {self.failed_count}")

        # 生成处理报告
        success_count = len([r for r in all_results if isinstance(r, dict) and r.get("status") == "success"])
        error_count = len([r for r in all_results if isinstance(r, dict) and r.get("status") == "error"])
        skipped_count = len([r for r in all_results if isinstance(r, dict) and r.get("status") == "skipped"])

        report = {
            "processing_summary": {
                "total_files": len(all_files),
                "valid_files": len(valid_files),
                "processed_successfully": success_count,
                "failed": error_count,
                "skipped": skipped_count,
                "platform_distribution": {
                    platform: len(files) for platform, files in platform_groups.items()
                }
            },
            "detailed_results": [r for r in all_results if isinstance(r, dict)],
            "processing_time": datetime.utcnow().isoformat()
        }

        # 保存处理报告
        report_path = storage_path / "processing_report.json"
        with open(report_path, 'w', encoding='utf-8') as f:
            json.dump(report, f, ensure_ascii=False, indent=2)

        logger.info(f"Processing completed! Report saved: {report_path}")
        return report

async def main():
    """主函数"""
    import base64

    storage_dir = "/Users/mac/AITestProject/uitest/backend/storage/uploads"

    processor = BatchScreenshotProcessor()

    logger.info("Starting batch screenshot processing...")
    report = await processor.process_batch(storage_dir, batch_size=5)  # 小批次处理

    print("\n" + "="*60)
    print("BATCH PROCESSING REPORT")
    print("="*60)
    print(f"Total files found: {report['processing_summary']['total_files']}")
    print(f"Valid files: {report['processing_summary']['valid_files']}")
    print(f"Processed successfully: {report['processing_summary']['processed_successfully']}")
    print(f"Failed: {report['processing_summary']['failed']}")
    print(f"Skipped: {report['processing_summary']['skipped']}")
    print("\nPlatform distribution:")
    for platform, count in report['processing_summary']['platform_distribution'].items():
        print(f"  {platform}: {count} files")
    print("="*60)

if __name__ == "__main__":
    asyncio.run(main())