"""
自定义测试报告生成器
生成仿Allure风格的HTML测试报告
"""
import json
import os
import asyncio
from pathlib import Path
from typing import Dict, Any, List, Optional
from datetime import datetime
from loguru import logger

from app.utils.minio_client import minio_client
from app.services.gpt_analyzer import gpt_analyzer


class CustomReportGenerator:
    """自定义测试报告生成器"""
    
    def __init__(self):
        """初始化报告生成器"""
        self.template_dir = Path(__file__).parent.parent / "templates" / "reports"
        self.template_dir.mkdir(parents=True, exist_ok=True)
    
    async def generate_html_report(
        self,
        test_results: Dict[str, Any],
        task_id: int,
        task_name: str,
        enable_gpt_analysis: bool = True
    ) -> str:
        """
        生成HTML测试报告
        
        Args:
            test_results: 测试结果数据
            task_id: 任务ID
            task_name: 任务名称
            
        Returns:
            HTML报告内容
        """
        # 解析测试结果
        total = test_results.get("total", 0)
        passed = test_results.get("passed", 0)
        failed = test_results.get("failed", 0)
        skipped = test_results.get("skipped", 0)
        duration = test_results.get("duration", test_results.get("duration_seconds", 0) or 0)
        test_cases = test_results.get("test_cases", []) or test_results.get("cases", [])
        execution_log = test_results.get("execution_log", "")
        
        # 调试日志
        logger.info(f"Generating report for task {task_id}: total={total}, passed={passed}, failed={failed}, skipped={skipped}, test_cases_count={len(test_cases)}")
        if test_cases:
            logger.info(f"Test cases in report: {[{'name': tc.get('name'), 'status': tc.get('status')} for tc in test_cases[:5]]}")
        else:
            logger.warning(f"No test cases provided for report generation!")
        
        # 提取错误和警告信息
        errors = test_results.get("errors", [])
        warnings = test_results.get("warning", "")
        if warnings and not isinstance(warnings, list):
            warnings = [warnings] if warnings else []
        platform = (
            test_results.get("platform")
            or test_results.get("platforms")
            or (test_results.get("metadata") or {}).get("platform")
            or "多平台"
        )
        environment = (
            test_results.get("environment")
            or (test_results.get("metadata") or {}).get("environment")
        )
        triggered_by = (
            test_results.get("triggered_by")
            or (test_results.get("metadata") or {}).get("triggered_by")
        )
        git_branch = (
            test_results.get("git_branch")
            or (test_results.get("metadata") or {}).get("git_branch")
        )
        git_commit = (
            test_results.get("git_commit")
            or (test_results.get("metadata") or {}).get("git_commit")
        )
        start_time = (
            test_results.get("start_time")
            or (test_results.get("metadata") or {}).get("start_time")
        )
        end_time = (
            test_results.get("end_time")
            or (test_results.get("metadata") or {}).get("end_time")
        )
        
        # 计算百分比
        pass_rate = (passed / total * 100) if total > 0 else 0
        avg_duration = (
            sum(case.get("duration", 0) or 0 for case in test_cases if case.get("duration"))
            / len([c for c in test_cases if c.get("duration")])
            if test_cases and any(c.get("duration") for c in test_cases)
            else 0
        )
        fastest_case = None
        slowest_case = None
        if test_cases:
            timed_cases = [c for c in test_cases if c.get("duration") is not None]
            if timed_cases:
                fastest_case = min(timed_cases, key=lambda c: c.get("duration") or 0)
                slowest_case = max(timed_cases, key=lambda c: c.get("duration") or 0)
        status_counts = {
            "passed": passed,
            "failed": failed,
            "skipped": skipped
        }
        dominant_status = max(status_counts, key=status_counts.get) if total else "unknown"
        execution_timeline_html = self._generate_execution_timeline(execution_log)
        
        metadata_entries = []
        metadata_map = [
            ("platform", "执行平台", platform),
            ("environment", "测试环境", environment),
            ("triggered_by", "触发人", triggered_by),
            ("git_branch", "Git 分支", git_branch),
            ("git_commit", "Git 提交", git_commit),
            ("start_time", "开始时间", start_time),
            ("end_time", "结束时间", end_time),
        ]
        for _, label, value in metadata_map:
            if value:
                metadata_entries.append((label, value))
        metadata_html = "".join(
            f"""<div class="meta-row"><span>{label}</span><strong>{self._escape_html(str(value))}</strong></div>"""
            for label, value in metadata_entries
        ) or '<div class="empty-state">暂无额外元数据</div>'
        
        fastest_case_html = (
            f"<strong>{self._escape_html(fastest_case.get('name', '未知'))}</strong><span>{fastest_case.get('duration', 0):.2f}s</span>"
            if fastest_case else "<span>暂无数据</span>"
        )
        slowest_case_html = (
            f"<strong>{self._escape_html(slowest_case.get('name', '未知'))}</strong><span>{slowest_case.get('duration', 0):.2f}s</span>"
            if slowest_case else "<span>暂无数据</span>"
        )
        
        status_label_map = {
            "passed": "全绿通关",
            "failed": "存在失败",
            "skipped": "部分跳过",
            "unknown": "等待中"
        }
        overall_status = "passed" if failed == 0 else "failed"
        dominant_label = status_label_map.get(dominant_status, "执行中")
        duration_text = self._format_duration(duration)
        avg_duration_text = f"{avg_duration:.2f}s" if avg_duration else "-"
        
        # 为失败的用例进行GPT分析
        if enable_gpt_analysis and gpt_analyzer.is_available():
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor(max_workers=3) as executor:
                futures = []
                for case in test_cases:
                    if case.get("status") == "failed":
                        future = executor.submit(
                            gpt_analyzer.analyze_failure,
                            test_case_name=case.get("name", ""),
                            error_message=case.get("error", ""),
                            error_trace=case.get("error_trace", ""),
                            script_content=case.get("script_content")
                        )
                        futures.append((case, future))
                
                # 等待所有分析完成
                for case, future in futures:
                    try:
                        analysis = future.result(timeout=30)  # 30秒超时
                        case["gpt_analysis"] = analysis
                    except Exception as e:
                        logger.error(f"Error analyzing test case {case.get('name')}: {e}")
                        case["gpt_analysis"] = None
        
        # 生成HTML
        html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>测试报告 - {task_name}</title>
    <style>
        :root {{
            --bg-dark: #050816;
            --bg-card: rgba(12, 18, 46, 0.78);
            --border-color: rgba(255, 255, 255, 0.08);
            --text-primary: #f1f5ff;
            --text-muted: #9aa4c2;
            --accent: #7b61ff;
            --success: #45f0a2;
            --danger: #ff6b81;
            --warning: #ffd166;
        }}
        * {{
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }}
        body {{
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;
            background: radial-gradient(circle at top, rgba(76, 110, 245, 0.25), transparent 45%),
                        radial-gradient(circle at 20% 20%, rgba(255, 71, 171, 0.3), transparent 35%),
                        radial-gradient(circle at 80% 0%, rgba(0, 255, 194, 0.25), transparent 30%),
                        var(--bg-dark);
            color: var(--text-primary);
            min-height: 100vh;
            line-height: 1.7;
            padding: 0;
        }}
        .report-wrapper {{
            max-width: 1200px;
            margin: 0 auto;
            padding: 48px 24px 96px;
        }}
        .hero {{
            background: linear-gradient(120deg, rgba(92, 70, 248, 0.9), rgba(32, 212, 182, 0.9));
            border-radius: 28px;
            padding: 40px;
            box-shadow: 0 20px 60px rgba(58, 33, 123, 0.35);
            position: relative;
            overflow: hidden;
        }}
        .hero::after {{
            content: '';
            position: absolute;
            inset: 12px;
            border-radius: 24px;
            border: 1px solid rgba(255,255,255,0.25);
            pointer-events: none;
        }}
        .hero h1 {{
            font-size: 2.4rem;
            font-weight: 700;
            margin-bottom: 8px;
        }}
        .hero p {{
            color: rgba(255,255,255,0.88);
            margin-bottom: 20px;
        }}
        .hero-meta {{
            display: flex;
            flex-wrap: wrap;
            gap: 16px;
        }}
        .hero-meta .meta-item {{
            background: rgba(0, 0, 0, 0.18);
            padding: 12px 18px;
            border-radius: 999px;
            display: flex;
            align-items: center;
            gap: 10px;
            font-size: 0.95rem;
        }}
        .hero-badge {{
            display: inline-flex;
            align-items: center;
            gap: 8px;
            font-size: 0.9rem;
            font-weight: 600;
            padding: 8px 16px;
            border-radius: 999px;
            background: rgba(0, 0, 0, 0.2);
            margin-bottom: 12px;
        }}
        .status-chip {{
            padding: 6px 14px;
            border-radius: 999px;
            font-weight: 600;
            text-transform: uppercase;
            font-size: 0.78rem;
            letter-spacing: 0.08em;
        }}
        .status-chip.passed {{
            background: rgba(69, 240, 162, 0.18);
            color: #e9fff5;
            border: 1px solid rgba(69, 240, 162, 0.5);
        }}
        .status-chip.failed {{
            background: rgba(255, 107, 129, 0.2);
            color: #ffeef2;
            border: 1px solid rgba(255, 107, 129, 0.5);
        }}
        .status-chip.skipped {{
            background: rgba(255, 209, 102, 0.2);
            color: #fff1d0;
            border: 1px solid rgba(255, 209, 102, 0.45);
        }}
        .stats-grid {{
            margin-top: 32px;
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 18px;
        }}
        .stat-card {{
            background: var(--bg-card);
            border: 1px solid var(--border-color);
            border-radius: 18px;
            padding: 22px;
            position: relative;
            overflow: hidden;
        }}
        .stat-card::after {{
            content: '';
            position: absolute;
            inset: 1px;
            border-radius: 16px;
            border: 1px solid rgba(255, 255, 255, 0.04);
            pointer-events: none;
        }}
        .stat-card h3 {{
            font-size: 0.95rem;
            text-transform: uppercase;
            letter-spacing: 0.08em;
            color: var(--text-muted);
            margin-bottom: 12px;
        }}
        .stat-value {{
            font-size: 2.4rem;
            font-weight: 700;
        }}
        .stat-extra {{
            margin-top: 8px;
            font-size: 0.9rem;
            color: var(--text-muted);
        }}
        .insight-row {{
            margin-top: 32px;
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
            gap: 18px;
        }}
        .pass-rate-card {{
            background: linear-gradient(150deg, rgba(19, 28, 54, 0.9), rgba(35, 18, 51, 0.8));
            border-radius: 24px;
            padding: 28px;
            border: 1px solid rgba(255, 255, 255, 0.08);
            display: flex;
            align-items: center;
            gap: 28px;
        }}
        .radial-chart {{
            width: 150px;
            height: 150px;
            border-radius: 50%;
            background: conic-gradient(var(--success) calc(var(--progress, 0) * 1%), rgba(255,255,255,0.1) 0);
            display: grid;
            place-items: center;
            position: relative;
        }}
        .radial-chart::after {{
            content: attr(data-progress);
            position: absolute;
            width: 110px;
            height: 110px;
            border-radius: 50%;
            background: var(--bg-dark);
            display: grid;
            place-items: center;
            font-size: 1.3rem;
            font-weight: 700;
            color: var(--text-primary);
        }}
        .insight-card {{
            background: var(--bg-card);
            border-radius: 20px;
            border: 1px solid var(--border-color);
            padding: 24px;
        }}
        .insight-card h4 {{
            margin-bottom: 16px;
            font-size: 1rem;
            color: var(--text-muted);
            letter-spacing: 0.05em;
        }}
        .insight-list {{
            display: flex;
            flex-direction: column;
            gap: 12px;
        }}
        .insight-item {{
            display: flex;
            justify-content: space-between;
            background: rgba(255,255,255,0.02);
            padding: 12px 16px;
            border-radius: 12px;
            border: 1px solid rgba(255,255,255,0.04);
        }}
        .section {{
            margin-top: 40px;
        }}
        .section-header {{
            display: flex;
            align-items: center;
            gap: 12px;
            margin-bottom: 20px;
        }}
        .section-header span {{
            font-size: 1.1rem;
            letter-spacing: 0.08em;
            text-transform: uppercase;
            color: var(--text-muted);
        }}
        .test-case {{
            background: rgba(255,255,255,0.02);
            border-radius: 20px;
            padding: 20px;
            margin-bottom: 18px;
            border: 1px solid rgba(255,255,255,0.05);
            position: relative;
            overflow: hidden;
        }}
        .test-case::before {{
            content: '';
            position: absolute;
            inset: 0;
            border-radius: 20px;
            border: 1px solid rgba(255,255,255,0.03);
            pointer-events: none;
        }}
        .test-case-header {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            gap: 12px;
        }}
        .test-case-name {{
            font-size: 1.1rem;
            font-weight: 600;
        }}
        .test-case-meta {{
            display: flex;
            gap: 20px;
            margin-top: 10px;
            font-size: 0.95rem;
            color: var(--text-muted);
        }}
        .status-chip.case-status {{
            text-transform: none;
            letter-spacing: normal;
        }}
        .test-case-error {{
            margin-top: 18px;
            padding: 16px;
            background: rgba(255, 107, 129, 0.12);
            border-radius: 16px;
            border: 1px solid rgba(255, 107, 129, 0.35);
        }}
        .test-case-error h4 {{
            margin-bottom: 10px;
            letter-spacing: 0.04em;
            color: #ffd5dd;
        }}
        .test-case-error pre {{
            background: rgba(0,0,0,0.25);
            padding: 12px;
            border-radius: 12px;
            overflow-x: auto;
            font-family: 'JetBrains Mono', 'Fira Code', Consolas, monospace;
            color: #ffeef2;
        }}
        .test-case-attachments {{
            margin-top: 20px;
        }}
        .attachments-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
            gap: 14px;
            margin-top: 12px;
        }}
        .attachment-item {{
            background: rgba(255,255,255,0.03);
            border: 1px solid rgba(255,255,255,0.05);
            border-radius: 14px;
            padding: 12px;
        }}
        .attachment-item img {{
            width: 100%;
            border-radius: 10px;
            margin-top: 8px;
        }}
        .gpt-analysis {{
            margin-top: 18px;
            padding: 18px;
            border-radius: 20px;
            background: linear-gradient(120deg, rgba(34, 193, 195, 0.18), rgba(253, 187, 45, 0.18));
            border: 1px solid rgba(255,255,255,0.08);
        }}
        .gpt-analysis h4 {{
            margin-bottom: 12px;
        }}
        .gpt-analysis-card {{
            background: rgba(0,0,0,0.25);
            border-radius: 14px;
            padding: 14px;
            margin-bottom: 12px;
        }}
        .gpt-suggestions {{
            list-style: none;
            display: flex;
            flex-direction: column;
            gap: 8px;
            padding: 0;
            margin: 0;
        }}
        .gpt-suggestions li {{
            padding: 10px 12px;
            border-radius: 12px;
            background: rgba(255,255,255,0.05);
        }}
        .gpt-optimized-script {{
            margin-top: 12px;
            padding: 12px;
            border-radius: 12px;
            background: rgba(0,0,0,0.4);
            border: 1px solid rgba(255,255,255,0.1);
            font-family: 'JetBrains Mono', 'Fira Code', Consolas, monospace;
            color: #cbd0ff;
            overflow-x: auto;
        }}
        .timeline {{
            position: relative;
            padding-left: 24px;
            border-left: 2px dashed rgba(255,255,255,0.12);
            display: flex;
            flex-direction: column;
            gap: 18px;
        }}
        .timeline-item {{
            position: relative;
            padding-left: 12px;
        }}
        .timeline-item::before {{
            content: '';
            position: absolute;
            left: -32px;
            top: 8px;
            width: 12px;
            height: 12px;
            border-radius: 50%;
            background: linear-gradient(120deg, #7b61ff, #45f0a2);
            border: 2px solid #0b0f23;
            box-shadow: 0 0 10px rgba(123, 97, 255, 0.8);
        }}
        .timeline-time {{
            font-size: 0.86rem;
            color: var(--text-muted);
            margin-bottom: 4px;
        }}
        .timeline-message {{
            font-size: 1rem;
        }}
        .two-column {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
            gap: 20px;
        }}
        .panel {{
            background: var(--bg-card);
            border-radius: 20px;
            border: 1px solid var(--border-color);
            padding: 22px;
        }}
        .meta-row {{
            display: flex;
            justify-content: space-between;
            padding: 10px 0;
            border-bottom: 1px solid rgba(255,255,255,0.05);
        }}
        .meta-row span {{
            color: var(--text-muted);
        }}
        .empty-state {{
            padding: 24px;
            border-radius: 16px;
            background: rgba(255,255,255,0.03);
            text-align: center;
            color: var(--text-muted);
        }}
        .footer {{
            margin-top: 56px;
            text-align: center;
            color: rgba(255,255,255,0.5);
            font-size: 0.9rem;
        }}
        @media (max-width: 640px) {{
            .hero {{
                padding: 28px;
            }}
            .hero-meta {{
                flex-direction: column;
            }}
            .pass-rate-card {{
                flex-direction: column;
            }}
            .test-case-meta {{
                flex-direction: column;
                gap: 6px;
            }}
        }}
    </style>
