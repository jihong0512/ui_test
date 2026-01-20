# 数据存储分析报告

## 概述
本文档分析了系统中各个列表数据在 Redis 和 MySQL 中的存储情况。

---

## 1. 脚本生成任务列表 (Script Generation Tasks)

### MySQL 存储
- **表名**: `script_generation_tasks`
- **模型**: `ScriptGenerationTask`
- **存储内容**: 
  - 任务基本信息（id, project_id, task_name, status等）
  - 进度信息（total_scenarios, completed_scenarios, progress_percentage等）
  - 场景信息（scenarios, screenshot_ids）
  - 生成配置和结果（generation_config, generated_test_case_ids等）
  - 时间戳和统计信息

### Redis 存储
- **键名格式**: `script_generation_task:{task_id}`
- **存储内容**:
  - 任务状态和进度信息
  - 生成的测试用例ID列表
  - 完成时间等关键信息
- **过期时间**: 30天
- **存储位置**: `backend/app/tasks/script_generation_tasks.py:650-698`

**结论**: ✅ **MySQL 和 Redis 都有存储**

---

## 2. 测试任务执行列表 (Test Tasks)

### MySQL 存储
- **表名**: `test_tasks`
- **模型**: `TestTask`
- **存储内容**:
  - 任务基本信息（id, name, project_id, platform等）
  - 执行信息（test_case_ids, execution_type, device_id等）
  - 状态和进度（status, progress, result等）
  - 执行日志和错误信息

### Redis 存储
- **存储情况**: ❌ **未发现明确的 Redis 存储**
- **说明**: 测试任务主要用于任务调度和执行，数据主要存储在 MySQL 中

**结论**: ❌ **仅在 MySQL 中存储**

---

## 3. 截图列表 (Screenshots)

### MySQL 存储
- **表名**: `screenshots`
- **模型**: `Screenshot`
- **存储内容**:
  - 截图基本信息（id, project_id, task_id, file_path等）
  - 元数据（page_title, page_url, platform, meta_data等）
  - 时间戳

### Redis 存储
- **键名格式**: `screenshot:{screenshot_id}`
- **存储内容**:
  - 截图基本信息
  - 分析结果（analysis_result）
  - 元数据（meta_data）
- **过期时间**: 30天
- **存储位置**: 
  - `backend/app/tasks/screenshot_analysis.py:124-145`
  - 截图分析任务完成后自动存储

**结论**: ✅ **MySQL 和 Redis 都有存储**

---

## 4. 用例列表 (Test Cases)

### MySQL 存储
- **表名**: `test_cases`
- **模型**: `TestCase`
- **存储内容**:
  - 用例基本信息（id, project_id, name, description等）
  - 脚本内容（script_content, script_language）
  - 状态和平台信息（status, platform, test_type等）

### Redis 存储
- **键名格式**: `test_case_script:{test_case_id}`
- **存储内容**:
  - 测试用例ID和名称
  - 脚本内容（script_content）
  - 平台信息
  - 创建时间
- **过期时间**: 30天
- **存储位置**: `backend/app/tasks/script_generation_tasks.py:675-694`
- **说明**: ⚠️ **仅存储脚本生成任务生成的测试用例脚本**

**结论**: ⚠️ **MySQL 完整存储，Redis 仅存储部分（脚本生成任务生成的用例脚本）**

---

## 5. 测试报告列表 (Test Reports)

### MySQL 存储
- **表名**: `test_reports`
- **模型**: `TestReport`
- **存储内容**:
  - 报告基本信息（id, task_id, report_type, report_path）
  - 测试统计（total_tests, passed_tests, failed_tests等）
  - 摘要信息（summary, duration）

### Redis 存储
- **存储情况**: ❌ **未发现明确的 Redis 存储**
- **说明**: 测试报告数据主要存储在 MySQL 中，报告文件存储在 MinIO 或本地文件系统

**结论**: ❌ **仅在 MySQL 中存储**

---

## 总结表格

| 列表类型 | MySQL存储 | Redis存储 | 说明 |
|---------|----------|----------|------|
| 脚本生成任务列表 | ✅ | ✅ | 完整存储，Redis用于缓存任务结果 |
| 测试任务执行列表 | ✅ | ❌ | 仅MySQL存储 |
| 截图列表 | ✅ | ✅ | 完整存储，Redis用于缓存分析结果 |
| 用例列表 | ✅ | ⚠️ | MySQL完整存储，Redis仅存储脚本生成任务生成的用例脚本 |
| 测试报告列表 | ✅ | ❌ | 仅MySQL存储 |

---

## Redis 存储用途分析

### 主要用途
1. **缓存分析结果**: 截图分析结果、UI分析结果
2. **缓存任务结果**: 脚本生成任务的结果和生成的脚本
3. **性能优化**: 减少重复的数据库查询和计算

### Redis 键命名规范
- `screenshot:{screenshot_id}` - 截图数据
- `script_generation_task:{task_id}` - 脚本生成任务结果
- `test_case_script:{test_case_id}` - 测试用例脚本
- `ui_analysis:collection:{hash}` - UI分析集合数据

### 过期策略
- 大部分数据设置为 30 天过期
- 确保缓存数据不会无限期占用内存

---

## 建议

1. **测试任务执行列表**: 如果需要频繁查询任务状态，可以考虑在 Redis 中缓存活跃任务的状态
2. **测试报告列表**: 如果需要快速访问报告摘要，可以考虑在 Redis 中缓存报告摘要信息
3. **用例列表**: 当前 Redis 仅存储脚本生成任务生成的用例，如果需要，可以扩展为存储所有用例的脚本内容



