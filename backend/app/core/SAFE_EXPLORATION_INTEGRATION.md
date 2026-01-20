# 安全探索策略集成文档

本文档说明如何借鉴示例代码的安全探索策略，并整合到现有架构中。

## 借鉴的功能

### 1. SafeExplorationStrategy（安全探索策略）

**借鉴点：**
- 会话状态管理（`is_logged_in`, `visited_safe_pages`, `skipped_destructive_operations`）
- 安全浏览模式（只探索安全功能，跳过危险操作）
- BFS遍历算法（深度限制，避免无限循环）
- 登录状态检测和恢复机制
- 页面安全性判断（基于关键词和LLM）

**实现位置：** `backend/app/core/safe_exploration_strategy.py`

**主要方法：**
- `explore_safely()` - 安全探索主流程
- `_safe_login()` - 安全登录流程
- `_safe_browsing()` - 安全浏览模式
- `_is_safe_page()` - 页面安全性判断
- `_discover_safe_links()` - 发现安全链接

### 2. 安全测试增强器

**借鉴点：**
- 会话保持装饰器
- 登录状态验证
- 安全恢复配置
- 安全操作白名单/黑名单

**实现位置：** `backend/app/core/safe_test_enhancer.py`

**主要方法：**
- `enhance_test_safety()` - 增强测试安全性
- `add_session_preservation()` - 添加会话保持
- `add_login_verification()` - 添加登录验证
- `add_safety_recovery()` - 添加安全恢复配置

### 3. 执行引擎集成

**借鉴点：**
- 在执行引擎中集成安全探索模式
- 支持传统模式和安全探索模式切换
- 记录跳过的危险操作

**实现位置：** `backend/app/core/execution_engine.py`

**主要改进：**
- 添加 `safe_exploration` 属性
- 在 `_execute_web_task()` 中集成安全探索
- 支持配置开关 `safe_exploration`

### 4. 跨平台生成器增强

**借鉴点：**
- 整合安全探索到测试生成流程
- 自动增强生成的测试代码安全性
- 记录安全探索摘要

**实现位置：** `backend/app/core/cross_platform_generator.py`

**主要改进：**
- `generate_cross_platform_tests()` 支持安全探索参数
- `_get_elements_data_safely()` 使用安全探索获取元素
- 自动应用安全增强

## 与现有架构的整合

### 1. 与 SafeOperationFilter 的整合

安全探索策略使用现有的 `SafeOperationFilter` 来过滤危险操作：

```python
from app.services.safe_operation_filter import safe_operation_filter

# 在安全探索中使用
should_skip = await self.filter.should_skip_operation(
    element, platform, context
)
```

### 2. 与执行引擎的整合

执行引擎可以选择使用安全探索模式：

```python
# 在配置中启用
config = {
    'safe_exploration': True,
    'max_depth': 3,
    'max_pages': 30
}
```

### 3. 与测试生成器的整合

测试生成器自动应用安全增强：

```python
# 生成测试时自动增强
test_suite = await cross_platform_generator.generate_cross_platform_tests(
    configs=configs,
    use_safe_exploration=True,
    enhance_safety=True
)
```

## 使用示例

### 基本使用

```python
from app.core.safe_exploration_strategy import safe_exploration_strategy
from app.services.web_automation import web_automation_service

# 使用安全探索
result = await safe_exploration_strategy.explore_safely(
    platform_handler=web_automation_service,
    start_url="https://example.com",
    credentials={"username": "test", "password": "test123"},
    max_depth=3,
    max_pages=30
)

print(f"访问了 {len(result['visited_pages'])} 个安全页面")
print(f"跳过了 {len(result['skipped_operations'])} 个危险操作")
```

### 在测试生成中使用

```python
from app.core.cross_platform_generator import cross_platform_generator
from app.core.test_config_manager import TestConfig
from app.models.project import PlatformEnum

# 创建配置
config = TestConfig(
    platform=PlatformEnum.WEB,
    target="https://example.com",
    credentials={"username": "test", "password": "test123"}
)

# 生成安全测试套件
test_suite = await cross_platform_generator.generate_cross_platform_tests(
    configs=[config],
    use_safe_exploration=True,
    enhance_safety=True
)

# 查看安全摘要
print(test_suite['safety_summary'])
```

### 增强现有测试代码

```python
from app.core.safe_test_enhancer import safe_test_enhancer

# 增强测试代码
enhanced = await safe_test_enhancer.enhance_test_safety(
    test_suite={'test_cases': original_test_code},
    platform='web'
)

# 获取增强后的代码
safe_test_code = enhanced['test_cases']
```

## 主要改进点

### 1. 架构适配

- **不照搬代码**：根据现有架构调整实现
- **复用现有组件**：使用 `SafeOperationFilter`、执行引擎等
- **保持一致性**：遵循项目的代码风格和设计模式

### 2. 功能增强

- **更全面的元素检查**：检查更多元素属性（className, name, label, value, aria-label等）
- **智能判断**：结合规则过滤和LLM判断
- **会话管理**：完整的登录状态管理和恢复机制

### 3. 可配置性

- **灵活开关**：可以启用/禁用安全探索模式
- **参数可调**：深度、页面数等参数可配置
- **平台适配**：支持Web、Android、iOS

## 注意事项

1. **LLM成本**：LLM判断会增加成本，建议只在必要时使用
2. **性能影响**：安全探索会增加遍历时间，但提高了安全性
3. **误判可能**：某些安全操作可能被误判为危险，需要人工审核
4. **平台差异**：不同平台的安全检查逻辑可能不同

## 未来改进

1. **学习机制**：记录误判情况，优化判断规则
2. **自定义规则**：允许用户自定义安全/危险操作规则
3. **性能优化**：优化BFS遍历算法，减少重复访问
4. **更智能的恢复**：改进会话恢复机制，支持更复杂的场景




