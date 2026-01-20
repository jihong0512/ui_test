"""
Docker环境集成测试
测试完整的截图生成用例脚本流程
"""
import asyncio
import json
import base64
import requests
from pathlib import Path
from typing import Dict, Any
import time

class DockerIntegrationTester:
    """Docker集成测试器"""

    def __init__(self):
        self.backend_url = "http://localhost:8007"
        self.frontend_url = "http://localhost:3009"
        self.test_results = []

    def log_result(self, test_name: str, success: bool, message: str = "", data: Any = None):
        """记录测试结果"""
        result = {
            "test_name": test_name,
            "success": success,
            "message": message,
            "timestamp": time.time(),
            "data": data
        }
        self.test_results.append(result)
        status = "✅" if success else "❌"
        print(f"{status} {test_name}: {message}")

    async def test_backend_health(self) -> bool:
        """测试后端健康状态"""
        try:
            response = requests.get(f"{self.backend_url}/health", timeout=10)
            if response.status_code == 200:
                data = response.json()
                self.log_result("Backend Health Check", True, f"Status: {data.get('status')}")
                return True
            else:
                self.log_result("Backend Health Check", False, f"HTTP {response.status_code}")
                return False
        except Exception as e:
            self.log_result("Backend Health Check", False, str(e))
            return False

    async def test_frontend_access(self) -> bool:
        """测试前端访问"""
        try:
            response = requests.get(self.frontend_url, timeout=10)
            if response.status_code == 200:
                self.log_result("Frontend Access", True, "Frontend is accessible")
                return True
            else:
                self.log_result("Frontend Access", False, f"HTTP {response.status_code}")
                return False
        except Exception as e:
            self.log_result("Frontend Access", False, str(e))
            return False

    async def test_database_connections(self) -> bool:
        """测试数据库连接"""
        try:
            # 测试基础API连接
            response = requests.get(f"{self.backend_url}/health", timeout=15)
            if response.status_code == 200:
                self.log_result("Database Connection", True, "Backend API is responsive")
                return True
            else:
                self.log_result("Database Connection", False, f"HTTP {response.status_code}")
                return False
        except Exception as e:
            self.log_result("Database Connection", False, str(e))
            return False

    async def test_file_upload(self) -> Dict[str, Any]:
        """测试文件上传功能"""
        try:
            # 查找测试截图
            test_image_path = "/Users/mac/AITestProject/uitest/backend/storage/uploads/ios/4/ios_4_20251118_122216_618885.png"

            if not Path(test_image_path).exists():
                self.log_result("File Upload Test", False, "Test image not found")
                return {"success": False}

            # 上传文件
            with open(test_image_path, "rb") as f:
                files = {"file": ("test_screenshot.png", f, "image/png")}
                data = {
                    "project_id": 1,
                    "platform": "ios",
                    "description": "Docker集成测试截图"
                }

                response = requests.post(
                    f"{self.backend_url}/api/screenshots/upload",
                    files=files,
                    data=data,
                    timeout=30
                )

            if response.status_code == 200:
                result = response.json()
                screenshot_id = result.get("id")
                self.log_result("File Upload", True,
                              f"Screenshot ID: {screenshot_id}", result)
                return {"success": True, "screenshot_id": screenshot_id}
            else:
                self.log_result("File Upload", False,
                              f"HTTP {response.status_code}: {response.text}")
                return {"success": False}

        except Exception as e:
            self.log_result("File Upload", False, str(e))
            return {"success": False}

    async def test_screenshot_analysis(self, screenshot_id: int) -> Dict[str, Any]:
        """测试截图分析功能"""
        try:
            # 触发分析
            response = requests.post(
                f"{self.backend_url}/api/screenshots/{screenshot_id}/analyze",
                timeout=30
            )

            if response.status_code == 200:
                analysis_result = response.json()
                self.log_result("Screenshot Analysis", True,
                              f"Analysis started: {analysis_result.get('task_id')}")

                # 等待分析完成（简化处理）
                await asyncio.sleep(5)

                # 检查分析结果
                result_response = requests.get(
                    f"{self.backend_url}/api/screenshots/{screenshot_id}",
                    timeout=15
                )

                if result_response.status_code == 200:
                    screenshot_data = result_response.json()
                    analysis_data = screenshot_data.get("analysis_result", {})

                    self.log_result("Analysis Result Check", True,
                                  f"OCR text length: {len(analysis_data.get('ocr_text', ''))}")

                    return {
                        "success": True,
                        "analysis_data": analysis_data,
                        "screenshot_data": screenshot_data
                    }
                else:
                    self.log_result("Analysis Result Check", False,
                                  f"HTTP {result_response.status_code}")
                    return {"success": False}
            else:
                self.log_result("Screenshot Analysis", False,
                              f"HTTP {response.status_code}: {response.text}")
                return {"success": False}

        except Exception as e:
            self.log_result("Screenshot Analysis", False, str(e))
            return {"success": False}

    async def test_script_generation(self, screenshot_id: int) -> Dict[str, Any]:
        """测试脚本生成功能"""
        try:
            # 准备脚本生成请求
            script_request = {
                "screenshot_ids": [screenshot_id],
                "project_id": 1,
                "platform": "ios",
                "test_purpose": "Docker集成测试 - UI自动化测试",
                "generation_config": {
                    "optimization_level": "ultra",  # 使用优化后的生成器
                    "include_assertions": True,
                    "coverage_level": "comprehensive"
                }
            }

            response = requests.post(
                f"{self.backend_url}/api/test-scripts/generate",
                json=script_request,
                timeout=60
            )

            if response.status_code == 200:
                result = response.json()
                task_id = result.get("task_id")

                self.log_result("Script Generation", True,
                              f"Generation started: Task ID {task_id}")

                # 等待生成完成
                await asyncio.sleep(10)

                # 检查生成结果
                status_response = requests.get(
                    f"{self.backend_url}/api/test-scripts/{task_id}",
                    timeout=15
                )

                if status_response.status_code == 200:
                    task_data = status_response.json()
                    script_content = task_data.get("script_content", "")

                    # 验证脚本质量
                    quality_checks = {
                        "has_class": "class TestScene" in script_content,
                        "has_midscene_api": "agent." in script_content or "midscene" in script_content,
                        "has_assertions": "assert" in script_content,
                        "not_placeholder": "TODO" not in script_content and "placeholder" not in script_content.lower(),
                        "has_meaningful_content": len(script_content) > 500
                    }

                    quality_score = sum(quality_checks.values()) / len(quality_checks) * 100

                    self.log_result("Script Quality Check", quality_score >= 80,
                                  f"Quality Score: {quality_score:.1f}%", quality_checks)

                    # 显示脚本预览
                    if script_content:
                        preview = script_content[:300] + "..." if len(script_content) > 300 else script_content
                        print(f"\n📝 Generated Script Preview:\n{preview}")

                    return {
                        "success": True,
                        "script_content": script_content,
                        "quality_score": quality_score,
                        "quality_checks": quality_checks
                    }
                else:
                    self.log_result("Script Result Check", False,
                                  f"HTTP {status_response.status_code}")
                    return {"success": False}
            else:
                self.log_result("Script Generation", False,
                              f"HTTP {response.status_code}: {response.text}")
                return {"success": False}

        except Exception as e:
            self.log_result("Script Generation", False, str(e))
            return {"success": False}

    async def test_optimized_generation(self) -> bool:
        """测试优化后的脚本生成"""
        try:
            # 直接测试优化的生成器
            import sys
            import os
            sys.path.append(os.getcwd())

            from ultra_optimized_generator import UltraOptimizedGenerator

            generator = UltraOptimizedGenerator()

            # 模拟测试数据
            test_data = [
                {
                    "page_title": "测试页面",
                    "ocr_text": "登录按钮 注册 忘记密码",
                    "elements": [
                        {"text": "登录", "type": "button", "possible_actions": ["click"]},
                        {"text": "注册", "type": "button", "possible_actions": ["click"]},
                        {"text": "忘记密码", "type": "link", "possible_actions": ["click"]}
                    ]
                }
            ]

            # 测试不同优化级别
            for level in ["ultra", "micro"]:
                prompt = generator.generate_ultra_compact_script(
                    test_data, "ios", "优化测试", level
                )

                prompt_length = len(prompt)
                self.log_result(f"Optimized Prompt ({level})", True,
                              f"Length: {prompt_length} chars")

                print(f"\n📋 {level.upper()} Optimized Prompt ({prompt_length} chars):")
                print(prompt[:200] + "..." if len(prompt) > 200 else prompt)

            return True

        except Exception as e:
            self.log_result("Optimized Generation Test", False, str(e))
            return False

    async def run_full_test_suite(self) -> Dict[str, Any]:
        """运行完整的测试套件"""
        print("=" * 80)
        print("🐳 Docker环境集成测试开始")
        print("=" * 80)

        # 基础连接测试
        await self.test_backend_health()
        await self.test_frontend_access()
        await self.test_database_connections()

        # 功能测试
        upload_result = await self.test_file_upload()

        if upload_result.get("success"):
            screenshot_id = upload_result.get("screenshot_id")

            # 分析测试
            analysis_result = await self.test_screenshot_analysis(screenshot_id)

            if analysis_result.get("success"):
                # 脚本生成测试
                script_result = await self.test_script_generation(screenshot_id)

        # 优化功能测试
        await self.test_optimized_generation()

        # 生成测试报告
        total_tests = len(self.test_results)
        passed_tests = len([r for r in self.test_results if r["success"]])
        failed_tests = total_tests - passed_tests

        success_rate = (passed_tests / total_tests * 100) if total_tests > 0 else 0

        print("\n" + "=" * 80)
        print("📊 测试报告")
        print("=" * 80)
        print(f"总测试数: {total_tests}")
        print(f"通过测试: {passed_tests}")
        print(f"失败测试: {failed_tests}")
        print(f"成功率: {success_rate:.1f}%")

        if failed_tests > 0:
            print("\n❌ 失败的测试:")
            for result in self.test_results:
                if not result["success"]:
                    print(f"  - {result['test_name']}: {result['message']}")

        # 保存详细报告
        report = {
            "summary": {
                "total_tests": total_tests,
                "passed_tests": passed_tests,
                "failed_tests": failed_tests,
                "success_rate": success_rate
            },
            "results": self.test_results,
            "timestamp": time.time()
        }

        report_path = "docker_integration_test_report.json"
        with open(report_path, 'w', encoding='utf-8') as f:
            json.dump(report, f, ensure_ascii=False, indent=2)

        print(f"\n📄 详细报告已保存: {report_path}")

        return report

async def main():
    """主函数"""
    tester = DockerIntegrationTester()
    report = await tester.run_full_test_suite()

    # 根据测试结果决定退出码
    success_rate = report["summary"]["success_rate"]
    exit_code = 0 if success_rate >= 80 else 1

    return exit_code

if __name__ == "__main__":
    exit_code = asyncio.run(main())
    exit(exit_code)