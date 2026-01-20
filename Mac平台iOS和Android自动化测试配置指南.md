# Mac平台iOS和Android自动化测试配置指南

## 📋 目录

1. [Android自动化测试配置](#android自动化测试配置)
2. [iOS自动化测试配置](#ios自动化测试配置)
3. [环境变量配置](#环境变量配置)
4. [验证安装](#验证安装)
5. [常见问题排查](#常见问题排查)

---

## 🤖 Android自动化测试配置

### 1. 系统要求

- **操作系统**: macOS 10.15+ (推荐 macOS 12.0+)
- **Python**: 3.10 或更高版本
- **Java**: JDK 11 或更高版本
- **Android设备**: 支持USB调试的Android设备或模拟器

### 2. 安装步骤

#### 2.1 安装Java JDK

```bash
# 使用Homebrew安装（推荐）
brew install openjdk@11

# 配置环境变量（添加到 ~/.zshrc 或 ~/.bash_profile）
export JAVA_HOME=$(/usr/libexec/java_home -v 11)
export PATH=$JAVA_HOME/bin:$PATH

# 验证安装
java -version
# 应该显示：openjdk version "11.x.x"
```

#### 2.2 安装Android SDK

**方式1: 使用Android Studio（推荐）**

1. 下载Android Studio: https://developer.android.com/studio
2. 安装Android Studio并启动
3. 在欢迎界面选择 **More Actions** → **SDK Manager**
4. 安装以下组件：
   - Android SDK Platform-Tools
   - Android SDK Build-Tools
   - Android SDK Platform (至少一个版本，如 Android 13)
5. 配置环境变量：

```bash
# 添加到 ~/.zshrc 或 ~/.bash_profile
export ANDROID_HOME=$HOME/Library/Android/sdk
export PATH=$PATH:$ANDROID_HOME/platform-tools:$ANDROID_HOME/tools:$ANDROID_HOME/tools/bin

# 重新加载配置
source ~/.zshrc  # 或 source ~/.bash_profile
```

**方式2: 仅安装Platform Tools**

```bash
# 下载Android SDK Platform Tools
# https://developer.android.com/studio/releases/platform-tools

# 解压到目录
cd ~/Library/Android/sdk
unzip platform-tools.zip

# 配置环境变量（同上）
```

#### 2.3 安装ADB

ADB (Android Debug Bridge) 通常包含在Platform Tools中：

```bash
# 验证ADB安装
adb version

# 应该显示：
# Android Debug Bridge version 1.0.41
```

#### 2.4 安装Appium

```bash
# 安装Node.js（如果未安装）
brew install node

# 安装Appium
npm install -g appium

# 安装Appium驱动
appium driver install uiautomator2

# 验证安装
appium --version
```

#### 2.5 安装Python依赖

```bash
cd backend
pip3 install -r requirements.txt

# 主要依赖包括：
# - appium-python-client
# - pytest
# - allure-pytest
# - midscene (MidScene自动化框架)
```

### 3. Android设备配置

#### 3.1 启用开发者选项

在Android设备上：

1. 进入 **设置** → **关于手机**
2. 连续点击 **版本号** 7次（会提示"您已成为开发者"）
3. 返回设置，找到 **开发者选项**
4. 启用以下选项：
   - ✅ **USB调试**
   - ✅ **USB调试（安全设置）**（部分设备）
   - ✅ **保持唤醒状态**（可选，防止锁屏）

#### 3.2 连接设备

**USB连接**:

```bash
# 使用USB线连接Android设备到Mac
# 在设备上允许USB调试授权（首次连接会弹出提示）

# 验证连接
adb devices

# 应该显示：
# List of devices attached
# ABC123XYZ    device
```

**无线连接**（Android 11+）:

```bash
# 1. 确保设备和Mac在同一WiFi网络
# 2. 在设备上启用"无线调试"（开发者选项中）
# 3. 获取设备IP和端口（在无线调试设置中显示）
# 4. 连接
adb connect <设备IP>:<端口>

# 例如：
adb connect 192.168.1.100:5555

# 验证连接
adb devices
```

#### 3.3 验证设备信息

```bash
# 查看设备详细信息
adb devices -l

# 查看设备型号
adb shell getprop ro.product.model

# 查看Android版本
adb shell getprop ro.build.version.release

# 查看设备序列号
adb get-serialno
```

### 4. 启动Appium Server

```bash
# 启动Appium Server（默认端口4723）
appium

# 或指定端口
appium -p 4723

# 查看详细日志
appium --log-level debug

# 在另一个终端测试连接
curl http://localhost:4723/wd/hub/status
```

---

## 🍎 iOS自动化测试配置

### 1. 系统要求

- **操作系统**: macOS 12.0+ (必需，iOS自动化只能在macOS上运行)
- **Python**: 3.10 或更高版本
- **Xcode**: 14.0+ (用于编译WebDriverAgent)
- **CocoaPods**: 用于管理iOS依赖
- **Apple Developer账号**: 用于签名（免费账号也可用于开发测试）

### 2. 安装步骤

#### 2.1 安装Xcode

1. 从App Store安装Xcode（约12GB，需要较长时间）
2. 安装Xcode Command Line Tools：

```bash
xcode-select --install
```

3. 接受Xcode许可协议：

```bash
sudo xcodebuild -license accept
```

4. 验证安装：

```bash
xcodebuild -version
# 应该显示：Xcode 14.x.x
```

#### 2.2 安装CocoaPods

```bash
# 使用Homebrew安装（推荐）
brew install cocoapods

# 或使用gem安装
sudo gem install cocoapods

# 验证安装
pod --version
```

#### 2.3 安装tidevice（iOS设备管理工具）

```bash
# 安装tidevice
pip3 install -U tidevice

# 验证安装
tidevice --version
```

**tidevice功能**:
- 设备连接管理
- 应用安装/卸载
- 截图
- 日志查看
- 设备信息查询

#### 2.4 安装Appium

```bash
# 安装Appium
npm install -g appium

# 安装iOS驱动
appium driver install xcuitest

# 验证安装
appium --version
```

#### 2.5 安装Python依赖

```bash
cd backend
pip3 install -r requirements.txt

# iOS特定依赖
pip3 install tidevice flask pyautogui pillow requests

# 如果使用midscene-python-ios SDK
cd midscene-python-ios
pip3 install -r requirements.txt
```

### 3. WebDriverAgent配置

#### 3.1 获取WebDriverAgent

```bash
# 克隆WebDriverAgent（如果Appium未包含）
git clone https://github.com/appium/WebDriverAgent.git
cd WebDriverAgent
```

**注意**: 新版本的Appium可能已经包含了WebDriverAgent，先检查：

```bash
# 检查Appium安装位置
npm list -g appium

# WebDriverAgent通常在：
# /usr/local/lib/node_modules/appium/node_modules/appium-xcuitest-driver/WebDriverAgent
```

#### 3.2 安装依赖

```bash
cd WebDriverAgent
pod install
```

**如果pod install失败**:

```bash
# 更新CocoaPods仓库
pod repo update

# 清理并重新安装
rm -rf Pods Podfile.lock
pod install
```

#### 3.3 配置签名

1. 打开 `WebDriverAgent.xcworkspace`（**注意是workspace，不是project**）

```bash
open WebDriverAgent.xcworkspace
```

2. 在Xcode中：
   - 选择 **WebDriverAgentRunner** target（不是WebDriverAgentLib）
   - 进入 **Signing & Capabilities** 标签
   - 勾选 **Automatically manage signing**
   - 选择你的 **Team**（Apple Developer账号）
   - 修改 **Bundle Identifier**（确保唯一，如 `com.yourname.WebDriverAgentRunner`）

**重要提示**:
- Bundle Identifier必须唯一，建议使用反向域名格式
- 如果没有Apple Developer账号，可以使用免费的个人账号
- 首次配置可能需要几分钟时间让Xcode自动创建证书

#### 3.4 编译和测试

```bash
# 获取设备UDID
tidevice list

# 使用xcodebuild编译（替换<UDID>为实际设备UDID）
xcodebuild -workspace WebDriverAgent.xcworkspace \
  -scheme WebDriverAgentRunner \
  -destination 'id=<设备UDID>' \
  test
```

### 4. iOS设备配置

#### 4.1 设备连接

**USB连接**:

1. 使用USB线连接iOS设备到Mac
2. 在设备上信任此电脑（首次连接会弹出提示）
3. 验证连接：

```bash
# 使用tidevice
tidevice list

# 应该显示：
# [Device UDID] iPhone名称

# 获取设备详细信息
tidevice info
```

**无线连接**:

1. 确保设备和Mac在同一WiFi网络
2. 首次需要通过USB连接配对
3. 在Xcode中启用无线连接：
   - 打开Xcode → **Window** → **Devices and Simulators**
   - 选择设备，勾选 **Connect via network**
4. 断开USB后，设备仍可通过WiFi连接

#### 4.2 获取设备信息

```bash
# 列出所有连接的设备
tidevice list

# 获取设备详细信息（JSON格式）
tidevice info --json

# 获取设备UDID
tidevice list | grep -o '[0-9a-f]\{40\}'

# 列出设备上已安装的应用
tidevice applist

# 获取应用的Bundle ID
tidevice applist | grep <应用名称>
```

#### 4.3 信任开发者证书

在iOS设备上：

1. 首次安装应用后，进入 **设置** → **通用** → **VPN与设备管理**（或 **描述文件与设备管理**）
2. 找到你的开发者证书（显示为"开发者App"）
3. 点击 **信任** → **信任此开发者**

### 5. iPhone Mirroring配置（使用midscene-python-ios）

如果使用midscene-python-ios SDK，可以通过iPhone Mirroring进行自动化：

#### 5.1 启用iPhone Mirroring

1. 确保设备和Mac在同一WiFi网络
2. 在Mac上：
   - **系统设置** → **通用** → **隔空播放与接力**
   - 启用 **iPhone镜像**
3. 在iPhone上：
   - **设置** → **通用** → **隔空播放与接力**
   - 启用相关选项

#### 5.2 配置系统权限

**macOS辅助功能权限**:

1. **系统设置** → **隐私与安全性** → **辅助功能**
2. 添加以下应用：
   - ✅ **终端** (Terminal)
   - ✅ **VS Code**（如果使用）
   - ✅ **PyCharm**（如果使用）
   - ✅ **Python**（如果单独列出）
3. 重启应用使权限生效

**屏幕录制权限**:

1. **系统设置** → **隐私与安全性** → **屏幕录制**
2. 添加以下应用（同上）
3. 重启应用使权限生效

**验证权限**:

```bash
# 测试截图功能（需要屏幕录制权限）
python3 -c "from PIL import ImageGrab; ImageGrab.grab().save('test.png')"

# 如果成功，说明权限已配置正确
```

---

## 🔧 环境变量配置

### 1. 配置环境变量文件

创建或编辑 `~/.zshrc`（如果使用zsh）或 `~/.bash_profile`（如果使用bash）：

```bash
# 编辑配置文件
nano ~/.zshrc  # 或 nano ~/.bash_profile

# 添加以下内容：

# Java配置
export JAVA_HOME=$(/usr/libexec/java_home -v 11)
export PATH=$JAVA_HOME/bin:$PATH

# Android SDK配置
export ANDROID_HOME=$HOME/Library/Android/sdk
export PATH=$PATH:$ANDROID_HOME/platform-tools:$ANDROID_HOME/tools:$ANDROID_HOME/tools/bin

# 重新加载配置
source ~/.zshrc  # 或 source ~/.bash_profile
```

### 2. 验证环境变量

```bash
# 检查Java
echo $JAVA_HOME
java -version

# 检查Android SDK
echo $ANDROID_HOME
adb version

# 检查Node.js和Appium
node --version
npm --version
appium --version

# 检查Python
python3 --version
pip3 --version

# 检查tidevice
tidevice --version
```

---

## ✅ 验证安装

### 1. Android验证清单

```bash
# ✅ Java已安装
java -version

# ✅ ADB已安装并可识别设备
adb devices

# ✅ Appium已安装
appium --version

# ✅ Appium Server可以启动
appium &
sleep 3
curl http://localhost:4723/wd/hub/status
killall appium

# ✅ Python依赖已安装
python3 -c "import appium; print('Appium installed')"
python3 -c "from appium import webdriver; print('Appium webdriver available')"
```

### 2. iOS验证清单

```bash
# ✅ Xcode已安装
xcodebuild -version

# ✅ CocoaPods已安装
pod --version

# ✅ tidevice已安装并可识别设备
tidevice list

# ✅ Appium已安装
appium --version

# ✅ WebDriverAgent已配置
# 检查WebDriverAgent.xcworkspace是否存在
ls -la WebDriverAgent/WebDriverAgent.xcworkspace

# ✅ Python依赖已安装
python3 -c "import tidevice; print('tidevice installed')"
python3 -c "from appium import webdriver; print('Appium webdriver available')"
```

### 3. 快速测试脚本

#### Android测试脚本

创建 `test_android.py`:

```python
from appium import webdriver
from appium.options.android import UiAutomator2Options

# 配置Appium选项
options = UiAutomator2Options()
options.platform_name = "Android"
options.device_name = "Android Device"
options.automation_name = "UiAutomator2"
options.app_package = "com.android.settings"
options.app_activity = ".Settings"

# 创建驱动
driver = webdriver.Remote("http://localhost:4723", options=options)

try:
    # 获取当前Activity
    current_activity = driver.current_activity
    print(f"Current Activity: {current_activity}")
    
    # 获取页面源码
    page_source = driver.page_source
    print(f"Page source length: {len(page_source)}")
    
    print("✅ Android自动化测试配置成功！")
finally:
    driver.quit()
```

运行测试：

```bash
# 确保Appium Server正在运行
appium &

# 运行测试
python3 test_android.py
```

#### iOS测试脚本

创建 `test_ios.py`:

```python
from appium import webdriver
from appium.options.ios import XCUITestOptions

# 获取设备UDID
import subprocess
result = subprocess.run(['tidevice', 'list'], capture_output=True, text=True)
udid = result.stdout.split('\n')[1].split()[0] if result.stdout else None

if not udid:
    print("❌ 未找到iOS设备，请连接设备后重试")
    exit(1)

# 配置Appium选项
options = XCUITestOptions()
options.platform_name = "iOS"
options.device_name = "iPhone"
options.udid = udid
options.bundle_id = "com.apple.Preferences"  # 设置应用
options.automation_name = "XCUITest"

# 创建驱动
driver = webdriver.Remote("http://localhost:4723", options=options)

try:
    # 获取页面源码
    page_source = driver.page_source
    print(f"Page source length: {len(page_source)}")
    
    print("✅ iOS自动化测试配置成功！")
finally:
    driver.quit()
```

运行测试：

```bash
# 确保Appium Server正在运行
appium &

# 运行测试
python3 test_ios.py
```

---

## 🐛 常见问题排查

### Android常见问题

#### Q1: ADB设备未识别

**解决方案**:

```bash
# 1. 重启ADB服务
adb kill-server
adb start-server

# 2. 检查USB连接
# 尝试不同的USB端口或USB线

# 3. 检查设备授权
# 在设备上撤销USB调试授权，然后重新连接

# 4. 检查设备状态
adb devices -l
```

#### Q2: Appium连接失败

**检查项**:

1. Appium Server是否启动：
```bash
curl http://localhost:4723/wd/hub/status
```

2. 设备是否已连接：
```bash
adb devices
```

3. Capabilities配置是否正确（检查包名和Activity）

4. 查看Appium日志：
```bash
appium --log-level debug
```

#### Q3: 应用启动失败

**解决方案**:

```bash
# 1. 确认应用已安装
adb shell pm list packages | grep <包名>

# 2. 确认Activity名称正确
adb shell dumpsys package <包名> | grep -A 1 "android.intent.action.MAIN"

# 3. 尝试手动启动应用验证
adb shell am start -n <包名>/<Activity>
```

### iOS常见问题

#### Q1: 设备未识别

**解决方案**:

```bash
# 1. 检查USB连接
# 尝试不同的USB端口或USB线

# 2. 在设备上信任此电脑
# 首次连接会弹出提示，点击"信任"

# 3. 检查Xcode和Command Line Tools
xcode-select -p
xcodebuild -version

# 4. 重启设备或Mac

# 5. 使用tidevice检查
tidevice list
```

#### Q2: WebDriverAgent编译失败

**常见原因和解决方案**:

1. **签名问题**:
   - 确保在Xcode中选择了正确的Team
   - 确保Bundle Identifier唯一
   - 尝试清理签名：在Xcode中取消勾选"Automatically manage signing"，然后重新勾选

2. **依赖问题**:
```bash
cd WebDriverAgent
rm -rf Pods Podfile.lock
pod install
```

3. **Xcode版本不兼容**:
   - 确保Xcode版本 >= 14.0
   - 更新Xcode到最新版本

#### Q3: Appium连接失败

**检查项**:

1. Appium Server是否启动
2. 设备是否已连接（`tidevice list`）
3. WebDriverAgent是否已正确编译和签名
4. Capabilities配置是否正确（特别是UDID和Bundle ID）

**查看详细日志**:

```bash
appium --log-level debug
```

#### Q4: 权限问题（iPhone Mirroring）

**解决方案**:

1. **辅助功能权限**:
   - 系统设置 → 隐私与安全性 → 辅助功能
   - 确保终端/IDE已添加
   - 重启应用

2. **屏幕录制权限**:
   - 系统设置 → 隐私与安全性 → 屏幕录制
   - 确保终端/IDE已添加
   - 重启应用

3. **验证权限**:
```bash
# 测试截图
python3 -c "from PIL import ImageGrab; ImageGrab.grab().save('test.png')"
```

#### Q5: WebDriverAgent启动超时

**解决方案**:

1. 增加超时时间：
```python
options.wda_launch_timeout = 120000  # 120秒
```

2. 检查设备是否解锁
3. 检查网络连接（如果使用无线连接）
4. 查看设备日志：
```bash
tidevice syslog | grep WebDriverAgent
```

---

## 📝 配置检查清单

### Android配置检查

- [ ] Java JDK 11+ 已安装
- [ ] Android SDK已安装并配置环境变量
- [ ] ADB已安装并可识别设备
- [ ] Appium已安装（包含uiautomator2驱动）
- [ ] Python依赖已安装
- [ ] Android设备已连接并可识别
- [ ] Appium Server可以正常启动
- [ ] 测试脚本可以成功运行

### iOS配置检查

- [ ] macOS 12.0+ 系统
- [ ] Xcode 14.0+ 已安装
- [ ] CocoaPods已安装
- [ ] tidevice已安装并可识别设备
- [ ] Appium已安装（包含xcuitest驱动）
- [ ] WebDriverAgent已配置并签名
- [ ] Python依赖已安装
- [ ] iOS设备已连接并可识别
- [ ] 系统权限已配置（辅助功能、屏幕录制）
- [ ] Appium Server可以正常启动
- [ ] 测试脚本可以成功运行

---

## 🔗 相关资源

- **Android Studio**: https://developer.android.com/studio
- **Appium文档**: http://appium.io/docs/en/latest/
- **WebDriverAgent**: https://github.com/appium/WebDriverAgent
- **tidevice文档**: https://github.com/alibaba/taobao-iphone-device
- **MidScene文档**: https://midscene.ai/docs
- **项目文档**: `用户使用指南.md`

---

## 💡 提示

1. **首次配置建议**:
   - 先配置Android，再配置iOS（iOS配置更复杂）
   - 每个步骤完成后立即验证，不要等到最后
   - 遇到问题及时查看日志

2. **性能优化**:
   - 使用USB连接而非无线连接（更稳定）
   - 保持设备解锁状态
   - 关闭不必要的应用

3. **维护建议**:
   - 定期更新Appium和驱动
   - 定期更新Android SDK和Xcode
   - 备份WebDriverAgent配置

---

**配置完成后，你就可以在Mac上运行iOS和Android自动化测试了！** 🎉

