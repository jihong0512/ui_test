"""
Celery应用配置
"""
from celery import Celery
from celery.schedules import crontab
from app.core.config import settings

# 统一的任务优先级配置（数字越大优先级越高，Redis broker 支持0-9）
ANALYSIS_TASK_PRIORITY = 3      # 截图解析：中低优先级，避免阻塞生成/执行
GENERATION_TASK_PRIORITY = 7    # 脚本生成：较高优先级
EXECUTION_TASK_PRIORITY = 9     # 脚本执行：最高优先级

# 创建Celery应用
celery_app = Celery(
    "uitest",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=[
        "app.tasks.test_execution",
        "app.tasks.scheduled_tasks",
        "app.tasks.screenshot_crawl",
        # 统一使用场景化脚本生成任务实现
        "app.tasks.script_generation_tasks",
        "app.tasks.screenshot_analysis",
        "app.tasks.debug_task",
        "app.tasks.cache_tasks",
        "app.tasks.batch_operation_tasks",
    ]
)

# 配置Celery任务路由，将不同类型任务分配到不同队列
# 这样可以避免截图分析任务阻塞脚本生成和测试执行任务
celery_app.conf.task_routes = {
    # 截图分析任务 -> analysis队列（可以慢速处理）
    "app.tasks.screenshot_analysis.*": {"queue": "analysis"},
    # 脚本生成任务 -> generation队列（高优先级）
    "generate_test_scripts_from_screenshots": {"queue": "generation"},
    "app.tasks.script_generation_tasks.*": {"queue": "generation"},
    # 测试执行任务 -> execution队列（高优先级）
    "app.tasks.test_execution.*": {"queue": "execution"},
    # 调试任务 -> execution队列
    "app.tasks.debug_task.*": {"queue": "execution"},
    # 截图爬取任务 -> crawl队列
    "app.tasks.screenshot_crawl.*": {"queue": "crawl"},
    # 定时任务 -> default队列
    "app.tasks.scheduled_tasks.*": {"queue": "default"},
    # 缓存刷新与批量操作 -> default队列，低优先级后台处理
    "app.tasks.cache_tasks.*": {"queue": "default"},
    "app.tasks.batch_operation_tasks.*": {"queue": "default"},
}

# 配置Celery
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="Asia/Shanghai",
    enable_utc=True,
    task_track_started=True,
    # 默认任务超时配置（用于脚本生成等任务）
    task_time_limit=600,  # 10分钟硬超时
    task_soft_time_limit=540,  # 9分钟软超时
    worker_prefetch_multiplier=1,
    worker_max_tasks_per_child=1000,
    # 设置默认队列优先级（数字越大优先级越高）
    task_default_queue="default",
    task_default_exchange="default",
    task_default_routing_key="default",
    task_queue_max_priority=10,
    task_default_priority=5,
)

# 定时任务配置
celery_app.conf.beat_schedule = {
    "check-scheduled-tasks": {
        "task": "app.tasks.scheduled_tasks.check_scheduled_tasks",
        "schedule": crontab(minute="*/5"),  # 每5分钟检查一次
    },
    "check-stuck-tasks": {
        "task": "app.tasks.scheduled_tasks.check_stuck_tasks",
        "schedule": crontab(minute="*/10"),  # 每10分钟检查一次卡住的任务
    },
}
