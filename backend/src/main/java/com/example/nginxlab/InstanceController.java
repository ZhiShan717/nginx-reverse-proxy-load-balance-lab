package com.example.nginxlab;

import java.time.Instant;
import java.util.LinkedHashMap;
import java.util.Map;

import jakarta.servlet.http.HttpServletRequest;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

/**
 * 每个后端实例都运行同一份代码，只通过 server.port 区分 8080 / 8081。
 * /api/whoami 同时返回 Nginx 写入的真实客户端 IP 头和后端 TCP 对端地址，
 * 用于证明后者是 Nginx 容器，而前者不是。
 */
@RestController
@RequestMapping("/api")
public class InstanceController {

    private static final Logger log = LoggerFactory.getLogger(InstanceController.class);

    private final int serverPort;

    public InstanceController(@Value("${server.port:8080}") int serverPort) {
        this.serverPort = serverPort;
    }

    @GetMapping("/health")
    public Map<String, Object> health() {
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("status", "UP");
        body.put("instancePort", serverPort);
        return body;
    }

    @GetMapping("/whoami")
    public Map<String, Object> whoami(HttpServletRequest request) {
        String realClientIp = request.getHeader("X-Real-IP");
        String xForwardedFor = request.getHeader("X-Forwarded-For");
        String xForwardedProto = request.getHeader("X-Forwarded-Proto");
        String remoteAddr = request.getRemoteAddr();

        log.info(
                "WHOAMI instancePort={} realClientIp={} remoteAddr={} xForwardedFor={} xForwardedProto={} uri={}",
                serverPort, realClientIp, remoteAddr, xForwardedFor, xForwardedProto, request.getRequestURI());

        Map<String, Object> body = new LinkedHashMap<>();
        body.put("instancePort", serverPort);
        body.put("realClientIp", realClientIp);
        body.put("remoteAddr", remoteAddr);
        body.put("xForwardedFor", xForwardedFor);
        body.put("xForwardedProto", xForwardedProto);
        body.put("requestUri", request.getRequestURI());
        body.put("observedAt", Instant.now().toString());
        return body;
    }
}
