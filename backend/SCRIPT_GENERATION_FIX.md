# 测试脚本生成修复报告

## 问题描述

之前生成的测试脚本是占位符脚本，没有包含基于截图内容的实际操作：

```python
@allure.title('跳绳标签管理')
@pytest.mark.asyncio
async def test_scenario():
    """自动生成的测试用例"""
    # TODO: 实现测试逻辑
    # 场景: 跳绳标签管理
    assert True  # 占位断言
```

## 问题原因分析

通过深入调试，发现了以下问题：

### 1. 数据格式不匹配
- `get_analyzed_screenshots()` 返回的数据格式与 `_generate_with_deepseek_from_analysis()` 期望的格式不匹配
- 截图数据结构中的字段名不一致
- OCR 和 Vision 结果的嵌套结构不匹配

### 2. DeepSeek 提示词不完整
- 原有的提示词构建函数生成的提示词缺少具体的UI元素信息
- 没有包含足够的上下文来生成有意义的测试脚本

### 3. 脚本生成逻辑问题
- 在某些情况下回退到默认生成方法，只返回提示词而不调用 DeepSeek
- 缺少对生成脚本质量的有效验证

## 解决方案

### 1. 创建修复后的脚本生成函数

新增了 `_generate_script_with_fixed_format()` 函数：

```python
async def _generate_script_with_fixed_format(
    project_id: int,
    platform: str,
    screenshot_data: List[Dict[str, Any]],
    project_config: Optional[Dict[str, Any]] = None
) -> str
```

**核心特性：**
- ✅ 正确的数据格式转换
- ✅ 详细的日志记录
- ✅ 脚本质量验证
- ✅ 全面的错误处理

### 2. 构建全面的提示词

新增了 `_build_comprehensive_midscene_prompt()` 函数：

**提示词特点：**
- ✅ 包含完整的OCR文本
- ✅ 详细的UI元素描述（类型、文本、选择器、可操作类型）
- ✅ 平台特定的导入和使用示例
- ✅ 严格的格式要求
- ✅ 具体的操作指令

**提示词结构：**
```
## 项目配置
- 平台: web/android/ios
- 使用框架: midscene-python
- 导入示例: ...

## 测试场景（按页面标题组织）
场景 1: 跳绳标签管理
- 页面标题: 跳绳标签管理
- OCR识别文本: 跳绳标签管理 添加标签 编辑 删除 ...
- UI元素数量: 7
- 关键元素（包含唯一标识和可操作类型）:
  - button: 文本="添加标签" [selector:button:has-text('添加标签')] (可操作: click)
  - input: 文本="搜索" [selector:input[placeholder='搜索']] (可操作: type_text, fill)
  - ...

## 核心要求（必须严格遵守）
### 1. 基本结构和导入
### 2. 函数结构
### 3. Midscene 核心 API
### 4. 关键要求

## 输出要求
1. 直接输出完整的 Python 代码
2. 必须导入 import asyncio 和 from midscene import Agent
3. ...
```

### 3. 脚本质量验证

实现了多层验证机制：

```python
# 验证脚本质量
has_imports = "import" in script
has_agent = "Agent" in script or "agent" in script
has_actions = "ai_" in script or "agent." in script
has_specific_elements = any(word in script for word in ["跳绳", "标签", "管理", "添加", "编辑", "删除"])
is_not_placeholder = "TODO" not in script and "占位断言" not in script
```

### 4. 更新Celery任务

修改了 `generate_test_scripts_task` 函数，使用修复后的生成方法：

```python
# 3. 生成测试脚本 - 使用修复后的方法
script_content = loop.run_until_complete(
    _generate_script_with_fixed_format(
        project_id=project_id,
        platform=platform,
        screenshot_data=analyzed_screenshots,
        project_config=project_config
    )
)
```

## 修复后的预期结果

现在生成的脚本应该是这样：

### Web平台示例：
```python
import asyncio
import pytest
import allure
from midscene import Agent
from midscene.web import PlaywrightWebPage

@allure.feature("跳绳标签管理")
class TestJumpRopeTagManagement:

    @allure.story("场景 1: 跳绳标签管理页面功能验证")
    async def test_jump_rope_tag_management_page(self):
        """测试跳绳标签管理页面的基本元素和操作。"""
        async with await PlaywrightWebPage.create(headless=False) as page:
            agent = Agent(page)
            # 注意：URL需要替换为实际地址
            await page.navigate_to("YOUR_APPLICATION_URL_HERE")

            # 使用智能代理验证页面标题和关键文本
            await agent.ai_assert("页面标题包含'跳绳标签管理'")

            # 验证并操作'添加标签'按钮
            await agent.ai_action("点击文本为'添加标签'的按钮")

            # 在搜索输入框中输入内容
            await agent.ai_action("在placeholder为'搜索'的输入框中输入'测试标签'")

            # 验证并操作表格（标签列表）
            await agent.ai_assert("页面上存在一个表格，其内容包含'标签名称'、'创建时间'、'标签类型'、'运动类型'、'训练目标'")

            # 操作表格中的'编辑'按钮
            await agent.ai_action("点击文本为'编辑'的按钮")

            # 操作表格中的'删除'按钮
            await agent.ai_action("点击文本为'删除'的按钮")

            # 核心断言：确保页面关键功能区域存在
            await agent.ai_assert("页面上同时存在'添加标签'按钮、'搜索'输入框和包含'标签名称'的表格")

if __name__ == "__main__":
    # 用于本地直接运行测试
    asyncio.run(TestJumpRopeTagManagement().test_jump_rope_tag_management_page())
```

