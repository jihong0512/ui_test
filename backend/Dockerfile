FROM python:3.11-slim-bookworm

WORKDIR /app

# 使用阿里云Debian镜像源
RUN sed -i 's/deb.debian.org/mirrors.aliyun.com/g' /etc/apt/sources.list.d/debian.sources || \
    echo "deb https://mirrors.aliyun.com/debian/ bookworm main contrib non-free" > /etc/apt/sources.list

# 安装最小系统依赖（包括 Node.js 和 npm，以及 OpenCV 需要的系统库）
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    g++ \
    curl \
    ca-certificates \
    gnupg \
    android-tools-adb \
    libglib2.0-0 \
    libsm6 \
    libxext6 \
    libxrender-dev \
    libgomp1 \
    libgl1 \
    && curl -fsSL https://deb.nodesource.com/setup_18.x | bash - \
    && apt-get install -y --no-install-recommends nodejs \
    && node --version && npm --version \
    && rm -rf /var/lib/apt/lists/*

# 安装 Java（供 allure CLI 使用）并预装 Allure CLI，避免运行时重复安装
ARG ALLURE_VERSION=2.27.0
RUN apt-get update && apt-get install -y --no-install-recommends openjdk-17-jre-headless unzip \
    && mkdir -p /opt/allure \
    && cd /opt/allure \
    && curl -fsSL "https://github.com/allure-framework/allure2/releases/download/${ALLURE_VERSION}/allure-${ALLURE_VERSION}.zip" -o allure.zip \
    && unzip -qo allure.zip \
    && ln -sf /opt/allure/allure-${ALLURE_VERSION}/bin/allure /usr/local/bin/allure \
    && allure --version \
    && rm -rf /var/lib/apt/lists/* /opt/allure/allure.zip
ENV JAVA_HOME=/usr/lib/jvm/java-17-openjdk-amd64

# 设置时区为北京时间（UTC+8）
ENV TZ=Asia/Shanghai
RUN ln -snf /usr/share/zoneinfo/$TZ /etc/localtime && echo $TZ > /etc/timezone

# 设置pip镜像源（使用阿里云镜像源）
RUN pip config set global.index-url https://mirrors.aliyun.com/pypi/simple && \
    pip config set global.trusted-host mirrors.aliyun.com

# 复制依赖文件
COPY requirements.txt .

# 安装Python依赖（分批安装关键依赖）
RUN set -ex && \
    pip install --no-cache-dir fastapi==0.104.1 uvicorn[standard]==0.24.0 && \
    pip install --no-cache-dir pydantic==2.5.0 pydantic-settings==2.1.0 && \
    pip install --no-cache-dir sqlalchemy==2.0.23 aiomysql==0.2.0 && \
    pip install --no-cache-dir redis chromadb minio celery && \
    pip install --no-cache-dir python-multipart loguru tenacity pyyaml jinja2 && \
    pip install --no-cache-dir bcrypt==4.0.1 && \
    pip install --no-cache-dir "python-jose[cryptography]==3.3.0" "passlib[bcrypt]==1.7.4" && \
    pip install --no-cache-dir playwright==1.40.0 selenium==4.15.2 && \
    pip install --no-cache-dir httpx==0.25.2 aiohttp==3.9.1 && \
    pip install --no-cache-dir openai==1.3.7 anthropic==0.7.7 Pillow==10.1.0 && \
    pip install --no-cache-dir opencv-python==4.8.1.78 numpy==1.26.2 && \
    pip install --no-cache-dir appium-python-client==3.2.1 && \
    if ! pip install --no-cache-dir -r requirements.txt; then \
        echo "Some optional dependencies failed to install; continuing with core deps"; \
    fi && \
    pip install --no-cache-dir pytest==7.4.3 pytest-asyncio==0.21.1 pytest-cov==4.1.0 pytest-html==4.1.1 pytest-xdist==3.5.0 && \
    pip install --no-cache-dir allure-pytest==2.13.2 allure-python-commons==2.13.2 && \
    pip install --no-cache-dir "midscene-python>=0.1.0"

# 安装Playwright浏览器（仅安装chromium以减小镜像大小）
RUN playwright install chromium && \
    playwright install-deps chromium || echo "Playwright browser installation failed"

# Midscene Python SDK 已整合到 app/midscene/，使用本地代码，不再需要安装 CLI
# 如果需要使用 Midscene CLI，可以取消下面的注释：
# RUN npm config set registry https://registry.npmmirror.com && \
#     npm install -g midscene && \
#     midscene --version && \
#     echo "Midscene CLI installed successfully" || echo "Midscene CLI installation failed"

# 复制应用代码
COPY . .

# 暴露端口
EXPOSE 8000

# 启动命令
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]
