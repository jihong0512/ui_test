FROM node:18-alpine

WORKDIR /app

# 复制package文件
COPY package*.json ./

# 设置清华镜像
RUN npm config set registry https://registry.npmmirror.com

# 安装依赖（使用--legacy-peer-deps解决TypeScript版本冲突）
RUN npm install --legacy-peer-deps && npm install ajv@^8.0.0 --legacy-peer-deps

# 复制应用代码
COPY . .

# 暴露端口
EXPOSE 3000

# 启动命令
CMD ["npm", "start"]