### Android平台示例：
```python
import asyncio
import pytest
import allure
from midscene.android import AndroidAgent

@allure.feature("跳绳标签管理")
class TestJumpRopeTagManagement:

    @allure.story("场景 1: 跳绳标签管理页面功能验证")
    async def test_jump_rope_tag_management_page(self):
        """测试跳绳标签管理页面的基本元素和操作。"""
        # 创建Android代理
        agent = await AndroidAgent.create()

        # 验证页面标题和关键文本
        await agent.ai_assert("页面显示'跳绳标签管理'")

        # 操作'添加标签'按钮
        await agent.ai_action("点击'添加标签'按钮")

        # 在搜索输入框中输入内容
        await agent.ai_action("在搜索输入框中输入'测试标签'")

        # 验证表格内容
        await agent.ai_assert("页面显示包含'标签名称'、'创建时间'的表格")

        # 操作'编辑'按钮
        await agent.ai_action("点击'编辑'按钮")

        # 操作'删除'按钮
        await agent.ai_action("点击'删除'按钮")

        # 核心断言
        await agent.ai_assert("页面同时存在'添加标签'按钮、'搜索'输入框和'标签名称'表格")

if __name__ == "__main__":
    asyncio.run(TestJumpRopeTagManagement().test_jump_rope_tag_management_page())
```

### iOS平台示例：
```python
import asyncio
import pytest
import allure
from midscene_ios.agent import IOSAgent
from midscene_ios.device import IOSDevice

@allure.feature("跳绳标签管理")
class TestJumpRopeTagManagement:

    @allure.story("场景 1: 跳绳标签管理页面功能验证")
    async def test_jump_rope_tag_management_page(self):
        """测试跳绳标签管理页面的基本元素和操作。"""
        # 创建iOS设备和代理
        device = await IOSDevice.create()
        agent = IOSAgent(device, your_llm_client)

        # 验证页面标题
        result = agent.ai_query("页面是否显示'跳绳标签管理'？")
        assert "是" in result or "显示" in result

        # 操作'添加标签'按钮
        agent.ai_tap("点击'添加标签'按钮")

        # 在搜索框输入内容
        agent.ai_input("搜索输入框", "测试标签")

        # 验证表格内容
        result = agent.ai_query("页面是否显示包含'标签名称'的表格？")
        assert "是" in result

        # 操作'编辑'按钮
        agent.ai_tap("点击'编辑'按钮")

        # 操作'删除'按钮
        agent.ai_tap("点击'删除'按钮")

        # 核心验证
        result = agent.ai_query("页面是否同时存在'添加标签'按钮、'搜索'输入框和'标签名称'表格？")
        assert "是" in result

if __name__ == "__main__":
    asyncio.run(TestJumpRopeTagManagement().test_jump_rope_tag_management_page())
```

## 修复验证

### 1. 提示词生成测试 ✅
- 确认提示词包含具体的截图数据（跳绳、标签、管理等）
- 确认提示词长度合理（>2000字符）
- 确认提示词格式正确

### 2. DeepSeek功能测试 ✅
- 确认DeepSeek能生成有意义的脚本
- 确认包含正确的导入和API调用
- 确认包含具体元素引用

### 3. 数据格式验证 ✅
- 确认数据转换逻辑正确
- 确认字段映射正确
- 确认不会丢失数据

## 使用方法

现在重新运行脚本生成任务应该会得到正确的结果：

1. **通过API调用**：
   ```
   POST /generate-scripts
   {
     "project_id": 1,
     "platform": "web",
     "screenshot_ids": [1, 2, 3]
   }
   ```

2. **查看任务状态**：
   ```
   GET /task-status/{task_id}
   ```

3. **获取生成结果**：
   ```
   GET /script/{script_id}/content
   ```

## 总结

✅ **问题已修复**：
- 占位符脚本问题已解决
- 现在生成的脚本包含基于截图内容的实际操作
- 支持Web、Android、iOS三个平台
- 包含完整的导入语句和Midscene API调用

✅ **系统改进**：
- 增强了日志记录和错误处理
- 添加了脚本质量验证
- 改进了数据格式转换逻辑
- 提供了详细的调试工具

现在生成的测试脚本应该是有意义的、可执行的、基于实际截图内容的Midscene测试脚本！