# Windows 10 快速部署指南

## 🚀 一键部署（3 步完成）

### 步骤 1: 安装 Docker Desktop

1. 下载: https://www.docker.com/products/docker-desktop/
2. 安装并重启电脑
3. 启动 Docker Desktop，等待图标变绿

### 步骤 2: 运行部署脚本

```powershell
# 以管理员身份打开 PowerShell
cd C:\path\to\uitest
.\docker_deploy_windows.bat
```

### 步骤 3: 访问系统

- **前端**: http://localhost:3009
- **API文档**: http://localhost:8007/docs
- **登录账号**: admin / admin123

---

## 📋 服务端口

| 服务 | 端口 | 说明 |
|------|------|------|
| 前端 | 3009 | Web 界面 |
| 后端API | 8007 | API 服务 |
| MySQL | 3312 | 数据库 |
| Redis | 6385 | 缓存 |
| MinIO | 9001 | 对象存储控制台 |
| Neo4j | 7474 | 图数据库 |

---

## 🔐 默认账号

- **系统管理员**: admin / admin123
- **MinIO**: minioadmin / minioadmin
- **Neo4j**: neo4j / password
- **MySQL**: root / 123456

---

## 🛠️ 常用命令

```powershell
# 启动服务
docker compose up -d

# 停止服务
docker compose down

# 查看日志
docker compose logs -f backend

# 查看状态
docker compose ps

# 重启服务
docker compose restart backend
```

---

## ❗ 常见问题

### Docker 启动失败
- 确保已启用虚拟化（BIOS 设置）
- 以管理员身份运行 Docker Desktop

### 端口被占用
- 修改 `docker-compose.yml` 中的端口映射

### 构建失败
- 配置 Docker 镜像加速
- 增加 Docker Desktop 内存分配（至少 4GB）

---

## 📚 详细文档

完整部署文档: [WINDOWS_DOCKER_DEPLOYMENT.md](./WINDOWS_DOCKER_DEPLOYMENT.md)

---

**部署时间**: 首次约 20-30 分钟，后续约 2-5 分钟

