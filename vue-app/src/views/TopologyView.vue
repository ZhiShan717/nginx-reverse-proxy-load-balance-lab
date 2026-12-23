<script setup>
import { RouterLink } from 'vue-router'
</script>

<template>
  <section class="subpage-head">
    <span class="eyebrow"><i></i> REQUEST PATH /topology</span>
    <h1>一个入口，<em>两条去向。</em></h1>
    <p>
      同一个 Nginx 服务既托管 Vue 构建产物，也把 <code>/api/</code> 交给 upstream。
      本页是 History 路由，直接刷新仍由 <code>try_files</code> 回退到 <code>index.html</code>。
    </p>
  </section>

  <section class="topology-board">
    <div class="topo-flow">
      <div class="topo-node entry-node">
        <span class="node-chip">CLIENT</span>
        <h2>浏览器</h2>
        <p>访问 <code>https://localhost:18443</code></p>
        <small>HTTP 端口 18088 只做 301 跳转</small>
      </div>
      <div class="flow-arrow"><span></span><b>HTTPS</b></div>
      <div class="topo-node nginx-node">
        <span class="node-chip nginx-chip">NGINX</span>
        <h2>反向代理 · TLS 终点</h2>
        <p><code>172.30.250.10</code></p>
        <small>proxy_set_header 写入客户端 IP；gzip on</small>
      </div>
      <div class="flow-arrow split"><span></span><b>按 URI 分流</b></div>
      <div class="topo-branches">
        <div class="topo-node branch-node static-node">
          <span class="node-chip">/ · TRY_FILES</span>
          <h2>Vue 静态资源</h2>
          <p><code>/usr/share/nginx/html</code></p>
          <small>vue-app/dist → index.html</small>
        </div>
        <div class="topo-node branch-node upstream-node">
          <span class="node-chip">/api/ · UPSTREAM</span>
          <h2>backend_pool</h2>
          <div class="mini-backends">
            <span>backend-a :8080</span>
            <span>backend-b :8081</span>
          </div>
          <small>默认 round-robin，逐请求轮询</small>
        </div>
      </div>
    </div>

    <aside class="topo-side">
      <div class="side-kicker">TWO REQUIRED HEADERS</div>
      <h2>后端同时看见两种地址</h2>
      <div class="address-row">
        <span class="address-dot ip-real"></span>
        <div><small>realClientIp · X-Real-IP</small><code>172.30.250.1</code></div>
      </div>
      <div class="address-row">
        <span class="address-dot ip-peer"></span>
        <div><small>remoteAddr · TCP peer</small><code>172.30.250.10</code></div>
      </div>
      <p>
        前者是 Nginx 通过 <code>proxy_set_header X-Real-IP $remote_addr;</code>
        传下来的真实客户端；后者是后端连接的 Nginx 容器本身。
      </p>
    </aside>
  </section>

  <section class="feature-grid three-col">
    <article class="feature-card">
      <span class="card-number">01</span>
      <span class="feature-glyph glyph-static">⌂</span>
      <h2>静态入口</h2>
      <p><code>location / { try_files $uri $uri/ /index.html; }</code> 保证 /topology 刷新不 404。</p>
    </article>
    <article class="feature-card">
      <span class="card-number">02</span>
      <span class="feature-glyph glyph-api">⇄</span>
      <h2>同源 API</h2>
      <p>Vue 只请求相对路径 <code>/api/whoami</code>；浏览器不需要知道后端端口，也不存在跨域。</p>
    </article>
    <article class="feature-card">
      <span class="card-number">03</span>
      <span class="feature-glyph glyph-tls">⌁</span>
      <h2>入口安全与性能</h2>
      <p>HTTP 301 → HTTPS；gzip 同时覆盖静态 JS 与 JSON API，返回实例端口便于观测。</p>
    </article>
  </section>

  <div class="next-row">
    <RouterLink to="/" class="button button-ghost">← 返回观测台</RouterLink>
    <RouterLink to="/guide" class="button button-primary">查看验证指南 <span>→</span></RouterLink>
  </div>
</template>
