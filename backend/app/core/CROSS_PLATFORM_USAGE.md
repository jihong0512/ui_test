# 跨平台测试生成使用指南

本文档展示如何使用借鉴示例代码设计的新功能。

## 功能概述

借鉴示例代码的设计思路，我们添加了以下功能：

1. **跨平台测试配置管理器** (`test_config_manager.py`)
   - 借鉴示例代码的 `TestConfig` 设计
   - 支持多平台配置管理
   - 配置验证和摘要

2. **测试套件导出器** (`test_suite_exporter.py`)
   - 借鉴示例代码的文件保存方式
   - 支持按平台组织文件结构
   - 自动生成 README 和元数据

3. **增强的安全操作过滤器** (`safe_operation_filter.py`)
   - 借鉴示例代码的详细元素检查
   - 更全面的属性检查

4. **跨平台测试生成器** (`cross_platform_generator.py`)
   - 整合所有功能
   - 提供完整的生成和导出流程

## 使用示例

### 1. 创建测试配置

```python
from app.core.test_config_manager import TestConfig, CrossPlatformTestConfigManager
from app.models.project import PlatformEnum

# 创建配置管理器
config_manager = CrossPlatformTestConfigManager()

# 添加Web配置
web_config = TestConfig(
    platform=PlatformEnum.WEB,
    target="https://yourapp.com",
    credentials={"username": "test", "password": "test123"},
    test_scenario="登录流程测试",
    framework_preferences=["playwright", "selenium"]
)
config_manager.add_config(web_config)

# 添加Android配置
android_config = TestConfig(
    platform=PlatformEnum.ANDROID,
    target="com.yourapp.android",
    credentials={"username": "test", "password": "test123"},
    device_config={"deviceName": "Android Emulator"},
    test_scenario="功能测试",
    framework_preferences=["appium", "espresso"]
)
config_manager.add_config(android_config)

# 添加iOS配置
ios_config = TestConfig(
    platform=PlatformEnum.IOS,
    target="com.yourapp.ios",
    credentials={"username": "test", "password": "test123"},
    device_config={"udid": "DEVICE_UDID"},
    test_scenario="功能测试"
)
config_manager.add_config(ios_config)

# 验证配置
validation = config_manager.validate_configs()
print(f"配置有效: {validation['valid']}")
print(f"警告: {validation['warnings']}")
```

### 2. 生成跨平台测试套件

```python
from app.core.cross_platform_generator import cross_platform_generator

# 获取所有配置
configs = config_manager.get_all_configs()

# 生成并导出测试套件
result = await cross_platform_generator.generate_and_export(
    configs=configs,
    suite_name="my_cross_platform_suite",
    project_id=1,
    export_to_file=True
)

if result["success"]:
    print("✅ 测试套件生成成功!")
    print(f"📁 导出文件: {result['exported_files']}")
    print(f"📊 摘要: {result['summary']}")
else:
    print(f"❌ 生成失败: {result['errors']}")
```

### 3. 单独导出测试套件

```python
from app.utils.test_suite_exporter import test_suite_exporter

# 假设已有测试套件数据
test_suite = {
    "web": {
        "playwright": "# Playwright测试代码...",
        "selenium": "# Selenium测试代码...",
        "business_flows": "# 业务流程测试..."
    },
    "android": {
        "appium": "# Appium测试代码...",
        "espresso": "# Espresso测试代码...",
        "ui_automator": "# UiAutomator测试代码..."
    }
}

# 导出
exported_files = await test_suite_exporter.export_cross_platform_suite(
    test_suite=test_suite,
    suite_name="my_test_suite",
    project_id=1
)

print(f"导出完成! 文件位置: {exported_files['readme']}")
```

### 4. 使用增强的安全过滤器

```python
from app.services.safe_operation_filter import safe_operation_filter

# 检查元素是否应该跳过
element_info = {
    "text": "退出登录",
    "id": "logout-btn",
    "className": "btn-danger",
    "href": "/logout"
}

should_skip = await safe_operation_filter.should_skip_operation(
    element_info=element_info,
    platform="web",
    current_context="用户已登录"
)

if should_skip:
    print("🚫 跳过破坏性操作")
else:
    print("✅ 安全操作，可以执行")
```

## 与现有架构的集成

### 保存配置到项目

```python
from app.models.project import Project
from sqlalchemy.ext.asyncio import AsyncSession

# 创建配置管理器并添加配置
config_manager = CrossPlatformTestConfigManager()
# ... 添加配置 ...

# 转换为项目配置格式
project_config = config_manager.to_project_config()

# 保存到项目
project = await db.get(Project, project_id)
project.config = project_config
await db.commit()
```

### 从项目加载配置

```python
# 从项目加载配置
project = await db.get(Project, project_id)
if project.config:
    config_manager = CrossPlatformTestConfigManager.from_project_config(project.config)
    configs = config_manager.get_all_configs()
```

## 文件结构

导出的测试套件文件结构：

```
generated_test_suites/
└── my_cross_platform_suite_20240101_120000/
    ├── web/
    │   ├── test_playwright.py
    │   ├── test_selenium.py
    │   └── business_flows.py
    ├── android/
    │   ├── test_appium.py
    │   ├── espresso_tests.kt
    │   ├── uiautomator_tests.java
    │   └── business_flows.py
    ├── ios/
    │   ├── test_appium.py
    │   ├── xcuitest_tests.swift
    │   └── business_flows.py
    ├── cross_platform/
    │   └── consistency_tests.py
    ├── README.md
    └── metadata.json
```

## 主要改进点

1. **配置化设计**：借鉴示例代码的 `TestConfig` 设计，使配置更加结构化和类型安全
2. **文件组织**：借鉴示例代码的文件保存方式，按平台组织测试文件
3. **详细检查**：增强安全过滤器，检查更多元素属性
4. **完整流程**：提供从配置到生成的完整流程

## 注意事项

1. 配置中的凭据信息应该加密存储
2. 导出的文件包含敏感信息，需要妥善保管
3. 测试套件生成需要实际的元素数据，目前是简化实现
4. 建议在CI/CD环境中使用这些功能




