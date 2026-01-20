# Allure 安装配置指南

## 问题说明

测试任务执行失败，错误信息：`Environment check failed: allure`

这是因为测试执行环境缺少 Allure 报告工具。Allure 是用于生成测试报告的必需工具。

## 安装方法

### 方法一：使用包管理器安装（推荐）

#### macOS
```bash
# 使用 Homebrew
brew install allure

# 验证安装
allure --version
```

#### Linux (Ubuntu/Debian)
```bash
# 添加 Allure 仓库
sudo apt-get update
sudo apt-get install allure

# 或使用 snap
sudo snap install allure --classic

# 验证安装
allure --version
```

#### Linux (CentOS/RHEL)
```bash
# 使用 yum
sudo yum install allure

# 验证安装
allure --version
```

### 方法二：手动安装（适用于所有系统）

#### 1. 下载 Allure
访问 GitHub 发布页面：https://github.com/allure-framework/allure2/releases

下载对应系统的版本：
- macOS: `allure-2.x.x.tgz`
- Linux: `allure-2.x.x.tgz`
- Windows: `allure-2.x.x.zip`

#### 2. 解压并配置

**macOS/Linux:**
```bash
# 解压
tar -xzf allure-2.x.x.tgz

# 移动到系统目录（可选）
sudo mv allure-2.x.x /opt/allure

# 添加到 PATH
export PATH=$PATH:/opt/allure/bin

# 永久添加到 PATH（添加到 ~/.bashrc 或 ~/.zshrc）
echo 'export PATH=$PATH:/opt/allure/bin' >> ~/.bashrc
source ~/.bashrc
```

**Windows:**
1. 解压到 `C:\Program Files\allure`
2. 添加到系统 PATH：
   - 右键"此电脑" -> 属性 -> 高级系统设置 -> 环境变量
   - 在"系统变量"中找到 Path，点击编辑
   - 添加 `C:\Program Files\allure\bin`
   - 确定保存

#### 3. 验证安装
```bash
allure --version
```

### 方法三：使用 Python 包（仅 Python 环境）

```bash
# 安装 Python 包（已在 requirements.txt 中）
pip install allure-pytest

# 但还需要安装 Allure 命令行工具
# 使用上面的方法一或方法二
```

## Docker 环境安装

### 如果使用 Docker 运行后端

#### 方法一：在 Dockerfile 中添加

编辑 `backend/Dockerfile`，添加：

```dockerfile
# 安装 Allure
RUN apt-get update && \
    apt-get install -y wget unzip && \
    wget https://github.com/allure-framework/allure2/releases/download/2.24.0/allure-2.24.0.tgz && \
    tar -xzf allure-2.24.0.tgz -C /opt && \
    mv /opt/allure-2.24.0 /opt/allure && \
    ln -s /opt/allure/bin/allure /usr/local/bin/allure && \
    rm allure-2.24.0.tgz && \
    apt-get clean && \
    rm -rf /var/lib/apt/lists/*

# 验证
RUN allure --version
```

#### 方法二：在运行中的容器中安装

```bash
# 进入容器
docker exec -it <container_name> bash

# 在容器中安装
apt-get update
apt-get install -y wget unzip
wget https://github.com/allure-framework/allure2/releases/download/2.24.0/allure-2.24.0.tgz
tar -xzf allure-2.24.0.tgz -C /opt
mv /opt/allure-2.24.0 /opt/allure
ln -s /opt/allure/bin/allure /usr/local/bin/allure
allure --version

# 退出容器
exit
```

#### 方法三：使用 Docker Compose

在 `docker-compose.yml` 中，为后端服务添加：

```yaml
services:
  backend:
    # ... 其他配置
    volumes:
      - /opt/allure:/opt/allure:ro  # 如果宿主机已安装
    environment:
      - PATH=/opt/allure/bin:${PATH}
```

## 验证安装

### 1. 检查命令是否可用
```bash
which allure
# 应该返回：/usr/local/bin/allure 或类似路径
```

### 2. 检查版本
```bash
allure --version
# 应该显示：2.x.x
```

### 3. 测试生成报告
```bash
# 创建测试结果目录
mkdir -p /tmp/allure-results

# 生成报告（需要先有测试结果）
allure generate /tmp/allure-results -o /tmp/allure-report --clean

# 打开报告
allure open /tmp/allure-report
```

## 常见问题排查

### 问题1：命令未找到
```bash
# 检查 PATH
echo $PATH

# 检查 allure 是否在 PATH 中
which allure

# 如果不在，手动添加到 PATH
export PATH=$PATH:/opt/allure/bin
```

### 问题2：权限问题
```bash
# 确保有执行权限
chmod +x /opt/allure/bin/allure

# 或使用 sudo
sudo chmod +x /opt/allure/bin/allure
```

### 问题3：Docker 容器中找不到
```bash
# 检查容器中的 PATH
docker exec -it <container_name> echo $PATH

# 检查是否安装
docker exec -it <container_name> which allure

# 如果未安装，按照上面的 Docker 安装方法操作
```

### 问题4：Python 包已安装但命令不可用
```bash
# allure-pytest 只是 Python 包，还需要安装命令行工具
pip install allure-pytest  # 这个已安装

# 但还需要安装 Allure 命令行工具（使用方法一或方法二）
```

## 快速修复脚本

### macOS/Linux 快速安装脚本
```bash
#!/bin/bash
# 快速安装 Allure

# 下载最新版本
VERSION="2.24.0"
wget https://github.com/allure-framework/allure2/releases/download/${VERSION}/allure-${VERSION}.tgz

# 解压
tar -xzf allure-${VERSION}.tgz

# 移动到系统目录
sudo mv allure-${VERSION} /opt/allure

# 创建符号链接
sudo ln -sf /opt/allure/bin/allure /usr/local/bin/allure

# 验证
allure --version

# 清理
rm allure-${VERSION}.tgz

echo "Allure 安装完成！"
```

### 使用脚本安装
```bash
# 保存为 install_allure.sh
chmod +x install_allure.sh
./install_allure.sh
```

## 安装后操作

1. **重启后端服务**（如果使用 Docker，重启容器）
   ```bash
   # Docker
   docker-compose restart backend
   
   # 或直接重启
   docker restart <container_name>
   ```

2. **重新执行测试任务**
   - 在测试任务页面，点击"重试"按钮
   - 或创建新的测试任务

3. **验证环境检查**
   - 查看任务执行日志
   - 应该不再出现 "Environment check failed: allure" 错误

## 检查清单

- [ ] Allure 已安装
- [ ] `allure --version` 可以正常显示版本
- [ ] `which allure` 可以找到命令路径
- [ ] 后端服务已重启
- [ ] 环境检查通过
- [ ] 测试任务可以正常执行

## 相关文件

- 环境检查代码：`backend/app/services/environment_checker.py`
- 测试执行代码：`backend/app/tasks/test_execution.py`
- Python 依赖：`backend/requirements.txt` (已包含 `allure-pytest`)

## 注意事项

1. **Python 包 vs 命令行工具**：
   - `allure-pytest` 是 Python 包，用于在测试代码中使用
   - `allure` 命令行工具是必需的，用于生成报告

2. **PATH 配置**：
   - 确保 Allure 在系统 PATH 中
   - 如果使用虚拟环境，确保 PATH 正确配置

3. **Docker 环境**：
   - 如果使用 Docker，需要在容器中安装
   - 或者挂载宿主机已安装的 Allure

4. **版本兼容性**：
   - 推荐使用 Allure 2.24.0 或更高版本
   - 确保与 `allure-pytest` 版本兼容

