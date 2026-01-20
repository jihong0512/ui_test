# Android测试运行指南

本文档介绍如何在UI智能自动化测试平台上运行Android测试。

## 📋 目录

1. [环境准备](#环境准备)
2. [连接Android设备](#连接android设备)
3. [创建测试任务](#创建测试任务)
4. [执行测试](#执行测试)
5. [查看测试结果](#查看测试结果)
6. [常见问题](#常见问题)

---

## 🔧 环境准备

### 1. 系统要求

- **操作系统**: macOS 10.15+ / Linux / Windows
- **Python**: 3.10 或更高版本
- **Java**: JDK 11 或更高版本（可选，如果使用Appium）
- **Android设备**: 支持USB调试的Android设备或模拟器

### 2. 安装ADB (Android Debug Bridge)

ADB是连接Android设备的必需工具。

#### macOS安装

```bash
# 方式1: 使用Homebrew安装（推荐）
brew install android-platform-tools

# 方式2: 通过Android Studio安装
# 1. 下载Android Studio: https://developer.android.com/studio
# 2. 安装Android SDK Platform-Tools
# 3. 配置环境变量：
export ANDROID_HOME=$HOME/Library/Android/sdk
export PATH=$PATH:$ANDROID_HOME/platform-tools

# 验证安装
adb version
# 应该显示：Android Debug Bridge version 1.0.41 或更高
```

#### Linux安装

```bash
# Ubuntu/Debian
sudo apt-get update
sudo apt-get install android-tools-adb android-tools-fastboot

# 验证安装
adb version
```

#### Windows安装

1. 下载Android SDK Platform Tools: https://developer.android.com/studio/releases/platform-tools
2. 解压到目录（如 `C:\platform-tools`）
3. 添加到PATH环境变量
4. 验证安装：`adb version`

### 3. 启用USB调试

在Android设备上：

1. 进入 **设置** → **关于手机**
2. 连续点击 **版本号** 7次，启用开发者模式
3. 返回设置，找到 **开发者选项**
4. 启用 **USB调试**
5. 启用 **USB安装**（可选，用于安装应用）

### 4. 连接设备

```bash
# 通过USB连接设备后，验证连接
adb devices

# 应该显示类似：
# List of devices attached
# ABC123XYZ    device
```

如果显示 `unauthorized`，需要在手机上点击"允许USB调试"的授权提示。

---

## 📱 连接Android设备

### 1. 检查设备是否连接

在终端运行：

```bash
adb devices
```

如果设备已正确连接，会显示设备ID和状态 `device`。

### 2. 通过API检查设备

```bash
# 列出所有可用的Android设备
curl http://localhost:8007/api/v1/devices/available?platform=android

# 或者在前端界面查看设备列表（见下方）
```

### 3. 使用模拟器（可选）

如果使用Android模拟器：

```bash
# 启动Android模拟器（通过Android Studio或命令行）
emulator -avd <模拟器名称>

# 验证模拟器连接
adb devices
```

---

## 📝 创建测试任务

### 方式1: 通过前端界面创建（推荐）

#### 步骤1: 准备测试用例

1. 登录系统: http://localhost:3009
2. 进入 **测试用例** 页面
3. 确保已有Android平台的测试用例（如果没有，需要先上传截图并生成测试用例）

#### 步骤2: 创建测试任务

1. 在测试用例列表中，选择要执行的Android测试用例（可多选）
2. 点击 **创建测试任务** 按钮
3. 在弹窗中填写任务信息：
   - **任务名称**: 例如 "Android登录功能测试"
   - **项目名称**: 选择对应的Android项目（可选）
   - **平台**: 自动设置为 `android`（如果所有用例都是Android平台）
   - **设备ID**: 从下拉列表选择已连接的Android设备
     - 如果列表为空，点击刷新按钮或检查设备连接
     - 设备ID格式示例: `ABC123XYZ`（通过 `adb devices` 查看）
   - **执行方式**: 
     - `立即执行`: 创建任务后立即运行
     - `定时执行`: 在指定时间运行
4. 点击 **创建任务** 按钮

#### 步骤3: 设备选择说明

- **设备ID**: 如果选择了设备ID，测试将在该设备上运行
- **未选择设备**: 如果未选择设备，系统将使用第一个可用的设备（通过 `adb devices` 获取）

### 方式2: 通过API创建

```bash
# 创建Android测试任务
curl -X POST http://localhost:8007/api/v1/test-tasks/ \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Android登录测试",
    "platform": "android",
    "test_case_ids": [1, 2, 3],
    "device_id": "ABC123XYZ",
    "device_type": "android",
    "execution_type": "immediate"
  }'
```

参数说明：
- `name`: 任务名称
- `platform`: 平台类型，固定为 `"android"`
- `test_case_ids`: 测试用例ID数组
- `device_id`: Android设备ID（可选，通过 `adb devices` 查看）
- `device_type`: 设备类型，固定为 `"android"`
- `execution_type`: 执行方式，`"immediate"` 或 `"scheduled"`

---

## ▶️ 执行测试

### 1. 自动执行（立即执行任务）

如果创建任务时选择 **立即执行**，任务创建后会：

1. 自动提交到Celery队列（`execution`队列）
2. Celery Worker会执行测试任务
3. 测试状态会实时更新

### 2. 手动执行（定时或待执行任务）

如果任务状态为 `pending`，可以：

#### 通过前端界面

1. 进入 **测试任务** 页面
2. 找到目标任务
3. 点击 **启动** 按钮

#### 通过API

```bash
# 启动测试任务
curl -X POST http://localhost:8007/api/v1/test-tasks/{task_id}/start
```

### 3. 测试执行流程

测试执行过程：

1. **环境检查** (进度: 0-10%)
   - 检查ADB是否可用
   - 检查设备是否连接
   - 检查测试依赖是否安装

2. **准备测试脚本** (进度: 10-25%)
   - 获取测试用例脚本
   - 创建临时测试目录
   - 生成conftest.py配置

3. **执行测试** (进度: 25-90%)
   - 使用pytest运行测试脚本
   - Midscene框架连接Android设备
   - 执行测试用例
   - 收集测试结果

4. **生成报告** (进度: 90-100%)
   - 生成Allure测试报告
   - 保存报告到文件系统
   - 更新任务状态和结果

### 4. 查看执行日志

#### 通过前端界面

1. 进入 **测试任务** 页面
2. 点击任务名称，查看任务详情
3. 在 **执行日志** 标签页查看实时日志

#### 通过后端日志

```bash
# 查看Celery Worker日志
tail -f logs/celery_worker.log

# 或如果使用前台运行
# 在运行Celery Worker的终端查看输出
```

---

## 📊 查看测试结果

### 1. 查看任务状态

在 **测试任务** 页面，可以查看任务状态：

- **pending**: 等待执行
- **running**: 正在执行
- **completed**: 执行完成
- **failed**: 执行失败
- **cancelled**: 已取消

### 2. 查看测试报告

#### 通过前端界面

1. 进入 **测试任务** 页面
2. 找到已完成的任务
3. 点击 **查看报告** 按钮
4. 系统会打开Allure测试报告页面

#### 通过API

```bash
# 获取测试报告URL
curl http://localhost:8007/api/v1/test-tasks/{task_id}/report-url

# 返回格式：
# {
#   "url": "http://localhost:8007/test-reports/task/{task_id}/view"
# }
```

### 3. 报告内容

Allure报告包含：

- **测试概览**: 总用例数、通过数、失败数
- **测试用例详情**: 每个用例的执行结果
- **执行步骤**: 详细的测试步骤和截图
- **错误信息**: 失败的用例的错误详情

---

## ❓ 常见问题

### Q1: 设备未识别

**问题**: `adb devices` 显示设备为 `unauthorized` 或设备列表为空

**解决方案**:

1. 检查USB连接是否正常
2. 在手机上点击"允许USB调试"的授权提示
3. 重新运行 `adb devices`
4. 如果仍然不行，尝试：
   ```bash
   adb kill-server
   adb start-server
   adb devices
   ```

### Q2: 测试任务一直处于pending状态

**问题**: 创建任务后，状态一直是 `pending`

**解决方案**:

1. 检查Celery Worker是否运行：
   ```bash
   celery -A app.tasks.celery_app inspect active
   ```

2. 检查Celery Worker是否监听 `execution` 队列：
   ```bash
   celery -A app.tasks.celery_app inspect active_queues
   ```

3. 如果没有运行，启动Celery Worker：
   ```bash
   cd backend
   celery -A app.tasks.celery_app worker --loglevel=info -Q execution
   ```

### Q3: 测试执行失败，提示设备连接错误

**问题**: 测试执行时提示设备未连接或无法连接

**解决方案**:

1. 确认设备已连接：
   ```bash
   adb devices
   ```

2. 确认设备状态为 `device`（不是 `offline` 或 `unauthorized`）

3. 检查设备ID是否正确（在创建任务时选择的设备ID）

4. 如果使用模拟器，确保模拟器已启动

### Q4: 测试脚本执行失败，提示模块未找到

**问题**: 测试执行时提示 `ModuleNotFoundError: No module named 'midscene'`

**解决方案**:

1. 确认Midscene框架已安装：
   ```bash
   pip list | grep midscene
   ```

2. 如果未安装，安装Midscene：
   ```bash
   # Midscene框架通常集成在backend/app/midscene目录
   # 或需要从UIAuto/Midscene-Python安装
   ```

3. 检查Python环境是否正确（Celery Worker使用的Python环境）

### Q5: 测试执行超时

**问题**: 测试执行时间过长，最终超时

**解决方案**:

1. 检查设备性能（如果设备较慢，可能需要更多时间）

2. 检查测试用例复杂度（如果测试用例较多或较复杂，执行时间会较长）

3. 查看执行日志，找出耗时的步骤

4. 考虑分批执行测试用例

### Q6: 无法选择设备

**问题**: 创建任务时，设备下拉列表为空

**解决方案**:

1. 确认设备已连接：
   ```bash
   adb devices
   ```

2. 在前端界面，点击设备选择框旁边的刷新按钮

3. 检查后端API是否正常：
   ```bash
   curl http://localhost:8007/api/v1/devices/available?platform=android
   ```

4. 如果API返回空列表，检查后端日志是否有错误

---

## 📚 相关文档

- [Mac平台iOS和Android自动化测试配置指南](./Mac平台iOS和Android自动化测试配置指南.md)
- [用户使用指南](./用户使用指南.md)
- [系统架构文档](./系统架构文档.md)

---

## 💡 提示

1. **首次运行建议**:
   - 先运行一个简单的测试用例验证环境
   - 确保设备连接稳定
   - 查看执行日志了解执行过程

2. **性能优化**:
   - 使用USB连接而非无线连接（更稳定）
   - 保持设备解锁状态
   - 关闭不必要的应用

3. **多设备测试**:
   - 可以同时连接多个设备
   - 创建任务时可以选择不同的设备
   - 可以并行执行多个测试任务（使用不同的设备）

