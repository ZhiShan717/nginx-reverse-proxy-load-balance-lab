<script setup>
import { RouterLink } from 'vue-router'
</script>

<template>
  <section class="subpage-head">
    <span class="eyebrow"><i></i> VERIFICATION /guide</span>
    <h1>从请求头，到轮询，<em>逐步验证。</em></h1>
    <p>本页列出实验的四个观察点；真实结果、原始日志与截图保存在项目验证材料中。</p>
  </section>

  <section class="guide-grid four-col">
    <article class="step-card">
      <div class="step-head"><span>01</span><small>REAL IP</small></div>
      <h2>看真实客户端 IP</h2>
      <p>请求 <code>/api/whoami</code>。后端打印 <code>realClientIp</code> 与 <code>remoteAddr</code>；后者应为 Nginx 容器 IP，前者由 <code>proxy_set_header</code> 传入且不等于它。</p>
    </article>
    <article class="step-card">
      <div class="step-head"><span>02</span><small>ROUND ROBIN</small></div>
      <h2>连续请求看端口</h2>
      <p>upstream 中列出 <code>backend-a:8080</code> 与 <code>backend-b:8081</code>。连续请求时，返回的 <code>instancePort</code> 应在两个端口间交替。</p>
    </article>
    <article class="step-card">
      <div class="step-head"><span>03</span><small>GZIP</small></div>
      <h2>检查压缩头</h2>
      <p>带 <code>Accept-Encoding: gzip</code> 请求 JS 或 JSON，响应应带 <code>Content-Encoding: gzip</code>、<code>Vary: Accept-Encoding</code>。</p>
    </article>
    <article class="step-card">
      <div class="step-head"><span>04</span><small>HTTPS</small></div>
      <h2>验证跳转与证书</h2>
      <p><code>curl -I http://localhost:18088/</code> 应返回 301 与 HTTPS Location；使用自签证书访问 <code>https://localhost:18443/</code> 返回 200。</p>
    </article>
  </section>

  <section class="code-section">
    <div class="section-heading">
      <div>
        <span class="eyebrow"><i></i> WHAT TO LOOK FOR</span>
        <h2>三个关键观察点</h2>
      </div>
      <span class="pill-note">可复现</span>
    </div>
    <div class="checkout-grid">
      <div class="checkout-card">
        <span class="checkout-code">X-Real-IP</span>
        <h3>由 Nginx 写入</h3>
        <p><code>proxy_set_header X-Real-IP $remote_addr;</code></p>
      </div>
      <div class="checkout-card">
        <span class="checkout-code accent-code">upstream</span>
        <h3>默认轮询</h3>
        <p>不加 <code>ip_hash</code>、不写权重，逐请求轮转两个 server。</p>
      </div>
      <div class="checkout-card">
        <span class="checkout-code green-code">301 + gzip</span>
        <h3>HTTPS 与压缩</h3>
        <p>HTTP server 只返回 301；HTTPS server 承载全部页面与 API。</p>
      </div>
    </div>
  </section>

  <div class="next-row">
    <RouterLink to="/topology" class="button button-ghost">← 查看代理拓扑</RouterLink>
    <RouterLink to="/" class="button button-primary">回到观测台 <span>→</span></RouterLink>
  </div>
</template>
