#!/usr/bin/env python
"""
Seed helper for generating demo test tasks and reports.
"""
import asyncio
import logging
import random
import shutil
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Sequence

from sqlalchemy import delete, select

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.append(str(BACKEND_DIR))

from app.core.database import AsyncSessionLocal, engine
from app.models.project import PlatformEnum, Project
from app.models.test_report import TestReport
from app.models.test_task import ExecutionType, TaskStatus, TestTask

logging.basicConfig(level=logging.INFO, format="[%(levelname)s] %(message)s")
logger = logging.getLogger("seed_test_tasks")

REPORT_RELATIVE_DIR = Path("test_reports") / "seeded_reports"
REPORT_OUTPUT_DIR = BACKEND_DIR / REPORT_RELATIVE_DIR


async def ensure_projects(session) -> Dict[PlatformEnum, Project]:
    """Ensure at least one project exists per platform."""
    projects: Dict[PlatformEnum, Project] = {}
    for platform in PlatformEnum:
        result = await session.execute(
            select(Project).where(Project.platform == platform.value).limit(1)
        )
        project = result.scalar_one_or_none()
        if not project:
            project = Project(
                name=f"Demo {platform.value.title()} 项目",
                description="自动生成的示例项目，用于演示测试任务与报告。",
                platform=platform.value,
            )
            session.add(project)
            await session.flush()
            logger.info(f"Created demo project for platform={platform.value}")
        projects[platform] = project
    return projects


async def cleanup_existing_seed_data(session):
    """Remove previous seeded tasks/reports to avoid duplicates."""
    like_pattern = f"%{REPORT_RELATIVE_DIR.as_posix()}%"
    result = await session.execute(
        select(TestReport.task_id).where(TestReport.report_path.like(like_pattern))
    )
    task_ids = [task_id for (task_id,) in result.all()]
    if not task_ids:
        return
    
    await session.execute(delete(TestReport).where(TestReport.task_id.in_(task_ids)))
    await session.execute(delete(TestTask).where(TestTask.id.in_(task_ids)))
    await session.commit()
    logger.info(f"Removed {len(task_ids)} previously seeded tasks")


def generate_test_cases(
    platform: PlatformEnum,
    rng: random.Random,
    base_case_id: int,
) -> List[Dict]:
    """Generate synthetic test case results for a platform."""
    cases: List[Dict] = []
    case_count = rng.randint(4, 6)
    for idx in range(case_count):
        status = rng.choices(
            ["passed", "failed", "skipped"],
            weights=[0.58, 0.3, 0.12],
            k=1,
        )[0]
        case_id = base_case_id + idx
        duration = round(rng.uniform(35.0, 280.0), 2)
        error = ""
        error_trace = ""
        attachments: List[Dict] = []
        gpt_analysis = None
        
        if status == "failed":
            error = f"{platform.value.upper()} 用例断言失败 - 第 {idx + 1} 步骤返回异常状态。"
            error_trace = (
                "Traceback (most recent call last):\n"
                f"  File \"test_{platform.value}_flow.py\", line {20 + idx}, in test_flow\n"
                "    assert response.status_code == 200\n"
                "AssertionError: 响应码不是预期的 200"
            )
            attachments.append({
                "name": f"{platform.value.title()} 失败截图 {idx + 1}",
                "source": f"https://placehold.co/640x360?text={platform.value.upper()}+FAIL+{idx + 1}",
                "type": "image/png",
            })
            gpt_analysis = {
                "available": True,
                "failure_reason": "接口返回异常，导致断言失败。",
                "suggestions": [
                    "确认测试环境的依赖服务是否可用。",
                    "在断言前增加重试或更详细的日志。"
                ],
                "optimized_script": None,
                "analysis_details": "疑似由于测试环境波动，接口响应错误。"
            }
        elif status == "skipped":
            error = "前置条件不足，自动跳过执行。"
        
        cases.append({
            "id": case_id,
            "name": f"{platform.value.upper()} 场景用例 #{idx + 1}",
            "status": status,
            "duration": duration,
            "error": error,
            "error_trace": error_trace,
            "attachments": attachments,
            "gpt_analysis": gpt_analysis,
        })
    return cases


def summarize_cases(cases: List[Dict]) -> Dict[str, float]:
    total = len(cases)
    passed = sum(1 for c in cases if c["status"] == "passed")
    failed = sum(1 for c in cases if c["status"] == "failed")
    skipped = sum(1 for c in cases if c["status"] == "skipped")
    duration = round(sum(c["duration"] for c in cases), 2)
    return {
        "total": total,
        "passed": passed,
        "failed": failed,
        "skipped": skipped,
        "duration": duration,
    }


