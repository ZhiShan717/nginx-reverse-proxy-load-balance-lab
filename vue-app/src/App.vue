<script setup>
import { RouterLink, RouterView, useRoute } from 'vue-router'

const route = useRoute()
const here = window.location

const navItems = [
  { to: '/', label: '请求观测台' },
  { to: '/topology', label: '代理拓扑' },
  { to: '/guide', label: '验证指南' },
]
</script>

<template>
  <div class="viewport">
    <div class="glow glow-a"></div>
    <div class="glow glow-b"></div>

    <header class="topbar">
      <RouterLink to="/" class="brand" aria-label="返回请求观测台">
        <span class="brand-mark">N</span>
        <span class="brand-copy">
          <strong>Nginx 观测台</strong>
          <small>REVERSE PROXY · LOAD BALANCE · TLS</small>
        </span>
      </RouterLink>

      <nav class="nav" aria-label="页面导航">
        <RouterLink
          v-for="item in navItems"
          :key="item.to"
          :to="item.to"
          active-class="is-active"
          class="nav-link"
        >
          {{ item.label }}
        </RouterLink>
      </nav>

      <div class="origin-chip" :title="here.origin">
        <span class="origin-dot"></span>
        <span class="origin-label">当前入口</span>
        <code>{{ here.protocol }}//{{ here.host }}</code>
      </div>
    </header>

    <main>
      <RouterView />
    </main>

    <footer class="footer">
      <span>Nginx → <code>/api/</code> → upstream round-robin → Spring Boot 8080 / 8081</span>
      <span>Vue 3 + Vite · HTTPS 自签 · gzip · try_files</span>
    </footer>
  </div>
</template>
