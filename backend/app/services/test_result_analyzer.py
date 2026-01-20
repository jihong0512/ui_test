"""
测试结果深度分析服务
提供失败模式分析、趋势分析、失败原因分类等功能
"""
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta
from collections import defaultdict, Counter
from sqlalchemy import select, func, and_
from sqlalchemy.ext.asyncio import AsyncSession
from loguru import logger

from app.models.test_report import TestReport
from app.models.test_task import TestTask, TaskStatus


class TestResultAnalyzer:
    """测试结果分析器"""
    
    def __init__(self):
        self.error_patterns = {
            "element_not_found": [
                "element.*not found",
                "no such element",
                "unable to locate",
                "selector.*not found"
            ],
            "timeout": [
                "timeout",
                "timed out",
                "wait.*timeout"
            ],
            "assertion_failed": [
                "assertion.*failed",
                "assert.*failed",
                "expected.*but.*got"
            ],
            "network_error": [
                "connection.*refused",
                "network.*error",
                "failed to connect"
            ],
            "permission_error": [
                "permission.*denied",
                "access.*denied"
            ]
        }
    
    async def analyze_failure_patterns(
        self,
        task_id: int,
        db: AsyncSession
    ) -> Dict[str, Any]:
        """
        分析失败模式
        
        Args:
            task_id: 任务ID
            db: 数据库会话
            
        Returns:
            失败模式分析结果
        """
        # 获取测试报告
        result = await db.execute(
            select(TestReport).where(TestReport.task_id == task_id)
            .order_by(TestReport.created_at.desc())
        )
        report = result.scalar_one_or_none()
        
        if not report or not report.summary:
            return {
                "task_id": task_id,
                "error": "No report found for this task"
            }
        
        # 获取失败用例详情
        test_cases_detail = report.summary.get("test_cases", [])
        failed_cases = [tc for tc in test_cases_detail if tc.get("status") == "failed"]
        
        if not failed_cases:
            return {
                "task_id": task_id,
                "total_failures": 0,
                "patterns": {},
                "message": "No failures found"
            }
        
        # 分析失败原因
        failure_categories = defaultdict(list)
        error_messages = []
        
        for case in failed_cases:
            error = case.get("error", "") or case.get("error_message", "")
            error_trace = case.get("error_trace", "")
            full_error = f"{error} {error_trace}".lower()
            
            error_messages.append(error)
            
            # 分类错误
            categorized = False
            for category, patterns in self.error_patterns.items():
                for pattern in patterns:
                    import re
                    if re.search(pattern, full_error, re.IGNORECASE):
                        failure_categories[category].append({
                            "test_case": case.get("name", "unknown"),
                            "error": error,
                            "error_trace": error_trace[:200] if error_trace else ""  # 截断
                        })
                        categorized = True
                        break
                if categorized:
                    break
            
            if not categorized:
                failure_categories["other"].append({
                    "test_case": case.get("name", "unknown"),
                    "error": error,
                    "error_trace": error_trace[:200] if error_trace else ""
                })
        
        # 统计
        pattern_stats = {
            category: {
                "count": len(cases),
                "percentage": len(cases) / len(failed_cases) * 100,
                "cases": cases[:5]  # 只返回前5个示例
            }
            for category, cases in failure_categories.items()
        }
        
        # 最常见的错误消息
        error_counter = Counter(error_messages)
        top_errors = [
            {"error": error, "count": count}
            for error, count in error_counter.most_common(5)
        ]
        
        return {
            "task_id": task_id,
            "total_failures": len(failed_cases),
            "total_tests": report.total_tests,
            "failure_rate": len(failed_cases) / report.total_tests * 100 if report.total_tests > 0 else 0,
            "patterns": pattern_stats,
            "top_errors": top_errors,
            "recommendations": self._generate_recommendations(pattern_stats)
        }
    
    async def analyze_trends(
        self,
        project_id: int,
        days: int = 30,
        db: AsyncSession = None
    ) -> Dict[str, Any]:
        """
        分析测试趋势
        
        Args:
            project_id: 项目ID
            days: 分析天数
            db: 数据库会话
            
        Returns:
            趋势分析结果
        """
        if not db:
            from app.core.database import AsyncSessionLocal
            async with AsyncSessionLocal() as db:
                return await self._analyze_trends_internal(project_id, days, db)
        else:
            return await self._analyze_trends_internal(project_id, days, db)
    
    async def _analyze_trends_internal(
        self,
        project_id: int,
        days: int,
        db: AsyncSession
    ) -> Dict[str, Any]:
        """内部趋势分析方法"""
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
                "message": "No completed tasks found in this period"
            }
        
        # 获取每个任务的报告
        task_ids = [task.id for task in tasks]
        result = await db.execute(
            select(TestReport).where(TestReport.task_id.in_(task_ids))
            .order_by(TestReport.created_at)
        )
        reports = result.scalars().all()
        
        # 按日期分组
        daily_stats = defaultdict(lambda: {
            "date": None,
            "total_tasks": 0,
            "total_tests": 0,
            "passed_tests": 0,
            "failed_tests": 0,
            "skipped_tests": 0,
            "pass_rate": 0.0,
            "avg_duration": 0.0
        })
        
        report_map = {r.task_id: r for r in reports}
        
        for task in tasks:
            report = report_map.get(task.id)
            if not report:
                continue
            
            date_key = task.completed_at.date() if task.completed_at else datetime.utcnow().date()
            stats = daily_stats[date_key]
            
            stats["date"] = date_key.isoformat()
            stats["total_tasks"] += 1
            stats["total_tests"] += report.total_tests
            stats["passed_tests"] += report.passed_tests
            stats["failed_tests"] += report.failed_tests
            stats["skipped_tests"] += report.skipped_tests
            
            if report.duration:
                if stats["avg_duration"] == 0:
                    stats["avg_duration"] = report.duration
                else:
                    stats["avg_duration"] = (stats["avg_duration"] + report.duration) / 2
        
        # 计算通过率
        for stats in daily_stats.values():
            if stats["total_tests"] > 0:
                stats["pass_rate"] = stats["passed_tests"] / stats["total_tests"] * 100
        
        # 转换为列表并排序
        trend_data = sorted(daily_stats.values(), key=lambda x: x["date"])
        
        # 计算总体趋势
        if len(trend_data) >= 2:
            first_pass_rate = trend_data[0]["pass_rate"]
            last_pass_rate = trend_data[-1]["pass_rate"]
            pass_rate_trend = last_pass_rate - first_pass_rate
        else:
            pass_rate_trend = 0
        
        return {
            "project_id": project_id,
            "period": f"{days} days",
            "total_tasks": len(tasks),
            "trend_data": trend_data,
            "summary": {
                "pass_rate_trend": pass_rate_trend,
                "avg_pass_rate": sum(s["pass_rate"] for s in trend_data) / len(trend_data) if trend_data else 0,
                "total_tests": sum(s["total_tests"] for s in trend_data),
                "total_failures": sum(s["failed_tests"] for s in trend_data)
            }
        }
    
    async def classify_failures(
        self,
        failures: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        分类失败原因
        
        Args:
            failures: 失败用例列表
            
        Returns:
            分类结果
        """
        categories = defaultdict(list)
        
        for failure in failures:
            error = failure.get("error", "") or failure.get("error_message", "")
            error_trace = failure.get("error_trace", "")
            full_error = f"{error} {error_trace}".lower()
            
            categorized = False
            for category, patterns in self.error_patterns.items():
                for pattern in patterns:
                    import re
                    if re.search(pattern, full_error, re.IGNORECASE):
                        categories[category].append(failure)
                        categorized = True
                        break
                if categorized:
                    break
            
            if not categorized:
                categories["other"].append(failure)
        
        return {
            "total_failures": len(failures),
            "categories": {
                category: {
                    "count": len(cases),
                    "percentage": len(cases) / len(failures) * 100 if failures else 0,
                    "cases": cases
                }
                for category, cases in categories.items()
            }
        }
    
    def _generate_recommendations(self, pattern_stats: Dict[str, Any]) -> List[str]:
        """
        根据失败模式生成建议
        
        Args:
            pattern_stats: 失败模式统计
            
        Returns:
            建议列表
        """
        recommendations = []
        
        if pattern_stats.get("element_not_found", {}).get("count", 0) > 0:
            recommendations.append(
                "元素定位失败较多，建议：1) 检查选择器是否稳定；2) 增加显式等待；3) 使用更稳定的定位策略"
            )
        
        if pattern_stats.get("timeout", {}).get("count", 0) > 0:
            recommendations.append(
                "超时错误较多，建议：1) 增加超时时间；2) 优化网络连接；3) 检查系统性能"
            )
        
        if pattern_stats.get("assertion_failed", {}).get("count", 0) > 0:
            recommendations.append(
                "断言失败较多，建议：1) 检查测试数据；2) 验证业务逻辑是否正确；3) 检查环境配置"
            )
        
        if pattern_stats.get("network_error", {}).get("count", 0) > 0:
            recommendations.append(
                "网络错误较多，建议：1) 检查网络连接；2) 验证服务是否可用；3) 增加重试机制"
            )
        
        if not recommendations:
            recommendations.append("测试执行正常，未发现明显问题模式")
        
        return recommendations
    
    async def analyze_test_stability(
        self,
        test_case_id: int,
        days: int = 30,
        db: AsyncSession = None
    ) -> Dict[str, Any]:
        """
        分析测试用例稳定性
        
        Args:
            test_case_id: 测试用例ID
            days: 分析天数
            db: 数据库会话
            
        Returns:
            稳定性分析结果
        """
        if not db:
            from app.core.database import AsyncSessionLocal
            async with AsyncSessionLocal() as db:
                return await self._analyze_stability_internal(test_case_id, days, db)
        else:
            return await self._analyze_stability_internal(test_case_id, days, db)
    
    async def _analyze_stability_internal(
        self,
        test_case_id: int,
        days: int,
        db: AsyncSession
    ) -> Dict[str, Any]:
        """内部稳定性分析方法"""
        # 这里应该查询test_execution_history表
        # 为了简化，我们从test_reports中分析
        end_date = datetime.utcnow()
        start_date = end_date - timedelta(days=days)
        
        # 获取包含该测试用例的任务
        result = await db.execute(
            select(TestTask).where(
                and_(
                    TestTask.status == TaskStatus.COMPLETED,
                    TestTask.completed_at >= start_date,
                    TestTask.completed_at <= end_date
                )
            )
        )
        tasks = result.scalars().all()
        
        executions = []
        for task in tasks:
            if task.test_case_ids and test_case_id in task.test_case_ids:
                # 获取报告
                report_result = await db.execute(
                    select(TestReport).where(TestReport.task_id == task.id)
                )
                report = report_result.scalar_one_or_none()
                if report and report.summary:
                    test_cases = report.summary.get("test_cases", [])
                    for tc in test_cases:
                        if tc.get("id") == test_case_id:
                            executions.append({
                                "status": tc.get("status", "unknown"),
                                "duration": tc.get("duration", 0),
                                "date": task.completed_at.isoformat() if task.completed_at else None
                            })
        
        if not executions:
            return {
                "test_case_id": test_case_id,
                "stability_score": 0,
                "message": "No execution history found"
            }
        
        # 计算统计信息
        total = len(executions)
        passed = sum(1 for e in executions if e["status"] == "passed")
        failed = sum(1 for e in executions if e["status"] == "failed")
        pass_rate = (passed / total * 100) if total > 0 else 0
        
        # 计算平均执行时间
        durations = [e["duration"] for e in executions if e.get("duration", 0) > 0]
        avg_duration = sum(durations) / len(durations) if durations else 0
        
        # 计算稳定性评分（0-100）
        # 基于通过率和执行时间稳定性
        pass_rate_score = pass_rate
        duration_stability = 100 - min(50, (max(durations) - min(durations)) / avg_duration * 50) if durations and avg_duration > 0 else 100
        stability_score = (pass_rate_score * 0.7 + duration_stability * 0.3)
        
        return {
            "test_case_id": test_case_id,
            "stability_score": round(stability_score, 2),
            "pass_rate": round(pass_rate, 2),
            "total_executions": total,
            "passed_count": passed,
            "failed_count": failed,
            "avg_execution_time": round(avg_duration, 2),
            "execution_history": executions[-10:]  # 最近10次执行
        }
    
    async def root_cause_analysis(
        self,
        failure_history: List[Dict[str, Any]],
        db: AsyncSession = None
    ) -> Dict[str, Any]:
        """
        根因分析
        
        Args:
            failure_history: 失败历史列表
            db: 数据库会话
            
        Returns:
            根因分析结果
        """
        if not failure_history:
            return {
                "root_causes": [],
                "confidence": 0,
                "message": "No failure history provided"
            }
        
        # 分析失败模式
        error_patterns = Counter()
        common_elements = []
        
        for failure in failure_history:
            error = failure.get("error", "") or failure.get("error_message", "")
            error_trace = failure.get("error_trace", "")
            
            # 提取关键错误信息
            error_lower = error.lower()
            if "element" in error_lower and "not found" in error_lower:
                error_patterns["element_not_found"] += 1
            elif "timeout" in error_lower:
                error_patterns["timeout"] += 1
            elif "network" in error_lower:
                error_patterns["network_error"] += 1
            elif "assert" in error_lower:
                error_patterns["assertion_failed"] += 1
            else:
                error_patterns["unknown"] += 1
        
        # 确定最可能的根因
        most_common = error_patterns.most_common(1)
        if most_common:
            root_cause = most_common[0][0]
            confidence = (most_common[0][1] / len(failure_history)) * 100
            
            root_cause_descriptions = {
                "element_not_found": {
                    "cause": "元素定位不稳定",
                    "description": "测试用例中使用的元素定位器可能不稳定，导致元素无法找到",
                    "solutions": [
                        "使用更稳定的定位策略（如ID、name）",
                        "增加显式等待时间",
                        "检查页面结构是否发生变化"
                    ]
                },
                "timeout": {
                    "cause": "执行超时",
                    "description": "测试执行时间超过预期，可能是系统响应慢或网络问题",
                    "solutions": [
                        "增加超时时间配置",
                        "优化测试步骤，减少不必要的等待",
                        "检查系统性能和网络状况"
                    ]
                },
                "network_error": {
                    "cause": "网络连接问题",
                    "description": "测试过程中出现网络连接错误",
                    "solutions": [
                        "检查网络连接稳定性",
                        "验证目标服务是否可用",
                        "增加网络重试机制"
                    ]
                },
                "assertion_failed": {
                    "cause": "断言验证失败",
                    "description": "测试断言验证失败，可能是业务逻辑变更或数据问题",
                    "solutions": [
                        "检查业务逻辑是否正确",
                        "验证测试数据是否有效",
                        "更新测试用例以匹配新的业务逻辑"
                    ]
                },
                "unknown": {
                    "cause": "未知错误",
                    "description": "无法明确分类的错误类型",
                    "solutions": [
                        "查看详细错误日志",
                        "联系开发人员协助分析",
                        "检查环境配置是否正确"
                    ]
                }
            }
            
            root_cause_info = root_cause_descriptions.get(root_cause, {
                "cause": "未知",
                "description": "无法确定根因",
                "solutions": []
            })
            
            return {
                "root_causes": [{
                    "category": root_cause,
                    "cause": root_cause_info["cause"],
                    "description": root_cause_info["description"],
                    "confidence": round(confidence, 2),
                    "occurrence_count": most_common[0][1],
                    "solutions": root_cause_info["solutions"]
                }],
                "confidence": round(confidence, 2),
                "total_failures": len(failure_history),
                "error_distribution": dict(error_patterns)
            }
        
        return {
            "root_causes": [],
            "confidence": 0,
            "message": "Unable to determine root cause"
        }
    
    async def predict_failure_risk(
        self,
        test_case_id: int,
        days: int = 30,
        db: AsyncSession = None
    ) -> Dict[str, Any]:
        """
        预测失败风险
        
        Args:
            test_case_id: 测试用例ID
            days: 分析天数
            db: 数据库会话
            
        Returns:
            风险预测结果
        """
        stability = await self.analyze_test_stability(test_case_id, days, db)
        
        if "stability_score" not in stability:
            return {
                "test_case_id": test_case_id,
                "risk_level": "unknown",
                "risk_score": 0,
                "message": "Insufficient data for prediction"
            }
        
        stability_score = stability.get("stability_score", 0)
        pass_rate = stability.get("pass_rate", 0)
        
        # 计算风险评分（0-100，越高越危险）
        risk_score = 100 - stability_score
        
        # 确定风险等级
        if risk_score >= 70:
            risk_level = "high"
        elif risk_score >= 40:
            risk_level = "medium"
        else:
            risk_level = "low"
        
        # 生成风险因素
        risk_factors = []
        if pass_rate < 50:
            risk_factors.append("通过率低于50%")
        if stability.get("failed_count", 0) > stability.get("passed_count", 0):
            risk_factors.append("失败次数超过通过次数")
        if stability.get("avg_execution_time", 0) > 60:
            risk_factors.append("平均执行时间较长")
        
        return {
            "test_case_id": test_case_id,
            "risk_level": risk_level,
            "risk_score": round(risk_score, 2),
            "stability_score": stability_score,
            "pass_rate": pass_rate,
            "risk_factors": risk_factors,
            "recommendation": self._get_risk_recommendation(risk_level, risk_factors)
        }
    
    def _get_risk_recommendation(
        self,
        risk_level: str,
        risk_factors: List[str]
    ) -> str:
        """获取风险建议"""
        if risk_level == "high":
            return "高风险：建议立即检查并修复测试用例，考虑暂停使用或重构"
        elif risk_level == "medium":
            return "中等风险：建议关注测试用例执行情况，考虑优化"
        else:
            return "低风险：测试用例相对稳定，可继续使用"


# 全局实例
test_result_analyzer = TestResultAnalyzer()

