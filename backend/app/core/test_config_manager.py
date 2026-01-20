"""
跨平台测试配置管理器
借鉴示例代码的配置化设计，适配到现有架构
"""
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, asdict
from enum import Enum
from loguru import logger

from app.models.project import PlatformEnum


@dataclass
class TestConfig:
    """
    测试配置数据类
    借鉴示例代码的设计，但适配到项目现有架构
    """
    platform: PlatformEnum
    target: str  # URL (web) 或 package (android/ios)
    credentials: Optional[Dict[str, str]] = None
    device_config: Optional[Dict[str, Any]] = None
    test_scenario: str = "功能测试"
    framework_preferences: Optional[List[str]] = None  # 偏好的测试框架列表
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典，用于存储到数据库"""
        return {
            "platform": self.platform.value,
            "target": self.target,
            "credentials": self.credentials or {},
            "device_config": self.device_config or {},
            "test_scenario": self.test_scenario,
            "framework_preferences": self.framework_preferences or []
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "TestConfig":
        """从字典创建配置"""
        return cls(
            platform=PlatformEnum(data["platform"]),
            target=data["target"],
            credentials=data.get("credentials"),
            device_config=data.get("device_config"),
            test_scenario=data.get("test_scenario", "功能测试"),
            framework_preferences=data.get("framework_preferences")
        )


class CrossPlatformTestConfigManager:
    """
    跨平台测试配置管理器
    借鉴示例代码的配置管理方式，但集成到现有项目架构
    """
    
    def __init__(self):
        """初始化配置管理器"""
        self.configs: List[TestConfig] = []
    
    def add_config(self, config: TestConfig) -> None:
        """
        添加测试配置
        
        Args:
            config: 测试配置对象
        """
        self.configs.append(config)
        logger.info(f"添加测试配置: {config.platform.value} - {config.target}")
    
    def get_configs_by_platform(self, platform: PlatformEnum) -> List[TestConfig]:
        """
        获取指定平台的所有配置
        
        Args:
            platform: 平台类型
            
        Returns:
            配置列表
        """
        return [config for config in self.configs if config.platform == platform]
    
    def get_all_configs(self) -> List[TestConfig]:
        """
        获取所有配置
        
        Returns:
            配置列表
        """
        return self.configs.copy()
    
    def to_project_config(self) -> Dict[str, Any]:
        """
        转换为项目配置格式（用于存储到Project.config字段）
        
        Returns:
            配置字典
        """
        return {
            "cross_platform_configs": [config.to_dict() for config in self.configs],
            "version": "1.0"
        }
    
    @classmethod
    def from_project_config(cls, project_config: Dict[str, Any]) -> "CrossPlatformTestConfigManager":
        """
        从项目配置创建管理器
        
        Args:
            project_config: 项目配置字典
            
        Returns:
            配置管理器实例
        """
        manager = cls()
        
        configs_data = project_config.get("cross_platform_configs", [])
        for config_data in configs_data:
            try:
                config = TestConfig.from_dict(config_data)
                manager.add_config(config)
            except Exception as e:
                logger.warning(f"加载配置失败: {e}")
                continue
        
        return manager
    
    def validate_configs(self) -> Dict[str, Any]:
        """
        验证所有配置的有效性
        
        Returns:
            验证结果
        """
        errors = []
        warnings = []
        
        for i, config in enumerate(self.configs):
            # 验证必需字段
            if not config.target:
                errors.append(f"配置 {i+1} ({config.platform.value}): 缺少target")
            
            # 验证平台特定字段
            if config.platform == PlatformEnum.WEB:
                if not config.target.startswith(("http://", "https://")):
                    warnings.append(f"配置 {i+1} (Web): target应该是URL格式")
            
            elif config.platform in [PlatformEnum.ANDROID, PlatformEnum.IOS]:
                if not config.device_config:
                    warnings.append(f"配置 {i+1} ({config.platform.value}): 建议提供device_config")
            
            # 验证凭据
            if config.credentials:
                if "username" not in config.credentials or "password" not in config.credentials:
                    warnings.append(f"配置 {i+1}: 凭据信息不完整")
        
        return {
            "valid": len(errors) == 0,
            "errors": errors,
            "warnings": warnings
        }
    
    def get_summary(self) -> Dict[str, Any]:
        """
        获取配置摘要
        
        Returns:
            摘要信息
        """
        platform_counts = {}
        for config in self.configs:
            platform = config.platform.value
            platform_counts[platform] = platform_counts.get(platform, 0) + 1
        
        return {
            "total_configs": len(self.configs),
            "platform_distribution": platform_counts,
            "has_credentials": sum(1 for c in self.configs if c.credentials),
            "has_device_config": sum(1 for c in self.configs if c.device_config)
        }