</head>
<body>
    <div class="report-wrapper">
        <div class="hero">
            <div class="hero-badge">UITest Hyper Report · {platform}</div>
            <h1>{self._escape_html(task_name)}</h1>
            <p>任务 ID {task_id} · 生成于 {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
            <div class="hero-meta">
                <div class="meta-item">
                    <span>执行状态</span>
                    <span class="status-chip {overall_status}">{status_label_map.get(overall_status, '运行中')}</span>
                </div>
                <div class="meta-item">
                    <span>主导结果</span>
                    <strong>{dominant_label}</strong>
                </div>
                <div class="meta-item">
                    <span>持续时间</span>
                    <strong>{duration_text}</strong>
                </div>
            </div>
        </div>
        
        <div class="stats-grid">
            <div class="stat-card">
                <h3>总用例</h3>
                <div class="stat-value">{total}</div>
                <div class="stat-extra">所有纳入计算的测试项</div>
            </div>
            <div class="stat-card">
                <h3>通过</h3>
                <div class="stat-value" style="color: var(--success);">{passed}</div>
                <div class="stat-extra">绿色用例数量</div>
            </div>
            <div class="stat-card">
                <h3>失败</h3>
                <div class="stat-value" style="color: var(--danger);">{failed}</div>
                <div class="stat-extra">需要关注的异常</div>
            </div>
            <div class="stat-card">
                <h3>跳过</h3>
                <div class="stat-value" style="color: var(--warning);">{skipped}</div>
                <div class="stat-extra">因配置或依赖跳过</div>
            </div>
            <div class="stat-card">
                <h3>平均耗时</h3>
                <div class="stat-value">{avg_duration_text}</div>
                <div class="stat-extra">单用例平均执行时长</div>
            </div>
        </div>
        
        <div class="insight-row">
            <div class="pass-rate-card">
                <div class="radial-chart" style="--progress:{pass_rate:.1f};" data-progress="{pass_rate:.1f}%"></div>
                <div>
                    <h2 style="margin-bottom: 8px;">通过率</h2>
                    <p style="color: var(--text-muted); margin-bottom: 16px;">一次性通过的占比</p>
                    <div style="display:flex; gap:18px;">
                        <div>
                            <span style="font-size:0.85rem; color: var(--text-muted);">当前趋势</span>
                            <p style="font-size:1.4rem; font-weight:600; margin-top:6px;">{dominant_label}</p>
                        </div>
                        <div>
                            <span style="font-size:0.85rem; color: var(--text-muted);">最优表现</span>
                            <p style="font-size:1.4rem; font-weight:600; margin-top:6px;">{status_label_map.get('passed')}</p>
                        </div>
                    </div>
                </div>
            </div>
            <div class="insight-card">
                <h4>性能脉搏</h4>
                <div class="insight-list">
                    <div class="insight-item"><span>最快用例</span>{fastest_case_html}</div>
                    <div class="insight-item"><span>最慢用例</span>{slowest_case_html}</div>
                    <div class="insight-item"><span>执行窗口</span><span>{self._escape_html(start_time) if start_time else '-'} → {self._escape_html(end_time) if end_time else '-'}</span></div>
                </div>
            </div>
        </div>
        
        {f'''
        <div class="section">
            <div class="panel" style="border: 2px solid rgba(255, 107, 129, 0.5); background: rgba(255, 107, 129, 0.1); margin-bottom: 24px;">
                <div class="section-header">
                    <span style="color: #ff6b81;">⚠️ 执行错误</span>
                </div>
                <div style="padding: 16px;">
                    {''.join([f'<div style="margin-bottom: 12px; padding: 12px; background: rgba(255, 107, 129, 0.15); border-radius: 8px; border-left: 3px solid #ff6b81;"><strong>错误:</strong> {self._escape_html(str(error))}</div>' for error in errors])}
                    {''.join([f'<div style="margin-bottom: 12px; padding: 12px; background: rgba(255, 209, 102, 0.15); border-radius: 8px; border-left: 3px solid #ffd166;"><strong>警告:</strong> {self._escape_html(str(warning))}</div>' for warning in warnings])}
                </div>
            </div>
        </div>
        ''' if (errors or warnings) else ''}
        {f'''
        <div class="section">
            <div class="panel" style="border: 2px solid rgba(255, 107, 129, 0.5); background: rgba(255, 107, 129, 0.1); margin-bottom: 24px;">
                <div class="section-header">
                    <span style="color: #ff6b81;">❌ 未找到测试结果</span>
                </div>
                <div style="padding: 16px;">
                    <p style="margin-bottom: 12px;">测试执行完成，但未找到任何测试结果。可能的原因：</p>
                    <ul style="margin-left: 20px; line-height: 1.8;">
                        <li>测试脚本未执行（检查pytest输出）</li>
                        <li>Allure插件未正确配置</li>
                        <li>测试脚本有错误阻止执行</li>
                        <li>Allure结果目录为空或不存在</li>
                    </ul>
                    <p style="margin-top: 16px; color: var(--text-muted);">请查看下方的执行日志了解详细信息。</p>
                </div>
            </div>
        </div>
        ''' if total == 0 else ''}
        <div class="section">
            <div class="section-header">
                <span>测试用例详情</span>
            </div>
            {self._generate_test_cases_html(test_cases)}
        </div>
        
        <div class="section two-column">
            <div class="panel">
                <div class="section-header">
                    <span>执行日志时间线</span>
                </div>
                {execution_timeline_html}
            </div>
            <div class="panel">
                <div class="section-header">
                    <span>任务元信息</span>
                </div>
                {metadata_html}
            </div>
        </div>
        
        <div class="footer">
            由 UITest 自动化测试平台生成 · {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
        </div>
    </div>
</body>
</html>"""
        
        return html
    
    def _generate_test_cases_html(self, test_cases: List[Dict[str, Any]]) -> str:
        """生成测试用例列表HTML"""
        if not test_cases:
            logger.warning("No test cases provided for report generation")
            return '<div class="empty-state">暂无测试用例数据。可能原因：1) 测试未执行 2) 结果解析失败 3) 请查看执行日志</div>'
        
        logger.info(f"Generating HTML for {len(test_cases)} test cases")
        
        html_parts = []
        for case in test_cases:
            name = case.get("name", "未知用例")
            status = case.get("status", "unknown")
            duration = case.get("duration", 0)
            error = case.get("error", "")
            error_trace = case.get("error_trace", "")
            attachments = case.get("attachments", [])
            device = case.get("device") or case.get("platform")
            retries = case.get("retries")
            tag = case.get("tag")
            
            status_class = f"status-chip case-status status-{status}"
            status_text = {"passed": "通过", "failed": "失败", "skipped": "跳过"}.get(status, "未知")
            
            # 生成错误信息HTML
            error_html = ""
            if error or error_trace:
                error_html = f"""
                <div class="test-case-error">
                    <h4>错误信息:</h4>
                    <pre>{self._escape_html(error)}</pre>
                    {f'<h4>错误堆栈:</h4><pre>{self._escape_html(error_trace)}</pre>' if error_trace else ''}
                </div>
                """
            
            # 生成GPT分析HTML
            gpt_analysis_html = ""
            gpt_analysis = case.get("gpt_analysis")
            if gpt_analysis and gpt_analysis.get("available"):
                failure_reason = gpt_analysis.get("failure_reason", "")
                suggestions = gpt_analysis.get("suggestions", [])
                optimized_script = gpt_analysis.get("optimized_script")
                analysis_details = gpt_analysis.get("analysis_details", "")
                
                suggestions_html = ""
                if suggestions:
                    suggestions_html = "<ul class='gpt-suggestions'>"
                    for suggestion in suggestions:
                        suggestions_html += f"<li>{self._escape_html(suggestion)}</li>"
                    suggestions_html += "</ul>"
                
                optimized_script_html = ""
                if optimized_script:
                    optimized_script_html = f"""
                    <div class="gpt-optimized-script">
                        <strong>优化后的脚本:</strong>
                        <pre>{self._escape_html(optimized_script)}</pre>
                    </div>
                    """
                
                gpt_analysis_html = f"""
                <div class="gpt-analysis">
                    <h4>AI智能分析</h4>
                    <div class="gpt-analysis-card">
                        <h5>失败原因分析</h5>
                        <p>{self._escape_html(failure_reason)}</p>
                    </div>
                    {f'<div class="gpt-analysis-card"><h5>优化建议</h5>{suggestions_html}</div>' if suggestions_html else ''}
                    {optimized_script_html}
                    {f'<div class="gpt-analysis-card"><h5>详细分析</h5><p style="white-space: pre-wrap;">{self._escape_html(analysis_details)}</p></div>' if analysis_details else ''}
                </div>
                """
            
            # 生成附件（截图）HTML
            attachments_html = ""
            if attachments:
                attachments_html = '<div class="test-case-attachments"><h4>附件:</h4><div class="attachments-grid">'
                for attachment in attachments:
                    att_name = attachment.get("name", "")
                    att_source = attachment.get("source", "")
                    att_type = attachment.get("type", "")
                    
                    # 如果是图片，显示图片
                    if att_type and "image" in att_type.lower():
                        # 尝试从MinIO获取预签名URL
                        try:
                            if att_source and (att_source.startswith("http://") or att_source.startswith("https://") or att_source.startswith("data:")):
                                img_url = att_source
                            else:
                                # 假设附件路径在allure结果目录中，需要转换为后端附件接口
                                img_url = f"/api/v1/attachments/{att_source}" if att_source else ""
                            if img_url:
                                attachments_html += f'''
                                <div class="attachment-item">
                                    <p>{self._escape_html(att_name)}</p>
                                    <img src="{img_url}" alt="{self._escape_html(att_name)}" onclick="window.open('{img_url}', '_blank')" style="max-width: 300px; cursor: pointer; border: 1px solid #ddd; border-radius: 4px; margin-top: 0.5rem;">
                                </div>
                                '''
                        except:
                            attachments_html += f'<div class="attachment-item"><p>{self._escape_html(att_name)}</p></div>'
                    else:
                        attachments_html += f'<div class="attachment-item"><p>{self._escape_html(att_name)}</p></div>'
                attachments_html += '</div></div>'
            
            meta_pieces = [
                f"耗时 {duration:.2f}s" if duration else None,
                f"设备 {self._escape_html(device)}" if device else None,
                f"重试 {retries}" if retries is not None else None,
                f"标签 {self._escape_html(tag)}" if tag else None,
            ]
            meta_html = " · ".join(filter(None, meta_pieces)) or "无额外信息"
            
            html = f"""
            <div class="test-case">
                <div class="test-case-header">
                    <div class="test-case-name">{self._escape_html(name)}</div>
                    <div class="{status_class}">{status_text}</div>
                </div>
                <div class="test-case-meta">
                    <span>{meta_html}</span>
                </div>
                {error_html}
                {gpt_analysis_html}
                {attachments_html}
            </div>
            """
            html_parts.append(html)
        
        return "".join(html_parts)
    
    def _generate_execution_timeline(self, execution_log: Any) -> str:
        """生成执行日志时间线HTML"""
        if not execution_log:
            return '<div class="empty-state">暂无执行日志</div>'
        
        if isinstance(execution_log, str):
            try:
                parsed_log = json.loads(execution_log)
                if isinstance(parsed_log, list):
                    entries = parsed_log
                else:
                    entries = [{"timestamp": "", "message": execution_log}]
            except json.JSONDecodeError:
                lines = [line for line in execution_log.splitlines() if line.strip()]
                entries = []
                for line in lines:
                    if line.startswith("[") and "]" in line:
                        ts, msg = line.split("]", 1)
                        entries.append({"timestamp": ts.strip("[]"), "message": msg.strip()})
                    else:
                        entries.append({"timestamp": "", "message": line})
        elif isinstance(execution_log, list):
            entries = execution_log
        else:
            entries = [{"timestamp": "", "message": str(execution_log)}]
        
        if not entries:
            return '<div class="empty-state">暂无执行日志</div>'
        
        timeline_items = []
        for entry in entries:
            timestamp = self._escape_html(str(entry.get("timestamp") or entry.get("time") or ""))
            message = self._escape_html(str(entry.get("message") or entry.get("content") or ""))
            timeline_items.append(f"""
            <div class="timeline-item">
                <div class="timeline-time">{timestamp}</div>
                <div class="timeline-message">{message}</div>
            </div>
            """)
        
        return f'<div class="timeline">{"".join(timeline_items)}</div>'
    
    def _format_duration(self, seconds: Optional[float]) -> str:
        """格式化秒数为可读字符串"""
        if not seconds:
            return "-"
        seconds = float(seconds)
        if seconds < 60:
            return f"{seconds:.2f}s"
        minutes, sec = divmod(seconds, 60)
        if minutes < 60:
            return f"{int(minutes)}m {sec:.0f}s"
        hours, minutes = divmod(minutes, 60)
        return f"{int(hours)}h {int(minutes)}m {sec:.0f}s"
    
    def _escape_html(self, text: str) -> str:
        """转义HTML特殊字符"""
        if not text:
            return ""
        return (text
                .replace("&", "&amp;")
                .replace("<", "&lt;")
                .replace(">", "&gt;")
                .replace('"', "&quot;")
                .replace("'", "&#x27;"))
    
    def save_report_to_minio(
        self,
        html_content: str,
        task_id: int,
        task_name: str
    ) -> str:
        """
        保存报告到MinIO
        
        Args:
            html_content: HTML报告内容
            task_id: 任务ID
            task_name: 任务名称
            
        Returns:
            MinIO对象路径
        """
        try:
            # 生成对象名称
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            object_name = f"reports/task_{task_id}_{timestamp}/index.html"
            
            # 上传到MinIO
            minio_path = minio_client.upload_file(
                file_data=html_content.encode('utf-8'),
                object_name=object_name,
                content_type="text/html"
            )
            
            logger.info(f"Report saved to MinIO: {minio_path}")
            return object_name
            
        except Exception as e:
            logger.error(f"Error saving report to MinIO: {e}")
            raise
    
    async def generate_and_save_report(
        self,
        test_results: Dict[str, Any],
        task_id: int,
        task_name: str,
        enable_gpt_analysis: bool = True
    ) -> str:
        """
        生成并保存报告
        
        Args:
            test_results: 测试结果数据
            task_id: 任务ID
            task_name: 任务名称
            enable_gpt_analysis: 是否启用GPT分析
            
        Returns:
            MinIO对象路径
        """
        # 生成HTML
        html_content = await self.generate_html_report(test_results, task_id, task_name, enable_gpt_analysis)
        
        # 保存到MinIO
        object_name = self.save_report_to_minio(html_content, task_id, task_name)
        
        return object_name


# 创建全局报告生成器实例
report_generator = CustomReportGenerator()