def build_execution_log(task_name: str, start_time: datetime, summary: Dict[str, float]) -> str:
    lines = [
        f"[{(start_time - timedelta(minutes=5)).isoformat()}] 任务 {task_name} 已创建并进入队列",
        f"[{(start_time - timedelta(minutes=1)).isoformat()}] 正在分配测试设备",
        f"[{start_time.isoformat()}] 开始执行测试用例，预计耗时 {summary['duration']} 秒",
        f"[{(start_time + timedelta(minutes=1)).isoformat()}] 用例运行中，已通过 {summary['passed']} 个",
        f"[{(start_time + timedelta(minutes=2)).isoformat()}] 检测到 {summary['failed']} 个失败用例，正在收集日志",
        f"[{(start_time + timedelta(minutes=3)).isoformat()}] 所有用例执行完毕，生成测试报告",
        f"[{(start_time + timedelta(minutes=4)).isoformat()}] 报告生成完成，准备通知用户",
    ]
    return "\n".join(lines)


def build_html_report(task_id: int, task_name: str, summary: Dict[str, float], cases: List[Dict], execution_log: str) -> str:
    """Generate a lightweight HTML report."""
    case_html_parts = []
    for case in cases:
        attachments_html = ""
        if case.get("attachments"):
            attachment_cards = []
            for att in case["attachments"]:
                img_tag = ""
                if att.get("type", "").startswith("image"):
                    img_tag = f'<img src="{att["source"]}" alt="{att["name"]}" style="max-width:260px;border:1px solid #eee;border-radius:4px;">'
                attachment_cards.append(
                    f'<div style="margin-right:16px;margin-bottom:12px;"><strong>{att["name"]}</strong><div>{img_tag}</div></div>'
                )
            attachments_html = "<div style='display:flex;flex-wrap:wrap;margin-top:8px;'>" + "".join(attachment_cards) + "</div>"
        
        error_html = ""
        if case.get("error"):
            error_html = f"""
            <div style="margin-top:8px;background:#fff4f4;border-left:4px solid #ff7875;padding:8px 12px;">
                <strong>错误信息:</strong>
                <pre style="white-space:pre-wrap;font-size:13px;">{case['error']}</pre>
                {f"<pre style='white-space:pre-wrap;font-size:12px;color:#555;'>{case['error_trace']}</pre>" if case.get("error_trace") else ""}
            </div>
            """
        
        case_html_parts.append(f"""
        <div style="border:1px solid #f0f0f0;border-radius:8px;padding:12px;margin-bottom:12px;">
            <div style="display:flex;justify-content:space-between;">
                <strong>{case['name']}</strong>
                <span style="text-transform:uppercase;color:#1890ff;">{case['status']}</span>
            </div>
            <div>耗时: {case['duration']}s</div>
            {error_html}
            {attachments_html}
        </div>
        """)
    
    log_html = f"<pre style='white-space:pre-wrap;background:#f5f5f5;padding:12px;border-radius:6px;'>{execution_log}</pre>"
    
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8" />
    <title>{task_name} - 测试报告</title>
    <style>
        body {{
            font-family: -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,"Helvetica Neue",Arial,sans-serif;
            background:#fafafa;
            padding:24px;
            color:#333;
        }}
        .card {{
            background:#fff;
            border-radius:12px;
            padding:24px;
            box-shadow:0 10px 30px rgba(0,0,0,0.08);
            max-width:960px;
            margin:0 auto;
        }}
        .summary-grid {{
            display:grid;
            grid-template-columns: repeat(4, 1fr);
            gap:12px;
            margin-top:12px;
        }}
        .summary-item {{
            background:#f7f9fc;
            border-radius:10px;
            padding:12px;
            text-align:center;
        }}
        .section-title {{
            margin-top:32px;
            margin-bottom:12px;
            font-size:18px;
        }}
    </style>
</head>
<body>
    <div class="card">
        <h1>测试执行报告</h1>
        <p>任务名称: {task_name}</p>
        <p>任务ID: {task_id}</p>
        <div class="summary-grid">
            <div class="summary-item"><div>总用例</div><strong>{summary['total']}</strong></div>
            <div class="summary-item"><div>通过</div><strong style="color:#52c41a;">{summary['passed']}</strong></div>
            <div class="summary-item"><div>失败</div><strong style="color:#ff4d4f;">{summary['failed']}</strong></div>
            <div class="summary-item"><div>跳过</div><strong>{summary['skipped']}</strong></div>
        </div>
        <div class="section-title">测试用例详情</div>
        {''.join(case_html_parts)}
        <div class="section-title">执行日志</div>
        {log_html}
    </div>
