#!/usr/bin/env python3
"""真实 HTTP 验证 Nginx 反向代理、真实客户端 IP、轮询、gzip 和 HTTPS 跳转。

在 WSL 中、对应阶段配置生效后运行：
  python3 scripts/verify_lab.py --phase stage1 --output 验证日志/verify-stage1.json
  python3 scripts/verify_lab.py --phase stage2 --output 验证日志/verify-stage2.json
  python3 scripts/verify_lab.py --phase final  --output 验证日志/verify-final.json

脚本只发送 HTTP(S) GET；HTTPS 使用未校验证书上下文是为了测试本地自签证书。
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import http.client
import json
import re
import ssl
import sys
from datetime import datetime
from pathlib import Path


NGINX_IP = "172.30.250.10"
BACKEND_A_IP = "172.30.250.11"
BACKEND_B_IP = "172.30.250.12"


class Lab:
    def __init__(self, nginx_ip: str):
        self.nginx_ip = nginx_ip
        self.records = []
        self.checks = []

    def get(self, group, *, port, path, scheme="http", headers=None):
        request_headers = dict(headers or {})
        if scheme == "https":
            context = ssl._create_unverified_context()
            connection = http.client.HTTPSConnection("127.0.0.1", port, timeout=20, context=context)
        else:
            connection = http.client.HTTPConnection("127.0.0.1", port, timeout=20)
        try:
            connection.request("GET", path, headers=request_headers)
            response = connection.getresponse()
            raw_body = response.read()
            header_pairs = [[name, value] for name, value in response.getheaders()]
            status = response.status
            reason = response.reason
        finally:
            connection.close()

        header_map = {name.lower(): value for name, value in header_pairs}
        decoded_body = raw_body
        compressed = header_map.get("content-encoding", "").lower() == "gzip"
        if compressed:
            try:
                decoded_body = gzip.decompress(raw_body)
            except (OSError, EOFError):
                decoded_body = b""
        content_type = header_map.get("content-type", "")
        record = {
            "seq": len(self.records) + 1,
            "group": group,
            "scheme": scheme,
            "port": port,
            "path": path,
            "status": status,
            "reason": reason,
            "contentType": content_type,
            "headers": header_pairs,
            "rawBodyBytes": len(raw_body),
            "rawBodySha256": hashlib.sha256(raw_body).hexdigest(),
            "decodedBodyBytes": len(decoded_body),
            "decodedBodySha256": hashlib.sha256(decoded_body).hexdigest(),
            "gzipDecoded": compressed,
        }
        if content_type.startswith("text/html") or content_type.startswith("application/json"):
            record["decodedText"] = decoded_body.decode("utf-8", errors="replace")
        self.records.append(record)
        return record, raw_body, decoded_body

    @staticmethod
    def header(record, name):
        for key, value in record["headers"]:
            if key.lower() == name.lower():
                return value
        return ""

    def check(self, name, condition, detail=""):
        self.checks.append({"name": name, "passed": bool(condition), "detail": detail})
        print(f"[{'PASS' if condition else 'FAIL'}] {name}" + (f" :: {detail}" if detail else ""))
        if not condition:
            raise AssertionError(name)

    def json_of(self, record):
        return json.loads(record.get("decodedText", "{}"))


def asset_paths(text):
    js = re.search(r'src="(/assets/[^"]+\.js)"', text)
    css = re.search(r'href="(/assets/[^"]+\.css)"', text)
    if not js or not css:
        raise AssertionError("index.html 中找不到 Vite 哈希资源")
    return js.group(1), css.group(1)


def run_stage1(lab):
    root, _, _ = lab.get("stage1-home", port=18088, path="/")
    js_path, css_path = asset_paths(root.get("decodedText", ""))
    lab.check(
        "题一：Nginx 的 / 返回 Vue 构建的 index.html（HTTP 200）",
        root["status"] == 200
        and '<div id="app"></div>' in root.get("decodedText", "")
        and js_path in root.get("decodedText", ""),
        f"status={root['status']} bytes={root['decodedBodyBytes']}",
    )
    topology, _, _ = lab.get("stage1-try-files", port=18088, path="/topology")
    lab.check(
        "题一：try_files 将 /topology 回退到同一 index.html",
        topology["status"] == 200 and topology["decodedBodySha256"] == root["decodedBodySha256"],
        f"status={topology['status']} sameHash={topology['decodedBodySha256'] == root['decodedBodySha256']}",
    )

    who, _, _ = lab.get("stage1-whoami-via-nginx", port=18088, path="/api/whoami")
    data = lab.json_of(who)
    lab.check(
        "题一：/api/whoami 经 Nginx 到后端，返回 instancePort=8080 与 HTTP 200",
        who["status"] == 200 and data.get("instancePort") == 8080,
        f"instancePort={data.get('instancePort')}",
    )
    lab.check(
        "题一：后端拿到的 realClientIp（X-Real-IP）存在，且不等于 remoteAddr（Nginx 容器 IP）",
        bool(data.get("realClientIp"))
        and data.get("realClientIp") != data.get("remoteAddr")
        and data.get("remoteAddr") == lab.nginx_ip,
        f"realClientIp={data.get('realClientIp')} remoteAddr={data.get('remoteAddr')} nginxIp={lab.nginx_ip}",
    )
    lab.check(
        "题一：X-Forwarded-For 与 X-Forwarded-Proto 均由 proxy_set_header 传入",
        data.get("xForwardedFor") == data.get("realClientIp") and data.get("xForwardedProto") == "http",
        f"X-Forwarded-For={data.get('xForwardedFor')} X-Forwarded-Proto={data.get('xForwardedProto')}",
    )
    direct, _, _ = lab.get("stage1-direct-backend-a", port=8080, path="/api/whoami")
    direct_data = lab.json_of(direct)
    lab.check(
        "题一对照：直连后端 8080 时没有 X-Real-IP（realClientIp=null），remoteAddr 为直连来源",
        direct["status"] == 200
        and direct_data.get("realClientIp") is None
        and direct_data.get("remoteAddr") != lab.nginx_ip,
        f"realClientIp={direct_data.get('realClientIp')} remoteAddr={direct_data.get('remoteAddr')}",
    )


def run_stage2(lab):
    ports = []
    responses = []
    for index in range(1, 9):
        record, _, _ = lab.get("stage2-round-robin", port=18088, path=f"/api/whoami?n={index}")
        data = lab.json_of(record)
        ports.append(data.get("instancePort"))
        responses.append(data)
    lab.check(
        "题二：upstream 默认轮询，8 次连续 /api/whoami 在 8080/8081 间逐次交替",
        ports in ([8080, 8081] * 4, [8081, 8080] * 4),
        " → ".join(str(port) for port in ports),
    )
    lab.check(
        "题二：两个实例都实际收到 4 次请求，且响应均携带端口号",
        ports.count(8080) == 4 and ports.count(8081) == 4,
        f"8080×{ports.count(8080)} 8081×{ports.count(8081)}",
    )
    lab.check(
        "题二：轮询期间客户端 IP 头仍被转发，remoteAddr 始终为 Nginx 地址",
        all(item.get("realClientIp") and item.get("remoteAddr") == lab.nginx_ip for item in responses),
        f"realClientIp={responses[0].get('realClientIp')} remoteAddr={responses[0].get('remoteAddr')}",
    )


def run_final(lab):
    # 1) HTTP→HTTPS redirect
    redirect, _, _ = lab.get("final-http-redirect", port=18088, path="/topology?from=http")
    location = lab.header(redirect, "location")
    lab.check(
        "题二：HTTP 访问返回 301，并跳转到 HTTPS 的同一路径（保留查询串）",
        redirect["status"] == 301
        and location.startswith("https://127.0.0.1:18443/")
        and location.endswith("/topology?from=http"),
        f"status={redirect['status']} Location={location}",
    )

    # 2) HTTPS static app and SPA fallback
    root, _, _ = lab.get("final-https-home", scheme="https", port=18443, path="/")
    js_path, css_path = asset_paths(root.get("decodedText", ""))
    lab.check(
        "题二：HTTPS 首页 200，自签证书下返回 Vue index.html",
        root["status"] == 200 and '<div id="app"></div>' in root.get("decodedText", ""),
        f"status={root['status']} bytes={root['decodedBodyBytes']} server={lab.header(root, 'server')}",
    )
    topology, _, _ = lab.get("final-https-try-files", scheme="https", port=18443, path="/topology")
    lab.check(
        "最终：HTTPS 下 /topology 经 try_files 回退到同一 index.html",
        topology["status"] == 200 and topology["decodedBodySha256"] == root["decodedBodySha256"],
        f"status={topology['status']} sameHash={topology['decodedBodySha256'] == root['decodedBodySha256']}",
    )

    # 3) gzip on static JS/CSS
    js_identity, _, js_identity_body = lab.get(
        "final-js-identity", scheme="https", port=18443, path=js_path, headers={"Accept-Encoding": "identity"}
    )
    js_gzip, js_raw, js_decoded = lab.get(
        "final-js-gzip", scheme="https", port=18443, path=js_path, headers={"Accept-Encoding": "gzip"}
    )
    lab.check(
        "题二 gzip：HTTPS 静态 JS 返回 Content-Encoding: gzip + Vary: Accept-Encoding，解压后与原文一致",
        js_identity["status"] == 200
        and js_gzip["status"] == 200
        and "gzip" in lab.header(js_gzip, "content-encoding").lower()
        and "accept-encoding" in lab.header(js_gzip, "vary").lower()
        and js_decoded == js_identity_body
        and len(js_raw) < len(js_identity_body),
        f"identity={len(js_identity_body)} gzip={len(js_raw)} → {((len(js_identity_body)-len(js_raw))/len(js_identity_body)*100):.1f}% smaller",
    )
    css_identity, _, css_identity_body = lab.get(
        "final-css-identity", scheme="https", port=18443, path=css_path, headers={"Accept-Encoding": "identity"}
    )
    css_gzip, css_raw, css_decoded = lab.get(
        "final-css-gzip", scheme="https", port=18443, path=css_path, headers={"Accept-Encoding": "gzip"}
    )
    lab.check(
        "题二 gzip：HTTPS 静态 CSS 也以 gzip 返回，解压后与原文一致",
        css_identity["status"] == 200
        and css_gzip["status"] == 200
        and "gzip" in lab.header(css_gzip, "content-encoding").lower()
        and css_decoded == css_identity_body
        and len(css_raw) < len(css_identity_body),
        f"identity={len(css_identity_body)} gzip={len(css_raw)}",
    )

    # 4) HTTPS API round-robin + gzip + real IP
    ports = []
    api_records = []
    for index in range(1, 9):
        record, raw, decoded = lab.get(
            "final-api-round-robin-gzip",
            scheme="https",
            port=18443,
            path=f"/api/whoami?n={index}",
            headers={"Accept-Encoding": "gzip"},
        )
        data = json.loads(decoded)
        ports.append(data.get("instancePort"))
        api_records.append((record, raw, data))
    lab.check(
        "最终：HTTPS 下的 /api/ 仍使用 upstream 轮询，8 次在 8080/8081 间逐次交替",
        ports in ([8080, 8081] * 4, [8081, 8080] * 4),
        " → ".join(str(port) for port in ports),
    )
    first_record, first_raw, first_data = api_records[0]
    lab.check(
        "最终：HTTPS API 的 JSON 响应被 gzip 压缩（Content-Encoding: gzip），解码可用",
        "gzip" in lab.header(first_record, "content-encoding").lower()
        and first_record["gzipDecoded"]
        and len(first_raw) < first_record["decodedBodyBytes"],
        f"gzip={len(first_raw)} identity={first_record['decodedBodyBytes']} header={lab.header(first_record, 'content-encoding')}",
    )
    lab.check(
        "最终：每个 HTTPS API 响应仍带正确代理头（X-Forwarded-Proto=https），IP 头不等于 Nginx IP",
        all(
            data.get("xForwardedProto") == "https"
            and data.get("realClientIp")
            and data.get("realClientIp") != data.get("remoteAddr")
            and data.get("remoteAddr") == lab.nginx_ip
            for _, _, data in api_records
        ),
        f"realClientIp={first_data.get('realClientIp')} remoteAddr={first_data.get('remoteAddr')} proto={first_data.get('xForwardedProto')}",
    )
    lab.check(
        "最终：API gzip 响应带 Vary: Accept-Encoding",
        all("accept-encoding" in lab.header(record, "vary").lower() for record, _, _ in api_records),
        f"Vary={lab.header(first_record, 'vary')}",
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", choices=["stage1", "stage2", "final"], required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--nginx-ip", default=NGINX_IP)
    args = parser.parse_args()
    lab = Lab(args.nginx_ip)
    started = datetime.now().astimezone().isoformat(timespec="seconds")
    result = {"phase": args.phase, "startedAt": started, "status": "failed", "nginxIp": args.nginx_ip}
    exit_code = 1
    try:
        {"stage1": run_stage1, "stage2": run_stage2, "final": run_final}[args.phase](lab)
        result["status"] = "passed"
        exit_code = 0
    except Exception as error:  # noqa: BLE001 - preserve failure evidence
        result["error"] = f"{type(error).__name__}: {error}"
        print(f"[ERROR] {result['error']}", file=sys.stderr)
    finally:
        result["finishedAt"] = datetime.now().astimezone().isoformat(timespec="seconds")
        result["passedChecks"] = sum(1 for check in lab.checks if check["passed"])
        result["failedChecks"] = sum(1 for check in lab.checks if not check["passed"])
        result["checks"] = lab.checks
        result["requests"] = lab.records
        output = Path(args.output)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print()
        print(f"RESULT: {args.phase.upper()} {result['status'].upper()} | passed={result['passedChecks']} failed={result['failedChecks']} requests={len(lab.records)}")
        print(f"EVIDENCE: {args.output}")
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
