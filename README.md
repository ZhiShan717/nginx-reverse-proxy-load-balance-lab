# Nginx 反向代理与负载均衡实验

本实验完成两道 Nginx 配置题：`/` 以 `try_files` 托管 Vue history 应用，`/api/` 反向代理并传递真实客户端 IP；随后用 `upstream` 对 `8080` / `8081` 两个 Spring Boot 实例做默认轮询，并加入 gzip、自签 HTTPS 和 HTTP→HTTPS 跳转。

题目原文见 [任务原文.txt](任务原文.txt)（由 [任务原文.png](任务原文.png) 提取）。

## 实测结果

| 要求 | 实测结果 | 证据 |
| --- | --- | --- |
| `/` 提供 Vue 静态资源（`try_files`） | `/` 返回 200、Vue `index.html`；直接刷新 history 路由 `/topology` 也返回同一入口文件 | `验证日志/verify-stage1.json`、`验证日志/verify-final.json` |
| `/api/` 反代到 8080 并传真实客户端 IP | Nginx `backend-a:8080` 返回 `instancePort=8080`；`realClientIp=172.30.250.1`、`remoteAddr=172.30.250.10`（Nginx 容器 IP）；受控客户端 `172.30.250.50` 发出的请求在后端日志显示 `realClientIp=172.30.250.50`、`remoteAddr=172.30.250.10` | `截图/提交框1_Nginx反向代理与真实IP/01...png`、`02...png`、`验证日志/backend-whoami.log` |
| 启动两个后端实例 8080 / 8081 并做 upstream 轮询 | 同一镜像分别以 8080、8081 启动；8 次连续 `/api/whoami` 的 `instancePort` 为 `8080 → 8081 → 8080 → 8081 → 8080 → 8081 → 8080 → 8081`，两端口各 4 次 | `验证日志/verify-stage2.json`、`截图/提交框2.../03...png` |
| gzip | HTTPS 的 Vite JS `105388 → 39829` 字节（减少 62.2%），CSS `17664 → 4678` 字节；`/api/whoami` JSON `210 → 171` 字节；均有 `Content-Encoding: gzip` 与 `Vary: Accept-Encoding`，解压后与 identity 响应一致 | `验证日志/verify-final.json`、`截图/提交框2.../04...png` |
| HTTP → HTTPS 跳转（自签） | `GET http://127.0.0.1:18088/topology?from=http` 返回 `301 Moved Permanently`，`Location: https://127.0.0.1:18443/topology?from=http`；HTTPS 首页/路由/API 均 200 | `验证日志/verify-final.json`、`截图/提交框2.../04...png`、`05...png` |

自动化验证合计 **18 项检查全部通过**：阶段一 6/6、阶段二 3/3、最终 9/9。最终截图由 Microsoft Edge headless 打开真实 `https://localhost:18443/` 并通过页面按钮发起请求；不是静态模拟数据。

## 端口与网络

| 组件 | 位置 | 端口 / 地址 |
| --- | --- | --- |
| Nginx 入口 | 容器 `nginx-proxy-lb-nginx` | 宿主 `127.0.0.1:18088 → 容器 8080`（HTTP，仅 301）<br>宿主 `127.0.0.1:18443 → 容器 8443`（HTTPS） |
| Nginx 在实验网络中的 IP | Compose 网络 | `172.30.250.10/24` |
| backend-a | 容器 `nginx-proxy-lb-backend-a` | `172.30.250.11/24:8080`，宿主 `127.0.0.1:8080` |
| backend-b | 容器 `nginx-proxy-lb-backend-b` | `172.30.250.12/24:8081`，宿主 `127.0.0.1:8081` |
| 受控客户端（一次性） | 同网络临时容器 | `172.30.250.50/24` |

`X-Real-IP` 来自 Nginx 的 `$remote_addr`。浏览器经 Windows→WSL Docker 端口发布进入时，Nginx 看到的是 Docker 网关地址 `172.30.250.1`；一次性客户端容器请求时，Nginx 看到的是 `172.30.250.50`。这两种情况下后端 `remoteAddr` 都是 Nginx 容器 IP `172.30.250.10`，证明真实客户端地址是经 `proxy_set_header` 传入，而不是 TCP 连接对端。

## 目录

