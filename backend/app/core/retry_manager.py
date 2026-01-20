"""
智能重试管理器
借鉴示例代码：结果汇总和重试系统
"""
import json
import asyncio
import random
from typing import Dict, Any, List, Optional, Callable
from datetime import datetime
from loguru import logger

try:
    from app.utils.ai_models import QwenVLClient
    LLM_AVAILABLE = True
except ImportError:
    LLM_AVAILABLE = False
    QwenVLClient = None


class RetryManager:
    """
    重试管理器
    借鉴示例代码：智能重试机制
    """
    
    def __init__(self, llm_client=None):
        """
        初始化重试管理器
        
        Args:
            llm_client: LLM客户端（可选）
        """
        self.llm = llm_client
        self.retry_strategies = {
            'immediate': self._immediate_retry,
            'delayed': self._delayed_retry,
            'exponential_backoff': self._exponential_backoff_retry,
            'intelligent': self._intelligent_retry
        }
        self.retry_history = []
    
    async def execute_with_retry(
        self,
        test_executor: Callable,
        test_case: Dict[str, Any],
        execution_config: Dict[str, Any],
        max_retries: int = 3
    ) -> Dict[str, Any]:
        """
        带重试的执行
        
        Args:
            test_executor: 测试执行函数
            test_case: 测试用例
            execution_config: 执行配置
            max_retries: 最大重试次数
            
        Returns:
            执行结果
        """
        retry_strategy_name = execution_config.get('retry_strategy', 'intelligent')
        retry_strategy = self.retry_strategies.get(retry_strategy_name)
        
        if not retry_strategy:
            retry_strategy = self._intelligent_retry
        
        attempts = 0
        last_result = None
        last_error = None
        
        while attempts <= max_retries:
            attempts += 1
            
            if attempts > 1:
                logger.info(f"🔄 重试尝试 {attempts-1}/{max_retries}")
            
            try:
                # 执行测试
                result = await test_executor(test_case, execution_config)
                last_result = result
                
                if result.get('success', False):
                    logger.info(f"✅ 测试通过 (尝试 {attempts})")
                    return result
                else:
                    last_error = result.get('error', '未知错误')
                    logger.warning(f"❌ 测试失败 (尝试 {attempts}): {last_error}")
                    
                    # 判断是否应该重试
                    should_retry = await self._should_retry(
                        test_case, result, attempts, max_retries
                    )
                    if not should_retry:
                        break
                    
                    # 执行重试策略
                    await retry_strategy(test_case, result, attempts)
                    
            except Exception as e:
                last_error = str(e)
                logger.error(f"💥 执行异常 (尝试 {attempts}): {last_error}")
                
                should_retry = await self._should_retry_on_exception(
                    test_case, e, attempts, max_retries
                )
                if not should_retry:
                    break
                
                await retry_strategy(test_case, {'error': last_error}, attempts)
        
        # 所有重试都失败
        logger.error(f"💥 所有重试尝试都失败")
        return {
            'success': False,
            'error': last_error,
            'attempts': attempts,
            'last_result': last_result
        }
    
    async def _should_retry(
        self,
        test_case: Dict[str, Any],
        result: Dict[str, Any],
        current_attempt: int,
        max_retries: int
    ) -> bool:
        """判断是否应该重试"""
        if current_attempt >= max_retries:
            return False
        
        error = result.get('error', '')
        
        # 不应该重试的错误类型
        non_retryable_errors = [
            '语法错误', '编译错误', '配置错误', 'not implemented',
            'syntax error', 'compilation error', 'configuration error'
        ]
        
        if any(non_retryable in error.lower() for non_retryable in non_retryable_errors):
            return False
        
        # 使用LLM智能判断
        if self.llm:
            prompt = f"""
            判断以下测试失败是否应该重试：
            
            测试用例: {test_case.get('name', '未知')}
            错误信息: {error}
            当前重试次数: {current_attempt}
            最大重试次数: {max_retries}
            
            考虑因素：
            - 是否是临时性错误（网络、超时、资源忙）
            - 是否是环境问题
            - 是否是代码逻辑错误
            
            请回答"应该重试"或"不应该重试"
            """
            
            try:
                if hasattr(self.llm, 'analyze_image'):
                    response = self.llm.analyze_image("", prompt)
                    if isinstance(response, dict):
                        response = response.get('content', '不应该重试')
                    return "应该重试" in response or "yes" in response.lower()
            except:
                pass
        
        # 默认策略：临时性错误重试，其他不重试
        temporary_errors = ['timeout', '网络', 'network', '忙', 'busy', '临时']
        return any(temp_error in error.lower() for temp_error in temporary_errors)
    
    async def _should_retry_on_exception(
        self,
        test_case: Dict[str, Any],
        exception: Exception,
        current_attempt: int,
        max_retries: int
    ) -> bool:
        """判断异常是否应该重试"""
        if current_attempt >= max_retries:
            return False
        
        error_msg = str(exception)
        temporary_errors = ['timeout', '网络', 'network', 'connection', '连接']
        return any(temp_error in error_msg.lower() for temp_error in temporary_errors)
    
    async def _intelligent_retry(
        self,
        test_case: Dict[str, Any],
        result: Dict[str, Any],
        attempt: int
    ):
        """智能重试策略"""
        error = result.get('error', '')
        
        # 基于错误类型的定制重试逻辑
        if 'timeout' in error.lower():
            # 超时错误：增加等待时间
            wait_time = 5 * attempt  # 指数递增
            logger.info(f"⏰ 检测到超时，等待 {wait_time} 秒后重试")
            await asyncio.sleep(wait_time)
        
        elif 'network' in error.lower() or '网络' in error:
            # 网络错误：检查网络连接并重试
            logger.info("🌐 检测到网络问题，检查网络连接")
            await self._check_network_connectivity()
            await asyncio.sleep(3 * attempt)
        
        elif 'element not found' in error.lower() or '元素未找到' in error:
            # 元素未找到：刷新页面或等待更长时间
            logger.info("🔍 元素未找到，刷新上下文")
            await self._refresh_test_context(test_case)
            await asyncio.sleep(2 * attempt)
        
        else:
            # 默认重试策略
            wait_time = 2 ** attempt  # 指数退避
            logger.info(f"⏰ 默认重试等待 {wait_time} 秒")
            await asyncio.sleep(wait_time)
    
    async def _immediate_retry(self, test_case, result, attempt):
        """立即重试"""
        await asyncio.sleep(0.5)
    
    async def _delayed_retry(self, test_case, result, attempt):
        """延迟重试"""
        wait_time = 2 * attempt
        await asyncio.sleep(wait_time)
    
    async def _exponential_backoff_retry(self, test_case, result, attempt):
        """指数退避重试"""
        wait_time = (2 ** attempt) + random.random()
        await asyncio.sleep(wait_time)
    
    async def _check_network_connectivity(self):
        """检查网络连接"""
        # 简单的网络检查实现
        try:
            import socket
            socket.create_connection(("8.8.8.8", 53), timeout=3)
            logger.info("✅ 网络连接正常")
        except:
            logger.warning("⚠️ 网络连接异常")
    
    async def _refresh_test_context(self, test_case):
        """刷新测试上下文"""
        # 这里可以根据测试用例信息刷新上下文
        # 例如重新加载页面、重新初始化等
        logger.info("🔄 刷新测试上下文")


