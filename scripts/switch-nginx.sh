#!/usr/bin/env bash
set -euo pipefail

# 用法：bash scripts/switch-nginx.sh stage1|stage2|final
# stage1：单后端 8080 + 静态 try_files + 转发真实客户端 IP
# stage2：upstream 两个实例轮询（HTTP）
# final ：upstream + gzip + HTTP→HTTPS 跳转 + 自签 TLS
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

case "${1:-final}" in
  stage1) CONF="./nginx/nginx.stage1-proxy.conf" ;;
  stage2) CONF="./nginx/nginx.stage2-round-robin.conf" ;;
  final)  CONF="./nginx/nginx.conf" ;;
  *) echo "usage: $0 stage1|stage2|final" >&2; exit 2 ;;
esac

export NGINX_CONF="$CONF"
echo "NGINX_CONF=$NGINX_CONF"
docker compose up -d --force-recreate --no-deps nginx