```text
backend/                         Spring Boot 3.4.13 + Java 21 后端（8080/8081 同镜像）
vue-app/                         Vue 3 + Vite 观测台（首页、/topology、/guide）
vue-app/dist/                    已实测构建产物，挂载给 Nginx
nginx/
  nginx.stage1-proxy.conf        阶段一：单后端 8080 + try_files + proxy_set_header
  nginx.stage2-round-robin.conf  阶段二：upstream 8080/8081 默认轮询（HTTP）
  nginx.conf                     最终：upstream + gzip + HTTP→HTTPS + 自签 TLS
  certs/lab.crt, lab.key         自签证书（SAN localhost, 127.0.0.1；仅本机演示）
docker-compose.yml               两个后端 + 1 个 Nginx；固定网络与 IP
scripts/switch-nginx.sh          切换 stage1 / stage2 / final 配置
scripts/verify_lab.py            阶段化真实 HTTP(S) 验证，输出 JSON 证据
任务原文.txt / 任务原文.png      用户题目及文字转写
截图/提交框1_Nginx反向代理与真实IP/
截图/提交框2_负载均衡与gzip_HTTPS/
验证日志/                        构建日志、验证 JSON、后端原始 WHOAMI 日志、证书/版本
Nginx反向代理与负载均衡实验报告.docx
提交说明.txt / 提交记录.txt
```

## 复现步骤（WSL Ubuntu）

前置：WSL2 Docker Engine/Compose、JDK 21、Maven 3.9.9、Node.js 24。本机已有 Temurin 21 JRE 基础镜像 `springboot-demo:1.0`，`backend/Dockerfile` 复用它作为后端 JRE 基底；Nginx 使用固定 digest 的 Chainguard 无发行版镜像（`nginx/1.31.11`）。在带网络的机器上可直接 `docker compose build` 和 `docker compose up` 复现。

```bash
cd "/mnt/c/Users/34639/Desktop/codework/Nginx反向代理与负载均衡作业"

# 1. 前端构建（得到 vue-app/dist，已随仓库保留本次真实产物）
cd vue-app
npm ci
npm run build
cd ..

# 2. 后端编译 + 3 个单元测试
cd backend
JAVA_HOME=/usr/lib/jvm/java-21-openjdk-amd64 \
  /mnt/d/maven/apache-maven-3.9.9-bin/apache-maven-3.9.9/bin/mvn \
  -B -ntp -s ../scripts/maven-settings.xml -gs ../scripts/maven-settings.xml \
  -Dmaven.repo.local=/tmp/nginx-proxy-lb-maven clean package
cd ..

# 3. 构建后端镜像并启动两个实例
docker compose build
docker compose up -d backend-a backend-b

# 4. 阶段一：单后端 8080 反代 + try_files + 真实 IP
bash scripts/switch-nginx.sh stage1
python3 scripts/verify_lab.py --phase stage1 --output 验证日志/verify-stage1.json

# 5. 阶段二：upstream 8080/8081 默认轮询（HTTP）
bash scripts/switch-nginx.sh stage2
python3 scripts/verify_lab.py --phase stage2 --output 验证日志/verify-stage2.json

# 6. 最终：gzip + HTTP→HTTPS + 自签 TLS
bash scripts/switch-nginx.sh final
python3 scripts/verify_lab.py --phase final --output 验证日志/verify-final.json
```

最终入口：`https://localhost:18443/`（自签证书，浏览器首次访问需自行信任或忽略证书告警）；`http://localhost:18088/` 只返回 301。`scripts/switch-nginx.sh` 通过 `NGINX_CONF` 环境变量只替换挂载的配置文件，不会删除后端数据。

### 手工查看三个关键点

```bash
# /api/ 响应里的 instancePort 与 IP 字段
curl -sk https://localhost:18443/api/whoami

# HTTP 跳转 + gzip：看 Location、Content-Encoding、Vary
curl -sS -D - -o /dev/null 'http://127.0.0.1:18088/topology?from=http'
curl -sk -D - -o /dev/null -H 'Accept-Encoding: gzip' https://127.0.0.1:18443/api/whoami

# 后端实际打印的 WHOAMI 行
docker logs nginx-proxy-lb-backend-a 2>&1 | grep WHOAMI | tail -n 5
docker logs nginx-proxy-lb-backend-b 2>&1 | grep WHOAMI | tail -n 5
```

## 设计与注意事项

