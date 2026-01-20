"""
日志高亮工具
用于在关键操作完成时显示醒目的标记
"""
from loguru import logger
from typing import Optional


def log_success(message: str, emoji: str = "✅", color: str = "green"):
    """
    记录成功操作（绿色高亮）
    
    Args:
        message: 消息内容
        emoji: 表情符号
        color: 颜色（green/red/yellow等）
    """
    # 使用loguru的颜色标记
    colored_message = f"<{color}><bold>{emoji} {message}</bold></{color}>"
    logger.info(colored_message)


def log_error_highlight(message: str, emoji: str = "❌", color: str = "red"):
    """
    记录错误操作（红色高亮）
    
    Args:
        message: 消息内容
        emoji: 表情符号
        color: 颜色
    """
    colored_message = f"<{color}><bold>{emoji} {message}</bold></{color}>"
    logger.error(colored_message)


def log_warning_highlight(message: str, emoji: str = "⚠️", color: str = "yellow"):
    """
    记录警告操作（黄色高亮）
    
    Args:
        message: 消息内容
        emoji: 表情符号
        color: 颜色
    """
    colored_message = f"<{color}><bold>{emoji} {message}</bold></{color}>"
    logger.warning(colored_message)


def log_info_highlight(message: str, emoji: str = "ℹ️", color: str = "cyan"):
    """
    记录信息操作（青色高亮）
    
    Args:
        message: 消息内容
        emoji: 表情符号
        color: 颜色
    """
    colored_message = f"<{color}><bold>{emoji} {message}</bold></{color}>"
    logger.info(colored_message)


def log_screenshot_analysis_complete(screenshot_id: int, success: bool = True, error: Optional[str] = None):
    """
    记录截图分析完成状态
    
    Args:
        screenshot_id: 截图ID
        success: 是否成功
        error: 错误信息（如果失败）
    """
    if success:
        log_success(f"截图分析完成 | Screenshot ID: {screenshot_id} | 状态: 成功")
    else:
        log_error_highlight(f"截图分析失败 | Screenshot ID: {screenshot_id} | 错误: {error or '未知错误'}")


def log_script_generation_complete(task_id: int, test_case_count: int = 0, success: bool = True, error: Optional[str] = None):
    """
    记录脚本生成完成状态
    
    Args:
        task_id: 任务ID
        test_case_count: 生成的测试用例数量
        success: 是否成功
        error: 错误信息（如果失败）
    """
    if success:
        log_success(f"测试脚本生成完成 | Task ID: {task_id} | 生成测试用例数: {test_case_count}")
    else:
        log_error_highlight(f"测试脚本生成失败 | Task ID: {task_id} | 错误: {error or '未知错误'}")


def log_ai_agent_output(agent_name: str, output: str, success: bool = True):
    """
    记录AI智能体输出结果
    
    Args:
        agent_name: 智能体名称
        output: 输出内容（摘要）
        success: 是否成功
    """
    if success:
        # 截取前100个字符作为摘要
        summary = output[:100] + "..." if len(output) > 100 else output
        log_info_highlight(f"AI智能体输出 | {agent_name} | 结果: {summary}")
    else:
        log_error_highlight(f"AI智能体输出失败 | {agent_name} | 错误: {output}")


def log_task_status(task_name: str, task_id: Optional[int] = None, status: str = "完成", success: bool = True):
    """
    记录任务状态
    
    Args:
        task_name: 任务名称
        task_id: 任务ID
        status: 状态描述
        success: 是否成功
    """
    task_info = f"{task_name}"
    if task_id:
        task_info += f" | ID: {task_id}"
    task_info += f" | 状态: {status}"
    
    if success:
        log_success(task_info)
    else:
        log_error_highlight(task_info)


def log_database_operation(operation: str, entity: str, entity_id: Optional[int] = None, success: bool = True, error: Optional[str] = None):
    """
    记录数据库操作
    
    Args:
        operation: 操作类型（CREATE/UPDATE/DELETE等）
        entity: 实体类型
        entity_id: 实体ID
        success: 是否成功
        error: 错误信息
    """
    info = f"数据库操作 | {operation} | {entity}"
    if entity_id:
        info += f" | ID: {entity_id}"
    
    if success:
        log_success(info)
    else:
        log_error_highlight(f"{info} | 错误: {error or '未知错误'}")

