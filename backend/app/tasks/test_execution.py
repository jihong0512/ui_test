"""
测试执行任务
"""
import os
import subprocess
import tempfile
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, List
from loguru import logger

from app.tasks.celery_app import celery_app
from app.core.database import AsyncSessionLocal
from app.core.config import settings
from app.models.test_task import TestTask, TaskStatus
from app.models.test_case import TestCase
from app.models.test_report import TestReport
from app.models.screenshot import Screenshot
from app.models.project import PlatformEnum
from app.utils.report_generator import report_generator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession


@celery_app.task(bind=True, name="app.tasks.test_execution.execute_test_task")
def execute_test_task(self, task_id: int):
    """
    执行测试任务
    
    Args:
        task_id: 任务ID
    """
    import asyncio
    
    async def run_task(TaskAsyncSessionLocal):
        task = None
        last_cache_sync_progress = -1
        last_cache_sync_time = datetime.utcnow()

        async def _sync_progress(task_obj, force: bool = False):
            """将最新进度写入Redis，带轻量节流，避免前端一直看到0%."""
            nonlocal last_cache_sync_progress, last_cache_sync_time
            now = datetime.utcnow()
            progress_val = getattr(task_obj, "progress", 0) or 0
            if not force:
                if progress_val == last_cache_sync_progress:
                    return
                if progress_val - last_cache_sync_progress < 5 and (now - last_cache_sync_time).total_seconds() < 5:
                    return
            last_cache_sync_progress = progress_val
            last_cache_sync_time = now
            try:
                from app.utils.redis_storage import store_test_task_to_redis

                await store_test_task_to_redis(task_obj)
            except Exception as cache_exc:
                logger.debug(f"Skip cache sync for task {task_id}: {cache_exc}")
        async with TaskAsyncSessionLocal() as db:
            try:
                # 获取任务
                result = await db.execute(select(TestTask).where(TestTask.id == task_id))
                task = result.scalar_one_or_none()
                
                if not task:
                    logger.error(f"Task {task_id} not found")
                    return
                
                # 更新任务状态
                task.status = TaskStatus.RUNNING
                task.started_at = datetime.utcnow()
                task.progress = 0
                
                # 更新任务到 Redis
                from app.utils.redis_storage import store_test_task_to_redis
                await store_test_task_to_redis(task)
                task.execution_log = f"[{datetime.utcnow().isoformat()}] Task started\n"
                await db.commit()
                await _sync_progress(task, force=True)
                
                # 执行前环境检查
                task.execution_log += f"[{datetime.utcnow().isoformat()}] Running pre-execution environment check...\n"
                task.progress = 1
                await db.commit()
                await _sync_progress(task)
                
                from app.services.environment_checker import environment_checker
                env_check_result = await environment_checker.check_environment(
                    platform=task.platform.value,
                    device_id=task.device_id,
                    device_type=task.device_type
                )
                
                # 记录检查结果
                task.execution_log += f"[{datetime.utcnow().isoformat()}] Environment check completed\n"
                for check_name, check_result in env_check_result.get("checks", {}).items():
                    if isinstance(check_result, dict):
                        if check_result.get("skipped"):
                            task.execution_log += f"  - {check_name}: Skipped ({check_result.get('reason')})\n"
                        elif check_name == "dependencies":
                            if check_result.get("all_installed"):
                                task.execution_log += f"  - {check_name}: All packages installed\n"
                            else:
                                task.execution_log += f"  - {check_name}: Missing packages: {', '.join(check_result.get('missing', []))}\n"
                        elif check_name == "tools":
                            if check_result.get("all_available"):
                                task.execution_log += f"  - {check_name}: All tools available\n"
                            else:
                                task.execution_log += f"  - {check_name}: Missing tools: {', '.join(check_result.get('missing', []))}\n"
                        elif check_name == "device":
                            if check_result.get("valid"):
                                task.execution_log += f"  - {check_name}: Device validated\n"
                            else:
                                task.execution_log += f"  - {check_name}: {check_result.get('error')}\n"
                        elif check_name == "network":
                            task.execution_log += f"  - {check_name}: {check_result.get('message')}\n"
                
                # 如果环境检查失败，阻止执行
                if not env_check_result.get("ready"):
                    task.status = TaskStatus.FAILED
                    error_msg = "Environment check failed:\n" + "\n".join(env_check_result.get("errors", []))
                    task.error_message = error_msg
                    task.execution_log += f"[{datetime.utcnow().isoformat()}] Environment check failed, stopping execution\n"
                    task.completed_at = datetime.utcnow()
                    await db.commit()
                    await _sync_progress(task, force=True)
                    return
                
                # 记录警告（但不阻止执行）
                if env_check_result.get("warnings"):
                    task.execution_log += f"[{datetime.utcnow().isoformat()}] Warnings: {', '.join(env_check_result.get('warnings', []))}\n"
                
                task.progress = 2
                await db.commit()
                await _sync_progress(task)
                
                # 检查任务是否被取消或暂停
                await db.refresh(task)
                if task.status in [TaskStatus.CANCELLED, TaskStatus.PAUSED]:
                    logger.info(f"Task {task_id} is cancelled or paused, stopping execution")
                    task.execution_log += f"[{datetime.utcnow().isoformat()}] Task {task.status.value}\n"
                    await db.commit()
                    return
                
                # 获取测试用例
                result = await db.execute(
                    select(TestCase).where(TestCase.id.in_(task.test_case_ids))
                )
                test_cases = result.scalars().all()
                
                if not test_cases:
                    task.status = TaskStatus.FAILED
                    task.error_message = "No test cases found"
                    task.execution_log += f"[{datetime.utcnow().isoformat()}] No test cases found\n"
                    task.completed_at = datetime.utcnow()
                    await db.commit()
                    await _sync_progress(task, force=True)
                    return
                
                task.execution_log += f"[{datetime.utcnow().isoformat()}] Found {len(test_cases)} test cases\n"
                task.progress = 5
                await db.commit()
                await _sync_progress(task)
                
                # 创建临时目录
                with tempfile.TemporaryDirectory() as temp_dir:
                    temp_path = Path(temp_dir)
                    
                    # 写入测试脚本
                    test_files = []
                    for i, test_case in enumerate(test_cases):
                        # 检查是否被暂停或取消
                        await db.refresh(task)
                        if task.status in [TaskStatus.CANCELLED, TaskStatus.PAUSED]:
                            task.execution_log += f"[{datetime.utcnow().isoformat()}] Task {task.status.value} during script preparation\n"
                            await db.commit()
                            return
                        
                        if not test_case.script_content:
                            continue
                        
                        test_file = temp_path / f"test_{test_case.id}.py"
                        test_file.write_text(test_case.script_content)
                        test_files.append(test_file)
                        
                        # 更新进度
                        progress = 10 + (i + 1) * 10 // len(test_cases)
                        task.progress = min(progress, 20)
                        task.execution_log += f"[{datetime.utcnow().isoformat()}] Prepared script for test case {test_case.id}: {test_case.name}\n"
                        await db.commit()
                        await _sync_progress(task)
                    
                    if not test_files:
                        task.status = TaskStatus.FAILED
                        task.error_message = "No valid test scripts found"
                        task.execution_log += f"[{datetime.utcnow().isoformat()}] No valid test scripts found\n"
                        task.completed_at = datetime.utcnow()
                        await db.commit()
                        await _sync_progress(task, force=True)
                        return

                    # 注入一个轻量 conftest，修正生成脚本中误传入的 async_generator（如 agent fixture）导致的 AttributeError
                    conftest_path = temp_path / "conftest.py"
                    autofix_snippet = """
import inspect
import asyncio
import pytest

async def _coerce_async_gen_async(val):
    if inspect.isasyncgen(val):
        try:
            return await val.__anext__()
        except StopAsyncIteration:
            return None
    return val

def _coerce_async_gen_sync(val):
    if inspect.isasyncgen(val):
        try:
            loop = asyncio.get_event_loop()
        except RuntimeError:
            return asyncio.run(val.__anext__())
        if loop.is_running():
            # 已有事件循环在跑，无法同步等待，留给异步fixture处理
            return val
        return loop.run_until_complete(val.__anext__())
    return val

@pytest.fixture(autouse=True)
async def _unwrap_async_generators(request):
    # 预处理 funcargs，解决 async_generator 直接传给测试用例导致 AttributeError
    funcargs = getattr(request.node, "funcargs", {}) or {}
    for name, val in list(funcargs.items()):
        coerced = await _coerce_async_gen_async(val)
        funcargs[name] = coerced
    yield

def pytest_runtest_call(item):
    # 在调用阶段再次兜底处理，确保最终传入测试函数的参数都是可用对象
    funcargs = getattr(item, "funcargs", {}) or {}
    for name, val in list(funcargs.items()):
        # 如果仍是 async_generator，跳过（避免重复 anext() 导致 RuntimeError）
        if inspect.isasyncgen(val):
            continue
        coerced = _coerce_async_gen_sync(val)
        funcargs[name] = coerced
"""
                    if conftest_path.exists():
                        conftest_path.write_text(conftest_path.read_text() + "\n\n" + autofix_snippet)
                    else:
                        conftest_path.write_text(autofix_snippet)
                    
                    # 创建allure结果目录
                    allure_results_dir = temp_path / "allure-results"
                    allure_results_dir.mkdir()

                    # 执行pytest
                    cmd = [
                        "pytest",
                        str(temp_path),
                        f"--alluredir={allure_results_dir}",
                        "-v",
                        "--tb=short"
                    ]

                    # 注意: 设备配置应在测试脚本内部处理，不作为pytest参数传递
                    # midscene框架的测试脚本会自行处理设备连接

                    logger.info(f"Executing command: {' '.join(cmd)}")
                    task.execution_log += f"[{datetime.utcnow().isoformat()}] Executing command: {' '.join(cmd)}\n"
                    task.progress = 25
                    await db.commit()
                    await _sync_progress(task)
                    
                    try:
                        # 使用实时输出处理（支持进度更新和日志记录）
                        # 设置超时时间：默认30分钟，可以通过环境变量配置
                        import os
                        timeout_seconds = int(os.getenv("TEST_EXECUTION_TIMEOUT", "1800"))  # 30分钟默认超时
                        
                        process = subprocess.Popen(
                            cmd,
                            stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT,
                            text=True,
                            bufsize=1,
                            universal_newlines=True
                        )
                        
                        # 实时读取输出（带超时控制）
                        output_lines = []
                        start_time = datetime.utcnow()
                        last_progress_update = start_time
                        
                        import threading
                        import queue
                        output_queue = queue.Queue()
                        read_complete = threading.Event()
                        
                        def read_output():
                            """在单独线程中读取输出"""
                            try:
                                for line in process.stdout:
                                    output_queue.put(line)
                                read_complete.set()
                            except Exception as e:
                                logger.error(f"Error reading process output: {e}")
                                read_complete.set()
                        
                        reader_thread = threading.Thread(target=read_output, daemon=True)
                        reader_thread.start()
                        
                        # 从队列中读取输出，带超时检查
                        while not read_complete.is_set() or not output_queue.empty():
                            # 检查总超时
                            elapsed = (datetime.utcnow() - start_time).total_seconds()
                            if elapsed > timeout_seconds:
                                logger.warning(f"Test execution timeout after {timeout_seconds} seconds")
                                process.terminate()
                                # 等待进程终止
                                try:
                                    process.wait(timeout=5)
                                except subprocess.TimeoutExpired:
                                    process.kill()
                                
                                task.status = TaskStatus.FAILED
                                task.error_message = f"Test execution timeout after {timeout_seconds} seconds"
                                task.execution_log += f"[{datetime.utcnow().isoformat()}] Test execution timeout after {timeout_seconds} seconds\n"
                                task.completed_at = datetime.utcnow()
                                
                                from app.utils.redis_storage import store_test_task_to_redis
                                await store_test_task_to_redis(task)
                                await db.commit()
                                raise subprocess.TimeoutExpired(cmd, timeout_seconds)
                            
                            # 检查任务状态
                            current_time = datetime.utcnow()
                            if (current_time - last_progress_update).total_seconds() > 5:
                                await db.refresh(task)
                                last_progress_update = current_time
                                
                                if task.status in [TaskStatus.CANCELLED, TaskStatus.PAUSED]:
                                    process.terminate()
                                    try:
                                        process.wait(timeout=5)
                                    except subprocess.TimeoutExpired:
                                        process.kill()
                                    task.execution_log += f"[{datetime.utcnow().isoformat()}] Task {task.status.value}, terminating process\n"
                                    await db.commit()
                                    return
                            
                            # 尝试从队列获取输出（非阻塞）
                            try:
                                line = output_queue.get(timeout=1.0)
                                output_lines.append(line)
                                task.execution_log += line
                                
                                # 每10行更新一次进度（从25%到75%）
                                if len(output_lines) % 10 == 0:
                                    await db.refresh(task)
                                    if task.status in [TaskStatus.CANCELLED, TaskStatus.PAUSED]:
                                        process.terminate()
                                        try:
                                            process.wait(timeout=5)
                                        except subprocess.TimeoutExpired:
                                            process.kill()
                                        task.execution_log += f"[{datetime.utcnow().isoformat()}] Task {task.status.value}, terminating process\n"
                                        await db.commit()
                                        return
                                    
                                    # 根据输出行数估算进度（25% - 75%）
                                    estimated_progress = min(25 + (len(output_lines) * 50 // max(len(test_cases) * 20, 1)), 75)
                                    task.progress = estimated_progress
                                    await db.commit()
                                    await _sync_progress(task)
                            except queue.Empty:
                                # 队列为空，继续等待
                                continue
                        
                        # 等待进程完成
                        process.wait()
                        result = type('obj', (object,), {
                            'returncode': process.returncode,
                            'stdout': ''.join(output_lines),
                            'stderr': ''
                        })()
                        
                        logger.info(f"Test execution output: {result.stdout}")
                        if result.stderr:
                            logger.warning(f"Test execution errors: {result.stderr}")
                            task.execution_log += f"\n--- STDERR ---\n{result.stderr}\n"
                        
                        # 生成allure报告
                        allure_report_dir = Path("./test_reports") / f"task_{task_id}"
                        allure_report_dir.mkdir(parents=True, exist_ok=True)
                        
                        try:
                            allure_generate_result = subprocess.run(
                                [
                                    "allure",
                                    "generate",
                                    str(allure_results_dir),
                                    "-o",
                                    str(allure_report_dir),
                                    "--clean"
                                ],
                                capture_output=True,
                                text=True,
                                timeout=60
                            )
                            
                            if allure_generate_result.returncode != 0:
                                task.execution_log += f"[{datetime.utcnow().isoformat()}] WARNING: Allure report generation failed with return code {allure_generate_result.returncode}\n"
                                task.execution_log += f"Allure stdout: {allure_generate_result.stdout}\n"
                                task.execution_log += f"Allure stderr: {allure_generate_result.stderr}\n"
                                logger.warning(f"Allure report generation failed: {allure_generate_result.stderr}")
                            else:
                                task.execution_log += f"[{datetime.utcnow().isoformat()}] Allure report generated successfully to {allure_report_dir}\n"
                        except subprocess.TimeoutExpired:
                            task.execution_log += f"[{datetime.utcnow().isoformat()}] ERROR: Allure report generation timeout\n"
                            logger.error("Allure report generation timeout")
                        except FileNotFoundError:
                            task.execution_log += f"[{datetime.utcnow().isoformat()}] ERROR: Allure command not found. Please install allure.\n"
                            logger.error("Allure command not found")
                        except Exception as e:
                            task.execution_log += f"[{datetime.utcnow().isoformat()}] ERROR: Failed to generate allure report: {str(e)}\n"
                            logger.error(f"Failed to generate allure report: {e}")
                        
                        # 解析测试结果
                        task.progress = 80
                        task.execution_log += f"[{datetime.utcnow().isoformat()}] Parsing test results...\n"
                        
                        # 检查allure结果目录
                        if not allure_results_dir.exists():
                            task.execution_log += f"[{datetime.utcnow().isoformat()}] WARNING: Allure results directory does not exist: {allure_results_dir}\n"
                        else:
                            result_files = list(allure_results_dir.glob("*-result.json"))
                            task.execution_log += f"[{datetime.utcnow().isoformat()}] Found {len(result_files)} result files in {allure_results_dir}\n"
                            if len(result_files) == 0:
                                all_files = list(allure_results_dir.glob("*"))
                                task.execution_log += f"[{datetime.utcnow().isoformat()}] WARNING: No result files found. Files in directory: {[f.name for f in all_files]}\n"
                        
                        await db.commit()
                        await _sync_progress(task)
                        
                        test_result = parse_allure_results(allure_results_dir)
                        
                        # 如果allure结果为空，尝试从pytest输出解析
                        if test_result.get("total", 0) == 0 and result.stdout:
                            pytest_result = parse_pytest_output(result.stdout, test_cases)
                            if pytest_result.get("total", 0) > 0:
                                task.execution_log += f"[{datetime.utcnow().isoformat()}] Parsed test results from pytest output (allure results not available)\n"
                                test_result = pytest_result
                        
                        # 记录警告和错误
                        if test_result.get("warning"):
                            task.execution_log += f"[{datetime.utcnow().isoformat()}] WARNING: {test_result.get('warning')}\n"
                        if test_result.get("errors"):
                            for error in test_result.get("errors", []):
                                task.execution_log += f"[{datetime.utcnow().isoformat()}] ERROR: {error}\n"
                        
                        # 获取测试用例详情（从allure结果中解析）
                        test_cases_detail = parse_test_case_details(allure_results_dir, test_cases)
                        task.execution_log += f"[{datetime.utcnow().isoformat()}] Parsed {len(test_cases_detail)} test cases from allure results\n"
                        
                        # 如果allure详情为空，从pytest输出解析
                        if not test_cases_detail and result.stdout:
                            test_cases_detail = parse_pytest_output_details(result.stdout, test_cases)
                            task.execution_log += f"[{datetime.utcnow().isoformat()}] Parsed {len(test_cases_detail)} test cases from pytest output\n"
                        
                        # 如果还是没有详情，至少创建基本的测试用例信息（从数据库中的测试用例）
                        if not test_cases_detail and test_cases:
                            task.execution_log += f"[{datetime.utcnow().isoformat()}] Creating basic test case info from database (no execution results found)\n"
                            test_cases_detail = []
                            for tc in test_cases:
                                test_cases_detail.append({
                                    "id": tc.id,
                                    "name": tc.name,
                                    "status": "unknown",
                                    "duration": 0,
                                    "error": "测试执行结果未找到，请查看执行日志",
                                    "error_trace": "",
                                    "attachments": []
                                })
                        
                        task.progress = 85
                        task.execution_log += f"[{datetime.utcnow().isoformat()}] Test results: {test_result.get('passed', 0)} passed, {test_result.get('failed', 0)} failed, {test_result.get('skipped', 0)} skipped, total: {test_result.get('total', 0)}, test_cases_detail: {len(test_cases_detail)}\n"
                        
                        # 如果没有测试结果，记录更详细的错误信息
                        if test_result.get("total", 0) == 0:
                            task.execution_log += f"[{datetime.utcnow().isoformat()}] ERROR: No test results found. This may indicate:\n"
                            task.execution_log += f"  1. Tests were not executed (check pytest output above)\n"
                            task.execution_log += f"  2. Allure plugin not configured correctly\n"
                            task.execution_log += f"  3. Test scripts have errors preventing execution\n"
                            task.execution_log += f"  4. Allure results directory: {allure_results_dir}\n"
                        
                        await db.commit()
                        await _sync_progress(task)
                        
                        # 生成自定义HTML报告
                        # 如果统计为0但测试用例详情不为空，更新统计
                        if test_result.get("total", 0) == 0 and test_cases_detail:
                            passed_count = sum(1 for tc in test_cases_detail if tc.get("status") == "passed")
                            failed_count = sum(1 for tc in test_cases_detail if tc.get("status") == "failed")
                            skipped_count = sum(1 for tc in test_cases_detail if tc.get("status") == "skipped")
                            total_count = len(test_cases_detail)
                            if total_count > 0:
                                test_result["total"] = total_count
                                test_result["passed"] = passed_count
                                test_result["failed"] = failed_count
                                test_result["skipped"] = skipped_count
                                task.execution_log += f"[{datetime.utcnow().isoformat()}] Updated statistics from test cases detail: total={total_count}, passed={passed_count}, failed={failed_count}, skipped={skipped_count}\n"
                        
                        report_data = {
                            "total": test_result.get("total", 0),
                            "passed": test_result.get("passed", 0),
                            "failed": test_result.get("failed", 0),
                            "skipped": test_result.get("skipped", 0),
                            "duration": test_result.get("duration", 0),
                            "test_cases": test_cases_detail,
                            "task_id": task_id,
                            "task_name": task.name,
                            "execution_log": task.execution_log,
                            "errors": test_result.get("errors", []),
                            "warning": test_result.get("warning", "")
                        }
                        
                        # 记录报告数据摘要
                        task.execution_log += f"[{datetime.utcnow().isoformat()}] Report data summary: total={report_data['total']}, passed={report_data['passed']}, failed={report_data['failed']}, skipped={report_data['skipped']}, test_cases={len(report_data['test_cases'])}\n"
                        
                        task.progress = 90
                        task.execution_log += f"[{datetime.utcnow().isoformat()}] Generating HTML report...\n"
                        await db.commit()
                        await _sync_progress(task)
                        
                        # 生成并保存报告到MinIO
                        report_object_name = await report_generator.generate_and_save_report(
                            test_results=report_data,
                            task_id=task_id,
                            task_name=task.name,
                            enable_gpt_analysis=True
                        )
                        
                        # 创建测试报告记录
                        report = TestReport(
                            task_id=task_id,
                            report_type="custom_html",
                            report_path=report_object_name,  # MinIO对象路径
                            summary=test_result,
                            total_tests=test_result.get("total", 0),
                            passed_tests=test_result.get("passed", 0),
                            failed_tests=test_result.get("failed", 0),
                            skipped_tests=test_result.get("skipped", 0),
                            duration=test_result.get("duration", 0)
                        )
                        
                        db.add(report)
                        await db.flush()  # 获取 report.id
                        
                        # 存储测试报告到 Redis
                        from app.utils.redis_storage import store_test_report_to_redis
                        await store_test_report_to_redis(report)
                        
                        # 更新任务状态
                        task.status = TaskStatus.COMPLETED
                        task.progress = 100
                        task.result = test_result
                        task.execution_log += f"[{datetime.utcnow().isoformat()}] Task completed successfully\n"
                        task.completed_at = datetime.utcnow()
                        
                        # 更新任务到 Redis
                        from app.utils.redis_storage import store_test_task_to_redis
                        await store_test_task_to_redis(task)
                        await _sync_progress(task, force=True)
                        
                    except subprocess.TimeoutExpired:
                        task.status = TaskStatus.FAILED
                        task.error_message = "Test execution timeout"
                        task.execution_log += f"[{datetime.utcnow().isoformat()}] Test execution timeout\n"
                        task.completed_at = datetime.utcnow()
                        
                        # 更新任务到 Redis
                        from app.utils.redis_storage import store_test_task_to_redis
                        await store_test_task_to_redis(task)
                        await _sync_progress(task, force=True)
                    
                    except Exception as e:
                        logger.error(f"Error executing tests: {e}")
                        task.status = TaskStatus.FAILED
                        task.error_message = str(e)
                        task.execution_log += f"[{datetime.utcnow().isoformat()}] Error: {str(e)}\n"
                        task.completed_at = datetime.utcnow()
                        
                        # 更新任务到 Redis
                        from app.utils.redis_storage import store_test_task_to_redis
                        await store_test_task_to_redis(task)
                        await _sync_progress(task, force=True)
                
                await db.commit()
                
            except Exception as e:
                logger.error("Error in test execution task", exc_info=True)
                if task:
                    try:
                        task.status = TaskStatus.FAILED
                        task.error_message = str(e)
                        task.completed_at = datetime.utcnow()
                        await db.commit()
                    except Exception as commit_error:
                        logger.error(f"Error committing task failure: {commit_error}", exc_info=True)
    
    # 运行异步任务
    # 在 Celery worker 中，需要创建新的事件循环
    # 为每个任务创建独立的数据库引擎，避免全局引擎的事件循环冲突
    loop = None
    task_engine = None
    
    try:
        # 检查是否已有正在运行的事件循环
        try:
            asyncio.get_running_loop()
            logger.error("Event loop is already running in Celery worker, this should not happen")
            return
        except RuntimeError:
            # 没有正在运行的循环，这是正常情况
            pass
        
        # 清除任何已设置但未运行的事件循环
        try:
            loop = asyncio.get_event_loop()
            if loop and not loop.is_closed() and not loop.is_running():
                loop.close()
        except RuntimeError:
            pass
        
        # 清除事件循环引用
        try:
            asyncio.set_event_loop(None)
        except Exception:
            pass
        
        # 创建新的事件循环
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        # 创建任务专用的数据库引擎，绑定到当前事件循环
        task_engine = create_async_engine(
            settings.DATABASE_URL,
            echo=settings.DEBUG,
            pool_pre_ping=True,
            pool_size=5,  # 任务中使用较小的连接池
            max_overflow=10,
        )
        
        # 创建任务专用的会话工厂
        TaskAsyncSessionLocal = async_sessionmaker(
            task_engine,
            class_=AsyncSession,
            expire_on_commit=False,
            autocommit=False,
            autoflush=False,
        )
        
        # 运行异步任务
        loop.run_until_complete(run_task(TaskAsyncSessionLocal))
        
    except Exception as e:
        logger.error(f"Error in test execution task: {e}", exc_info=True)
        import traceback
        logger.error(f"Traceback: {traceback.format_exc()}")
    finally:
        # 清理资源：先关闭数据库引擎，再关闭事件循环
        if task_engine and loop and not loop.is_closed():
            try:
                # 等待所有连接关闭
                loop.run_until_complete(task_engine.dispose())
            except Exception as e:
                logger.error(f"Error disposing task engine: {e}")
        
        if loop and not loop.is_closed():
            try:
                loop.close()
            except Exception as e:
                logger.error(f"Error closing event loop: {e}")


def parse_test_case_details(results_dir: Path, test_cases: List) -> List[Dict[str, Any]]:
    """
    解析测试用例详情（包括失败用例的错误信息和截图）
    
    Args:
        results_dir: Allure结果目录
        test_cases: 测试用例列表
        
    Returns:
        测试用例详情列表
    """
    import json
    
    test_cases_detail = []
    test_case_map = {tc.id: tc for tc in test_cases}
    
    def _collect_attachments_from_node(node: Dict[str, Any], seen_sources: set, attachments: List[Dict[str, Any]]):
        """
        递归收集节点中的附件信息（包括嵌套步骤）
        """
        if not node:
            return
        
        for attachment in node.get("attachments", []):
            source = attachment.get("source", "")
            if source and source in seen_sources:
                continue
            if source:
                seen_sources.add(source)
            attachments.append({
                "name": attachment.get("name", ""),
                "source": source,
                "type": attachment.get("type", "")
            })
        
        for step in node.get("steps", []):
            _collect_attachments_from_node(step, seen_sources, attachments)

    try:
        # 读取所有result文件
        for result_file in results_dir.glob("*-result.json"):
            with open(result_file, "r") as f:
                data = json.load(f)
                
                # 提取测试用例信息
                test_name = data.get("name", "")
                status = data.get("status", "unknown")
                duration = (data.get("stop", 0) - data.get("start", 0)) / 1000.0 if data.get("stop") and data.get("start") else 0
                
                test_stage = data.get("testStage", {})
                
                # 提取错误信息
                error_message = ""
                error_trace = ""
                if status == "failed":
                    steps = test_stage.get("steps", [])
                    for step in steps:
                        if step.get("status") == "failed":
                            error_message = step.get("statusMessage", "") or step.get("statusDetails", {}).get("message", "")
                            error_trace = step.get("statusTrace", "") or step.get("statusDetails", {}).get("trace", "")
                            if error_message or error_trace:
                                break
                    
                    status_details = data.get("statusDetails", {})
                    if not error_message:
                        error_message = (
                            status_details.get("message")
                            or test_stage.get("statusMessage", "")
                        )
                    if not error_trace:
                        error_trace = (
                            status_details.get("trace")
                            or status_details.get("stacktrace")
                            or test_stage.get("statusTrace", "")
                        )
                
                # 提取附件（截图等），包括嵌套步骤与阶段
                attachments: List[Dict[str, Any]] = []
                seen_sources: set = set()
                
                _collect_attachments_from_node({"attachments": data.get("attachments", [])}, seen_sources, attachments)
                _collect_attachments_from_node(test_stage, seen_sources, attachments)
                
                for stage in data.get("beforeStages", []):
                    _collect_attachments_from_node(stage, seen_sources, attachments)
                for stage in data.get("afterStages", []):
                    _collect_attachments_from_node(stage, seen_sources, attachments)
                
                # 尝试匹配测试用例ID（从文件名或测试名称中提取）
                test_case_id = None
                for tc_id, tc in test_case_map.items():
                    if str(tc_id) in result_file.name or tc.name in test_name:
                        test_case_id = tc_id
                        break
                
                test_cases_detail.append({
                    "id": test_case_id,
                    "name": test_name,
                    "status": status,
                    "duration": duration,
                    "error": error_message,
                    "error_trace": error_trace,
                    "attachments": attachments
                })
    except Exception as e:
        logger.error(f"Error parsing test case details: {e}")
    
    return test_cases_detail


def parse_allure_results(results_dir: Path) -> Dict[str, Any]:
    """
    解析Allure测试结果
    
    Args:
        results_dir: Allure结果目录
        
    Returns:
        测试结果统计
    """
    import json
    
    total = 0
    passed = 0
    failed = 0
    skipped = 0
    duration = 0.0
    errors = []
    
    try:
        # 检查目录是否存在
        if not results_dir.exists():
            logger.warning(f"Allure results directory does not exist: {results_dir}")
            errors.append(f"Allure结果目录不存在: {results_dir}")
            return {
                "total": 0,
                "passed": 0,
                "failed": 0,
                "skipped": 0,
                "duration": 0.0,
                "errors": errors,
                "warning": "未找到Allure结果目录，可能测试未执行或执行失败"
            }
        
        # 查找所有result文件
        result_files = list(results_dir.glob("*-result.json"))
        
        if not result_files:
            # 检查是否有其他文件
            all_files = list(results_dir.glob("*"))
            logger.warning(f"No allure result files found in {results_dir}. Files present: {[f.name for f in all_files]}")
            errors.append(f"未找到Allure结果文件。目录中的文件: {[f.name for f in all_files]}")
            errors.append("可能的原因：1) pytest未执行测试 2) allure插件未正确配置 3) 测试脚本有错误")
            
            return {
                "total": 0,
                "passed": 0,
                "failed": 0,
                "skipped": 0,
                "duration": 0.0,
                "errors": errors,
                "warning": "未找到测试结果文件，请检查测试执行日志"
            }
        
        # 读取所有result文件
        for result_file in result_files:
            try:
                with open(result_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    
                    total += 1
                    status = data.get("status", "unknown")
                    
                    if status == "passed":
                        passed += 1
                    elif status == "failed":
                        failed += 1
                    elif status == "skipped":
                        skipped += 1
                    
                    # 累加执行时间
                    stop = data.get("stop", 0)
                    start = data.get("start", 0)
                    if stop and start:
                        duration += (stop - start) / 1000.0  # 转换为秒
            except json.JSONDecodeError as e:
                logger.error(f"Error parsing JSON file {result_file}: {e}")
                errors.append(f"解析结果文件失败 {result_file.name}: {str(e)}")
            except Exception as e:
                logger.error(f"Error reading result file {result_file}: {e}")
                errors.append(f"读取结果文件失败 {result_file.name}: {str(e)}")
    
    except Exception as e:
        logger.error(f"Error parsing allure results: {e}")
        errors.append(f"解析Allure结果时发生错误: {str(e)}")
    
    result = {
        "total": total,
        "passed": passed,
        "failed": failed,
        "skipped": skipped,
        "duration": duration
    }
    
    if errors:
        result["errors"] = errors
        result["warning"] = "解析测试结果时遇到一些问题，请查看错误信息"
    
    return result


def parse_pytest_output(pytest_output: str, test_cases: List) -> Dict[str, Any]:
    """
    从pytest输出解析测试结果（当allure结果不可用时）
    
    Args:
        pytest_output: pytest标准输出
        test_cases: 测试用例列表
        
    Returns:
        测试结果统计
    """
    import re
    
    total = 0
    passed = 0
    failed = 0
    skipped = 0
    duration = 0.0
    
    try:
        # 解析pytest输出中的统计信息
        # 例如: "3 passed, 1 failed, 2 skipped in 12.34s"
        summary_pattern = r'(\d+)\s+(passed|failed|skipped|error)'
        matches = re.findall(summary_pattern, pytest_output, re.IGNORECASE)
        
        for count, status in matches:
            count = int(count)
            total += count
            if 'passed' in status.lower():
                passed += count
            elif 'failed' in status.lower() or 'error' in status.lower():
                failed += count
            elif 'skipped' in status.lower():
                skipped += count
        
        # 解析执行时间
        time_pattern = r'in\s+([\d.]+)\s*(s|seconds?)'
        time_match = re.search(time_pattern, pytest_output, re.IGNORECASE)
        if time_match:
            duration = float(time_match.group(1))
        
        # 如果没有从summary解析到，尝试从测试用例数量推断
        if total == 0 and test_cases:
            # 查找每个测试用例的执行结果
            for test_case in test_cases:
                test_name = test_case.name
                # 查找测试用例在输出中的状态
                if re.search(rf'{re.escape(test_name)}.*PASSED', pytest_output, re.IGNORECASE):
                    passed += 1
                    total += 1
                elif re.search(rf'{re.escape(test_name)}.*FAILED', pytest_output, re.IGNORECASE):
                    failed += 1
                    total += 1
                elif re.search(rf'{re.escape(test_name)}.*SKIPPED', pytest_output, re.IGNORECASE):
                    skipped += 1
                    total += 1
        
    except Exception as e:
        logger.error(f"Error parsing pytest output: {e}")
    
    return {
        "total": total,
        "passed": passed,
        "failed": failed,
        "skipped": skipped,
        "duration": duration,
        "source": "pytest_output"
    }


def parse_pytest_output_details(pytest_output: str, test_cases: List) -> List[Dict[str, Any]]:
    """
    从pytest输出解析测试用例详情（包括失败原因）
    
    Args:
        pytest_output: pytest标准输出
        test_cases: 测试用例列表
        
    Returns:
        测试用例详情列表
    """
    import re
    
    test_cases_detail = []
    
    try:
        for test_case in test_cases:
            test_name = test_case.name
            case_detail = {
                "id": test_case.id,
                "name": test_name,
                "status": "unknown",
                "duration": 0,
                "error": "",
                "error_trace": "",
                "attachments": []
            }
            
            # 查找测试用例的执行状态
            test_pattern = rf'{re.escape(test_name)}.*?'
            
            # 查找PASSED
            if re.search(rf'{test_pattern}PASSED', pytest_output, re.IGNORECASE | re.DOTALL):
                case_detail["status"] = "passed"
            # 查找FAILED
            elif re.search(rf'{test_pattern}FAILED', pytest_output, re.IGNORECASE | re.DOTALL):
                case_detail["status"] = "failed"
                # 提取失败原因 - 查找FAILED后面的错误信息
                failed_section = re.search(
                    rf'{re.escape(test_name)}.*?FAILED(.*?)(?=\n\w+.*?PASSED|\n\w+.*?FAILED|\n\w+.*?SKIPPED|===)',
                    pytest_output,
                    re.IGNORECASE | re.DOTALL
                )
                if failed_section:
                    error_text = failed_section.group(1).strip()
                    # 提取错误消息
                    error_lines = [line.strip() for line in error_text.split('\n') if line.strip() and not line.strip().startswith('=')]
                    if error_lines:
                        case_detail["error"] = error_lines[0]
                        if len(error_lines) > 1:
                            case_detail["error_trace"] = '\n'.join(error_lines[1:10])  # 限制行数
            # 查找SKIPPED
            elif re.search(rf'{test_pattern}SKIPPED', pytest_output, re.IGNORECASE | re.DOTALL):
                case_detail["status"] = "skipped"
            
            # 提取执行时间
            time_match = re.search(
                rf'{test_pattern}\[([\d.]+)s\]',
                pytest_output,
                re.IGNORECASE
            )
            if time_match:
                case_detail["duration"] = float(time_match.group(1))
            
            # 如果状态不是unknown，添加到列表
            if case_detail["status"] != "unknown":
                test_cases_detail.append(case_detail)
    
    except Exception as e:
        logger.error(f"Error parsing pytest output details: {e}")
    
    return test_cases_detail
