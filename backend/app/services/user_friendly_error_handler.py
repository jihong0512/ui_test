"""
用户友好的错误处理器
将技术错误转换为用户可理解的消息
"""
from typing import Dict, Any, Optional
from fastapi import HTTPException
from loguru import logger
import re


class UserFriendlyErrorHandler:
    """用户友好的错误处理器"""
    
    def __init__(self):
        # 错误消息映射
        self.error_messages = {
            # 数据库相关
            "database": {
                "connection": "数据库连接失败，请稍后重试",
                "timeout": "数据库操作超时，请稍后重试",
                "constraint": "数据冲突，请检查输入数据",
                "not_found": "请求的数据不存在"
            },
            # 网络相关
            "network": {
                "timeout": "网络请求超时，请检查网络连接",
                "connection": "无法连接到服务器，请检查网络设置",
                "refused": "服务器拒绝连接，请稍后重试"
            },
            # 认证相关
            "authentication": {
                "invalid": "用户名或密码错误",
                "expired": "登录已过期，请重新登录",
                "required": "请先登录",
                "forbidden": "没有权限执行此操作"
            },
            # 测试相关
            "test": {
                "not_found": "测试用例不存在",
                "execution_failed": "测试执行失败，请查看详细日志",
                "timeout": "测试执行超时，请检查测试用例或系统性能",
                "invalid_script": "测试脚本格式错误，请检查脚本内容"
            },
            # 文件相关
            "file": {
                "not_found": "文件不存在",
                "too_large": "文件大小超过限制",
                "invalid_format": "文件格式不支持",
                "upload_failed": "文件上传失败，请重试"
            }
        }
        
        # 错误模式匹配
        self.error_patterns = [
            (r"connection.*refused", "network", "refused"),
            (r"timeout", "network", "timeout"),
            (r"not found", "test", "not_found"),
            (r"invalid.*script", "test", "invalid_script"),
            (r"authentication.*failed", "authentication", "invalid"),
            (r"permission.*denied", "authentication", "forbidden"),
            (r"database.*connection", "database", "connection"),
            (r"constraint.*violation", "database", "constraint"),
        ]
    
    def format_error(
        self,
        error: Exception,
        include_technical: bool = False
    ) -> Dict[str, Any]:
        """
        格式化错误信息
        
        Args:
            error: 异常对象
            include_technical: 是否包含技术细节
            
        Returns:
            格式化后的错误信息
        """
        error_str = str(error).lower()
        error_type = type(error).__name__
        
        # 尝试匹配错误模式
        category = None
        subcategory = None
        
        for pattern, cat, subcat in self.error_patterns:
            if re.search(pattern, error_str, re.IGNORECASE):
                category = cat
                subcategory = subcat
                break
        
        # 获取用户友好的消息
        user_message = self._get_user_message(category, subcategory, error)
        
        # 获取解决建议
        suggestions = self._get_suggestions(category, subcategory, error)
        
        # 构建响应
        response = {
            "user_message": user_message,
            "error_code": f"{category}_{subcategory}" if category and subcategory else "unknown_error",
            "suggestions": suggestions,
            "help_link": self._get_help_link(category, subcategory)
        }
        
        # 如果需要，添加技术细节
        if include_technical:
            response["technical_details"] = {
                "error_type": error_type,
                "error_message": str(error),
                "traceback": self._get_traceback(error)
            }
        
        return response
    
    def _get_user_message(
        self,
        category: Optional[str],
        subcategory: Optional[str],
        error: Exception
    ) -> str:
        """获取用户友好的消息"""
        if category and subcategory:
            messages = self.error_messages.get(category, {})
            if subcategory in messages:
                return messages[subcategory]
        
        # 默认消息
        error_str = str(error)
        if "not found" in error_str.lower():
            return "请求的资源不存在"
        elif "timeout" in error_str.lower():
            return "操作超时，请稍后重试"
        elif "permission" in error_str.lower() or "forbidden" in error_str.lower():
            return "没有权限执行此操作"
        elif "connection" in error_str.lower():
            return "连接失败，请检查网络设置"
        else:
            return "操作失败，请稍后重试或联系管理员"
    
    def _get_suggestions(
        self,
        category: Optional[str],
        subcategory: Optional[str],
        error: Exception
    ) -> list:
        """获取解决建议"""
        suggestions = []
        
        if category == "network":
            suggestions.extend([
                "检查网络连接是否正常",
                "确认服务器是否可访问",
                "稍后重试"
            ])
        elif category == "authentication":
            suggestions.extend([
                "检查用户名和密码是否正确",
                "尝试重新登录",
                "联系管理员检查账户状态"
            ])
        elif category == "test":
            suggestions.extend([
                "检查测试用例是否存在",
                "查看测试执行日志",
                "验证测试脚本格式是否正确"
            ])
        elif category == "database":
            suggestions.extend([
                "稍后重试",
                "检查输入数据是否正确",
                "联系管理员"
            ])
        else:
            suggestions.append("请稍后重试或联系技术支持")
        
        return suggestions
    
    def _get_help_link(
        self,
        category: Optional[str],
        subcategory: Optional[str]
    ) -> Optional[str]:
        """获取帮助链接"""
        help_links = {
            "network": "/docs/troubleshooting/network",
            "authentication": "/docs/troubleshooting/auth",
            "test": "/docs/troubleshooting/test",
            "database": "/docs/troubleshooting/database"
        }
        return help_links.get(category) if category else None
    
    def _get_traceback(self, error: Exception) -> Optional[str]:
        """获取堆栈跟踪（仅用于调试）"""
        import traceback
        try:
            return traceback.format_exc()
        except:
            return None
    
    def create_http_exception(
        self,
        error: Exception,
        status_code: int = 500,
        include_technical: bool = False
    ) -> HTTPException:
        """
        创建HTTP异常
        
        Args:
            error: 异常对象
            status_code: HTTP状态码
            include_technical: 是否包含技术细节
            
        Returns:
            HTTPException对象
        """
        error_info = self.format_error(error, include_technical)
        
        detail = {
            "message": error_info["user_message"],
            "error_code": error_info["error_code"],
            "suggestions": error_info["suggestions"]
        }
        
        if include_technical and "technical_details" in error_info:
            detail["technical_details"] = error_info["technical_details"]
        
        return HTTPException(
            status_code=status_code,
            detail=detail
        )


# 全局实例
user_friendly_error_handler = UserFriendlyErrorHandler()