class ResultAggregator:
    """
    结果聚合器
    借鉴示例代码：结果汇总系统
    """
    
    def __init__(self):
        """初始化结果聚合器"""
        self.aggregated_results = {}
    
    async def consolidate_results(
        self,
        resource_results: List[Dict[str, Any]],
        test_assignments: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        汇总测试结果
        
        Args:
            resource_results: 资源执行结果列表
            test_assignments: 测试分配信息
            
        Returns:
            汇总后的结果
        """
        logger.info("📊 汇总测试结果...")
        
        consolidated = {
            'overall_success': True,
            'total_tests': 0,
            'passed_tests': 0,
            'failed_tests': 0,
            'skipped_tests': 0,
            'resource_summary': {},
            'test_details': {},
            'failure_analysis': {},
            'execution_time': 0
        }
        
        # 处理每个资源的结果
        for resource_result in resource_results:
            if isinstance(resource_result, Exception):
                logger.error(f"资源执行异常: {resource_result}")
                continue
            
            resource_id = resource_result.get('resource_id', 'unknown')
            
            # 资源级别汇总
            consolidated['resource_summary'][resource_id] = {
                'success': resource_result.get('success', False),
                'total_tests': resource_result.get('total_tests', 0),
                'passed_tests': resource_result.get('passed_tests', 0),
                'success_rate': resource_result.get('success_rate', 0),
                'error': resource_result.get('error')
            }
            
            # 更新总体统计
            consolidated['total_tests'] += resource_result.get('total_tests', 0)
            consolidated['passed_tests'] += resource_result.get('passed_tests', 0)
            
            # 处理每个测试用例的详细结果
            for test_result in resource_result.get('test_results', []):
                test_name = test_result.get('name', 'unknown')
                consolidated['test_details'][test_name] = {
                    'resource': resource_id,
                    'success': test_result.get('success', False),
                    'execution_time': test_result.get('execution_time', 0),
                    'error': test_result.get('error'),
                    'screenshot': test_result.get('screenshot'),
                    'logs': test_result.get('logs', [])
                }
                
                if not test_result.get('success', False):
                    consolidated['failed_tests'] += 1
                    
                    # 记录失败信息用于分析
                    if test_name not in consolidated['failure_analysis']:
                        consolidated['failure_analysis'][test_name] = []
                    
                    consolidated['failure_analysis'][test_name].append({
                        'resource': resource_id,
                        'error': test_result.get('error'),
                        'timestamp': test_result.get('timestamp')
                    })
        
        consolidated['skipped_tests'] = (
            consolidated['total_tests'] -
            consolidated['passed_tests'] -
            consolidated['failed_tests']
        )
        
        consolidated['overall_success'] = (
            consolidated['failed_tests'] == 0 and
            consolidated['total_tests'] > 0
        )
        
        # 计算总体成功率
        if consolidated['total_tests'] > 0:
            consolidated['overall_success_rate'] = (
                consolidated['passed_tests'] / consolidated['total_tests']
            )
        else:
            consolidated['overall_success_rate'] = 0
        
        self.aggregated_results = consolidated
        return consolidated
    
    async def generate_unified_report(
        self,
        consolidated_results: Dict[str, Any],
        report_format: str = 'html'
    ) -> str:
        """
        生成统一报告
        
        Args:
            consolidated_results: 汇总后的结果
            report_format: 报告格式（html/json/junit/text）
            
        Returns:
            报告内容
        """
        if report_format == 'html':
            return await self._generate_html_report(consolidated_results)
        elif report_format == 'json':
            return json.dumps(consolidated_results, indent=2, ensure_ascii=False)
        elif report_format == 'junit':
            return await self._generate_junit_report(consolidated_results)
        else:
            return await self._generate_text_report(consolidated_results)
    
    async def _generate_html_report(self, consolidated_results: Dict[str, Any]) -> str:
        """生成HTML报告"""
        overall_result = "✅ 通过" if consolidated_results['overall_success'] else "❌ 失败"
        success_rate = consolidated_results.get('overall_success_rate', 0) * 100
        
        # 生成资源摘要
        resource_summary_html = ""
        for resource_id, summary in consolidated_results['resource_summary'].items():
            status_class = "success" if summary['success'] else "failure"
            resource_summary_html += f"""
            <div class="resource {status_class}">
                <h3>{resource_id}</h3>
                <p>通过率: {summary.get('success_rate', 0)*100:.1f}% ({summary.get('passed_tests', 0)}/{summary.get('total_tests', 0)})</p>
            </div>
            """
        
        # 生成失败分析
        failure_analysis_html = ""
        for test_name, failures in consolidated_results['failure_analysis'].items():
            failure_analysis_html += f"""
            <div class="failure">
                <h4>{test_name}</h4>
                <ul>
            """
            for failure in failures:
                failure_analysis_html += f"<li>资源: {failure['resource']} - 错误: {failure.get('error', '未知错误')}</li>"
            failure_analysis_html += "</ul></div>"
        
        html_template = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <title>分布式UI自动化测试报告</title>
            <style>
                body {{ font-family: Arial, sans-serif; margin: 20px; }}
                .summary {{ background: #f5f5f5; padding: 15px; border-radius: 5px; }}
                .resource {{ border: 1px solid #ddd; margin: 10px 0; padding: 10px; }}
                .success {{ background: #d4edda; }}
                .failure {{ background: #f8d7da; }}
            </style>
        </head>
        <body>
            <h1>🚀 分布式UI自动化测试报告</h1>
            
            <div class="summary">
                <h2>📊 测试概览</h2>
                <p><strong>总体结果:</strong> {overall_result}</p>
                <p><strong>总测试数:</strong> {consolidated_results['total_tests']}</p>
                <p><strong>通过:</strong> {consolidated_results['passed_tests']}</p>
                <p><strong>失败:</strong> {consolidated_results['failed_tests']}</p>
                <p><strong>跳过:</strong> {consolidated_results['skipped_tests']}</p>
                <p><strong>成功率:</strong> {success_rate:.1f}%</p>
            </div>
            
            <h2>📱 资源执行摘要</h2>
            {resource_summary_html}
            
            <h2>🔍 失败分析</h2>
            {failure_analysis_html}
            
            <p><em>生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</em></p>
        </body>
        </html>
        """
        
        return html_template
    
    async def _generate_junit_report(self, consolidated_results: Dict[str, Any]) -> str:
        """生成JUnit格式报告"""
        # 简化的JUnit XML格式
        total = consolidated_results['total_tests']
        failures = consolidated_results['failed_tests']
        
        xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<testsuites>
    <testsuite name="UI自动化测试" tests="{total}" failures="{failures}">
"""
        for test_name, details in consolidated_results['test_details'].items():
            status = 'failure' if not details['success'] else 'success'
            xml += f'        <testcase name="{test_name}" status="{status}">\n'
            if not details['success']:
                xml += f'            <failure message="{details.get("error", "未知错误")}"/>\n'
            xml += '        </testcase>\n'
        
        xml += """    </testsuite>
</testsuites>"""
        return xml
    
    async def _generate_text_report(self, consolidated_results: Dict[str, Any]) -> str:
        """生成文本格式报告"""
        report = f"""
测试报告
========

总体结果: {'通过' if consolidated_results['overall_success'] else '失败'}
总测试数: {consolidated_results['total_tests']}
通过: {consolidated_results['passed_tests']}
失败: {consolidated_results['failed_tests']}
跳过: {consolidated_results['skipped_tests']}
成功率: {consolidated_results.get('overall_success_rate', 0)*100:.1f}%

资源执行摘要:
"""
        for resource_id, summary in consolidated_results['resource_summary'].items():
            report += f"  {resource_id}: {summary.get('success_rate', 0)*100:.1f}%\n"
        
        return report


# 创建全局实例
retry_manager = RetryManager()
result_aggregator = ResultAggregator()