</body>
</html>"""


TASK_BLUEPRINTS: Dict[PlatformEnum, Sequence[Dict]] = {
    PlatformEnum.WEB: [
        {"name": "Web 登录链路回归 1119_0718", "case_base": 10160, "days_ago": 1, "hour_offset": 4},
        {"name": "Web 购物下单冒烟 1118_0610", "case_base": 20160, "days_ago": 2, "hour_offset": 6},
        {"name": "Web 支付结果巡检 1117_0535", "case_base": 30160, "days_ago": 3, "hour_offset": 4},
        {"name": "Web 商品详情压测 1116_0420", "case_base": 40160, "days_ago": 4, "hour_offset": 3},
        {"name": "Web 搜索联想验证 1115_0330", "case_base": 50160, "days_ago": 5, "hour_offset": 2},
    ],
    PlatformEnum.ANDROID: [
        {"name": "Android 登录回归 1119_0408", "case_base": 10150, "days_ago": 1, "hour_offset": 5},
        {"name": "Android 消息推送巡检 1118_0318", "case_base": 20150, "days_ago": 2, "hour_offset": 5},
        {"name": "Android 支付链路冒烟 1117_0213", "case_base": 30150, "days_ago": 3, "hour_offset": 3},
        {"name": "Android 直播互动巡检 1116_0208", "case_base": 40150, "days_ago": 4, "hour_offset": 4},
        {"name": "Android 运动记录验证 1115_0308", "case_base": 50150, "days_ago": 5, "hour_offset": 3},
    ],
    PlatformEnum.IOS: [
        {"name": "iOS 登录链路回归 1119_0218", "case_base": 10174, "days_ago": 1, "hour_offset": 4},
        {"name": "iOS 消息通知巡检 1118_0313", "case_base": 20174, "days_ago": 2, "hour_offset": 4},
        {"name": "iOS 购物流程冒烟 1117_0513", "case_base": 30174, "days_ago": 3, "hour_offset": 5},
        {"name": "iOS 支付确认巡检 1116_0213", "case_base": 40174, "days_ago": 4, "hour_offset": 2},
        {"name": "iOS 直播互动回归 1115_0613", "case_base": 50174, "days_ago": 5, "hour_offset": 6},
    ],
}


async def seed_demo_tasks():
    if REPORT_OUTPUT_DIR.exists():
        shutil.rmtree(REPORT_OUTPUT_DIR)
    REPORT_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    
    async with AsyncSessionLocal() as session:
        await cleanup_existing_seed_data(session)
        projects = await ensure_projects(session)
        
        created_tasks = []
        base_time = datetime.utcnow()
        
        for platform in PlatformEnum:
            blueprints = TASK_BLUEPRINTS.get(platform, [])
            if not blueprints:
                continue
            for idx, blueprint in enumerate(blueprints):
                task_name = blueprint["name"]
                rng = random.Random(f"{platform.value}-{idx}")
                cases = generate_test_cases(platform, rng, blueprint["case_base"])
                summary = summarize_cases(cases)
                
                started_at = base_time - timedelta(
                    days=blueprint.get("days_ago", idx + 1),
                    hours=blueprint.get("hour_offset", 3),
                )
                completed_at = started_at + timedelta(seconds=summary["duration"]) + timedelta(minutes=2)
                execution_log = build_execution_log(task_name, started_at, summary)
                
                task = TestTask(
                    name=task_name,
                    project_id=projects[platform].id,
                    platform=platform.value,
                    test_case_ids=[case["id"] for case in cases],
                    execution_type=ExecutionType.IMMEDIATE,
                    device_type=platform.value,
                    execution_log=execution_log,
                    status=TaskStatus.COMPLETED,
                    progress=100,
                    result=summary,
                    started_at=started_at,
                    completed_at=completed_at,
                    created_at=started_at - timedelta(minutes=10),
                    updated_at=completed_at,
                )
                session.add(task)
                await session.flush()
                
                html_content = build_html_report(task.id, task.name, summary, cases, execution_log)
                report_relative_path = REPORT_RELATIVE_DIR / f"task_{task.id}.html"
                report_full_path = BACKEND_DIR / report_relative_path
                report_full_path.parent.mkdir(parents=True, exist_ok=True)
                report_full_path.write_text(html_content, encoding="utf-8")
                
                report = TestReport(
                    task_id=task.id,
                    report_type="local_html",
                    report_path=str(report_relative_path.as_posix()),
                    summary=summary,
                    total_tests=summary["total"],
                    passed_tests=summary["passed"],
                    failed_tests=summary["failed"],
                    skipped_tests=summary["skipped"],
                    duration=summary["duration"],
                )
                session.add(report)
                created_tasks.append(task)
        
        await session.commit()
        logger.info("已创建 %s 条示例测试任务及报告", len(created_tasks))
    
    await engine.dispose()


def main():
    asyncio.run(seed_demo_tasks())


if __name__ == "__main__":
    main()

