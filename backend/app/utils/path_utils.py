"""
路径工具函数
用于统一处理相对路径和绝对路径的转换
"""
from pathlib import Path
from typing import Union
from loguru import logger


def resolve_screenshot_path(file_path: Union[str, Path]) -> Path:
    """
    解析截图文件路径，将相对路径转换为绝对路径
    
    Args:
        file_path: 文件路径（相对或绝对路径）
        
    Returns:
        绝对路径的Path对象
    """
    if not file_path:
        raise ValueError("file_path cannot be empty")
    
    path = Path(file_path)
    
    # 如果已经是绝对路径，直接返回
    if path.is_absolute():
        return path
    
    # 如果是相对路径，转换为绝对路径（基于backend目录）
    # 从当前文件位置向上找到backend目录
    # path_utils.py 在 app/utils/ 下，backend目录是其父目录的父目录
    backend_dir = Path(__file__).parent.parent.parent
    absolute_path = backend_dir / path
    
    return absolute_path


def resolve_screenshot_path_safe(file_path: Union[str, Path], log_warning: bool = True) -> Path:
    """
    安全地解析截图文件路径（不会抛出异常）
    
    Args:
        file_path: 文件路径（相对或绝对路径）
        log_warning: 是否记录警告日志
        
    Returns:
        绝对路径的Path对象，如果file_path为空则返回None
    """
    if not file_path:
        if log_warning:
            logger.warning("file_path is empty in resolve_screenshot_path_safe")
        return None
    
    try:
        return resolve_screenshot_path(file_path)
    except Exception as e:
        if log_warning:
            logger.warning(f"Failed to resolve path {file_path}: {e}")
        return None

