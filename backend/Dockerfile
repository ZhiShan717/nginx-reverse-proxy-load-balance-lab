# 复用本机已有的 Temurin 21 JRE 基础镜像（预存的 springboot-demo:1.0），离线构建本实验后端。
FROM springboot-demo:1.0

LABEL org.opencontainers.image.title="nginx-proxy-load-balance-backend"
LABEL org.opencontainers.image.description="Spring Boot backend with port identity and forwarded IP observability"

WORKDIR /app
COPY target/app.jar /app/app.jar

# 同一个镜像会被启动为 SERVER_PORT=8080 和 SERVER_PORT=8081 两个实例。
EXPOSE 8080 8081