- **反向代理**：`location / { try_files $uri $uri/ /index.html; }` 让 Vue Router history 子路由刷新不 404；`location /api/ { proxy_pass ...; }` 透传原路径；`proxy_set_header Host $host`、`X-Real-IP $remote_addr`、`X-Forwarded-For $proxy_add_x_forwarded_for`、`X-Forwarded-Proto $scheme`。
- **真实 IP**：后端同时返回 `realClientIp`（读 `X-Real-IP`）和 `remoteAddr`（Servlet 的 TCP 对端）。实测浏览器 `realClientIp=172.30.250.1`，`remoteAddr=172.30.250.10`；有独立客户端容器时 `realClientIp=172.30.250.50`。直连后端 `127.0.0.1:8080` 无 `X-Real-IP`，`realClientIp=null`，作为反证。
- **负载均衡**：`upstream backend_pool { server backend-a:8080; server backend-b:8081; }`；不设置 weight、不加 `ip_hash`，使用 Nginx 默认轮询。为让单机实验稳定观察，`stage2` 与最终配置设为 `worker_processes 1;`，因为 Nginx 的 upstream 轮询状态由各 worker 独立维护；多个 worker 时首个请求都可能从第一个 server 开始，观察到的端口序列会受连接落到的 worker 影响。
- **gzip**：`gzip on; gzip_vary on; gzip_comp_level 6; gzip_min_length 256; gzip_proxied any; gzip_types text/plain text/css text/javascript application/javascript application/json application/xml image/svg+xml;`。`/api/` 中 `proxy_set_header Accept-Encoding ""` 由 Nginx 统一压缩，避免重复压缩。
- **HTTPS**：HTTP server 只执行 `return 301 https://$host:18443$request_uri;`；HTTPS server `listen 8443 ssl; http2 on;`。自签证书 `CN=localhost`，SAN 为 `DNS:localhost, IP:127.0.0.1`，有效期 2026-12-23 至 2027-01-22；仅本机演示使用。
- **两实例**：同一镜像 `nginx-proxy-lb-backend:20261223`，Compose 用 `SERVER_PORT=8080` / `8081` 注入端口。应用 `/api/health` 供 Compose healthcheck，`/api/whoami` 返回端口、IP、协议与时间；日志打印 `WHOAMI instancePort=... realClientIp=... remoteAddr=...`。
- **前端**：Vue 3 + Vite + vue-router；首页只请求相对路径 `/api/whoami` 并显示最近响应、端口总数和请求记录；`/topology` 和 `/guide` 为 history 路由，直接刷新可验证 `try_files`。无外部 CDN 资源。

## 验证证据与截图

- [截图/提交框1_Nginx反向代理与真实IP](截图/提交框1_Nginx反向代理与真实IP)：`01_Nginx反向代理_真实IP对照.png`（HTTPS 首页和 IP 对照）、`02_后端日志_真实客户端IP.png`（受控客户端 .50 / 浏览器 .1 / remoteAddr .10 的后端日志）；每张 PNG 均有同名 `-截图文字.txt`。
- [截图/提交框2_负载均衡与gzip_HTTPS](截图/提交框2_负载均衡与gzip_HTTPS)：`03_轮询负载均衡_8次交替.png`、`04_HTTP跳转HTTPS与gzip响应.png`、`05_最终端到端验证_PASS.png`；每张 PNG 均有同名 `-截图文字.txt`。
- `验证日志/verify-stage1.json`（6/6）、`verify-stage2.json`（3/3）、`verify-final.json`（9/9）为真实请求记录（含状态码、响应头、原始/解码体字节数、SHA256）；`verify-*-console.txt` 为终端输出。
- `验证日志/backend-whoami.log` 为两后端真实原始日志（含 `WHOAMI` 行）；`network-ips.txt` 为容器 IP 映射和一次性客户端响应；`tls-certificate.txt`、`runtime-info.txt`、`maven-build.txt`、`vite-build.txt` 为环境/版本证据。
- `验证日志/ui-evidence.json` 记录 Edge 页面初始状态、8 次点击后的端口序列、浏览器 301 导航记录与 8 个真实 `/api/whoami` 响应；`dom-home-initial.txt` / `dom-home-burst.txt` 是页面 `innerText` 原始采样。

## Git

仓库：<https://github.com/ZhiShan717/nginx-reverse-proxy-load-balance-lab>（`main`）。最终提交哈希、远端核验与工作区状态见 [提交记录.txt](提交记录.txt)。本次按用户要求不生成 ZIP，交付物保留在本地任务目录和 Git 仓库。

## 参考资料

- Nginx `proxy_set_header` / 反向代理：<https://nginx.org/en/docs/http/ngx_http_proxy_module.html>
- Nginx `upstream` 负载均衡（默认 round-robin）：<https://nginx.org/en/docs/http/ngx_http_upstream_module.html>
- Nginx `gzip`：<https://nginx.org/en/docs/http/ngx_http_gzip_module.html>
- Nginx `ssl` / HTTP→HTTPS：<https://nginx.org/en/docs/http/ngx_http_ssl_module.html>
