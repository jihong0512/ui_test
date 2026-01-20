"""
报告对比和历史追踪服务
支持对比不同版本的测试结果，查看历史趋势
"""
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta
from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession
from loguru import logger

from app.models.test_report import TestReport
from app.models.test_task import TestTask, TaskStatus


class ReportComparator:
    """报告对比器"""
    
    async def compare_reports(
        self,
        report_id_1: int,
        report_id_2: int,
        db: AsyncSession
    ) -> Dict[str, Any]:
        """
        对比两个测试报告
        
        Args:
            report_id_1: 第一个报告ID
            report_id_2: 第二个报告ID
            db: 数据库会话
            
        Returns:
            对比结果
        """
        # 获取两个报告
        result1 = await db.execute(
            select(TestReport).where(TestReport.id == report_id_1)
        )
        report1 = result1.scalar_one_or_none()
        
        result2 = await db.execute(
            select(TestReport).where(TestReport.id == report_id_2)
        )
        report2 = result2.scalar_one_or_none()
        
        if not report1 or not report2:
            return {
                "error": "One or both reports not found",
                "report1_found": report1 is not None,
                "report2_found": report2 is not None
            }
        
        # 获取任务信息
        task1_result = await db.execute(
            select(TestTask).where(TestTask.id == report1.task_id)
        )
        task1 = task1_result.scalar_one_or_none()
        
        task2_result = await db.execute(
            select(TestTask).where(TestTask.id == report2.task_id)
        )
        task2 = task2_result.scalar_one_or_none()
        
        # 计算通过率
        pass_rate_1 = (report1.passed_tests / report1.total_tests * 100) if report1.total_tests > 0 else 0
        pass_rate_2 = (report2.passed_tests / report2.total_tests * 100) if report2.total_tests > 0 else 0
        
        # 对比统计
        comparison = {
            "report1": {
                "id": report1.id,
                "task_id": report1.task_id,
                "task_name": task1.name if task1 else "Unknown",
                "created_at": report1.created_at.isoformat() if report1.created_at else None,
                "total_tests": report1.total_tests,
                "passed_tests": report1.passed_tests,
                "failed_tests": report1.failed_tests,
                "skipped_tests": report1.skipped_tests,
                "pass_rate": pass_rate_1,
                "duration": report1.duration
            },
            "report2": {
                "id": report2.id,
                "task_id": report2.task_id,
                "task_name": task2.name if task2 else "Unknown",
                "created_at": report2.created_at.isoformat() if report2.created_at else None,
                "total_tests": report2.total_tests,
                "passed_tests": report2.passed_tests,
                "failed_tests": report2.failed_tests,
                "skipped_tests": report2.skipped_tests,
                "pass_rate": pass_rate_2,
                "duration": report2.duration
            },
            "differences": {
                "total_tests_change": report2.total_tests - report1.total_tests,
                "passed_tests_change": report2.passed_tests - report1.passed_tests,
                "failed_tests_change": report2.failed_tests - report1.failed_tests,
                "skipped_tests_change": report2.skipped_tests - report1.skipped_tests,
                "pass_rate_change": pass_rate_2 - pass_rate_1,
                "duration_change": (report2.duration or 0) - (report1.duration or 0)
            },
            "improvements": {
                "new_failures": [],
                "fixed_failures": [],
                "new_tests": [],
                "removed_tests": []
            }
        }
        
        # 对比测试用例详情
        if report1.summary and report2.summary:
            test_cases_1 = {tc.get("name"): tc for tc in report1.summary.get("test_cases", [])}
            test_cases_2 = {tc.get("name"): tc for tc in report2.summary.get("test_cases", [])}
            
            # 找出新增的测试
            new_tests = [name for name in test_cases_2.keys() if name not in test_cases_1]
            comparison["improvements"]["new_tests"] = new_tests
            
            # 找出移除的测试
            removed_tests = [name for name in test_cases_1.keys() if name not in test_cases_2]
            comparison["improvements"]["removed_tests"] = removed_tests
            
            # 找出新失败的测试
            for name, case2 in test_cases_2.items():
                if name in test_cases_1:
                    case1 = test_cases_1[name]
                    if case1.get("status") != "failed" and case2.get("status") == "failed":
                        comparison["improvements"]["new_failures"].append({
                            "name": name,
                            "error": case2.get("error", "")
                        })
            
            # 找出修复的测试
            for name, case1 in test_cases_1.items():
                if name in test_cases_2:
                    case2 = test_cases_2[name]
                    if case1.get("status") == "failed" and case2.get("status") != "failed":
                        comparison["improvements"]["fixed_failures"].append(name)
        
        # 计算性能变化
        if report1.duration and report2.duration:
            performance_change = ((report2.duration - report1.duration) / report1.duration) * 100
            comparison["performance_change_percent"] = performance_change
        
        return comparison
    
    async def get_historical_trends(
        self,
        project_id: int,
        days: int = 30,
        db: AsyncSession = None
    ) -> Dict[str, Any]:
        """
        获取历史趋势数据
        
        Args:
            project_id: 项目ID
            days: 天数
            db: 数据库会话
            
        Returns:
            历史趋势数据
        """
        if not db:
            from app.core.database import AsyncSessionLocal
            async with AsyncSessionLocal() as db:
                return await self._get_historical_trends_internal(project_id, days, db)
        else:
            return await self._get_historical_trends_internal(project_id, days, db)
    
    async def _get_historical_trends_internal(
        self,
        project_id: int,
        days: int,
        db: AsyncSession
    ) -> Dict[str, Any]:
        """内部历史趋势方法"""
        # 计算日期范围
        end_date = datetime.utcnow()
        start_date = end_date - timedelta(days=days)
        
        # 获取项目下的所有任务
        result = await db.execute(
            select(TestTask).where(
                and_(
                    TestTask.project_id == project_id,
                    TestTask.status == TaskStatus.COMPLETED,
                    TestTask.completed_at >= start_date,
                    TestTask.completed_at <= end_date
                )
            ).order_by(TestTask.completed_at)
        )
        tasks = result.scalars().all()
        
        if not tasks:
            return {
                "project_id": project_id,
                "period": f"{days} days",
                "message": "No completed tasks found in this period",
                "trends": []
            }
        
        # 获取报告
        task_ids = [task.id for task in tasks]
        result = await db.execute(
            select(TestReport).where(TestReport.task_id.in_(task_ids))
            .order_by(TestReport.created_at)
        )
        reports = result.scalars().all()
        
        report_map = {r.task_id: r for r in reports}
        
        # 按日期分组
        trends = []
        for task in tasks:
            report = report_map.get(task.id)
            if not report:
                continue
            
            pass_rate = (report.passed_tests / report.total_tests * 100) if report.total_tests > 0 else 0
            
            trends.append({
                "date": task.completed_at.isoformat() if task.completed_at else None,
                "task_id": task.id,
                "task_name": task.name,
                "total_tests": report.total_tests,
                "passed_tests": report.passed_tests,
                "failed_tests": report.failed_tests,
                "skipped_tests": report.skipped_tests,
                "pass_rate": pass_rate,
                "duration": report.duration
            })
        
        return {
            "project_id": project_id,
            "period": f"{days} days",
            "total_tasks": len(trends),
            "trends": trends
        }


# 全局实例
report_comparator = ReportComparator()

