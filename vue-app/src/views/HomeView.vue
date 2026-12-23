<script setup>
import { computed, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'

const records = ref([])
const busy = ref(false)
const error = ref('')
let nextSequence = 1

const latest = computed(() => records.value[records.value.length - 1] || null)
const counts = computed(() => {
  const result = { 8080: 0, 8081: 0 }
  for (const record of records.value) {
    result[record.instancePort] = (result[record.instancePort] || 0) + 1
  }
  return result
})

async function fetchWhoami() {
  const response = await fetch('/api/whoami', {
    method: 'GET',
    cache: 'no-store',
    headers: { Accept: 'application/json' },
  })
  if (!response.ok) throw new Error(`/api/whoami 返回 HTTP ${response.status}`)
  const payload = await response.json()
  return { ...payload, status: response.status, seq: nextSequence++ }
}

async function sendOne() {
  if (busy.value) return
  busy.value = true
  error.value = ''
  try {
    records.value.push(await fetchWhoami())
    if (records.value.length > 16) records.value.shift()
  } catch (exception) {
    error.value = exception.message || '请求失败'
  } finally {
    busy.value = false
  }
}

async function sendBurst() {
  if (busy.value) return
  busy.value = true
  error.value = ''
  try {
    for (let index = 0; index < 6; index += 1) {
      records.value.push(await fetchWhoami())
      if (records.value.length > 16) records.value.shift()
      await new Promise((resolve) => setTimeout(resolve, 60))
    }
  } catch (exception) {
    error.value = exception.message || '请求失败'
  } finally {
    busy.value = false
  }
}

function clearRecords() {
  records.value = []
  nextSequence = 1
  error.value = ''
}

function formatTime(value) {
  if (!value) return '-'
  const date = new Date(value)
  return Number.isNaN(date.getTime())
    ? value
    : date.toLocaleTimeString('zh-CN', { hour12: false, hour: '2-digit', minute: '2-digit', second: '2-digit' })
}

onMounted(sendOne)
</script>

<template>
  <section class="hero home-hero">
    <div class="hero-copy">
      <span class="eyebrow"><i></i> OBSERVE THE REQUEST PATH</span>
      <h1>每个请求，<br /><em>落在哪台后端？</em></h1>
      <p class="lead">
        浏览器只访问 Nginx 的同一个 HTTPS 入口：<code>/</code> 提供 Vue 静态资源，
        <code>/api/</code> 按默认轮询交给 <code>8080</code> / <code>8081</code>。
        点一次按钮，查看真实客户端 IP、后端 TCP 对端与实例端口。
      </p>
      <div class="tag-row">
        <span>try_files SPA</span>
        <span>proxy_set_header</span>
        <span>round-robin</span>
        <span>gzip</span>
        <span>HTTP → HTTPS</span>
      </div>
      <div class="hero-links">
        <RouterLink to="/topology" class="text-link">看代理拓扑 <span>↗</span></RouterLink>
        <RouterLink to="/guide" class="text-link muted-link">打开验证指南 →</RouterLink>
      </div>
    </div>

    <aside class="rule-window" aria-label="Nginx 反向代理关键配置">
      <div class="window-bar">
        <span class="window-dots"><i></i><i></i><i></i></span>
        <span>nginx.conf · 关键片段</span>
        <span class="window-tag">final</span>
      </div>
      <pre><span class="code-muted">upstream backend_pool {</span>
  server backend-a:8080;
  server backend-b:8081;
<span class="code-muted">}</span>

<span class="code-key">location</span> /api/ {
  <span class="code-key">proxy_pass</span> http://backend_pool;
  <span class="code-key">proxy_set_header</span> X-Real-IP $remote_addr;
  <span class="code-key">proxy_set_header</span> X-Forwarded-For $proxy_add_x_forwarded_for;
}</pre>
      <div class="window-foot"><i></i> HTTPS 终端 · HTTP 301 强制跳转 · gzip on</div>
    </aside>
  </section>

  <section class="dashboard">
    <article class="probe-card">
      <div class="card-heading">
        <div>
          <span class="eyebrow"><i></i> LIVE BACKEND RESPONSE</span>
          <h2>最近一次 <code>GET /api/whoami</code></h2>
        </div>
        <span v-if="latest" class="http-pill">HTTP {{ latest.status }}</span>
      </div>

      <div v-if="latest" class="probe-body">
        <div class="port-block" :class="`port-${latest.instancePort}`">
          <span class="port-caption">instancePort</span>
          <strong data-testid="latest-port">{{ latest.instancePort }}</strong>
          <span class="port-caption">Spring Boot 实例</span>
        </div>
        <div class="ip-columns">
          <div class="ip-card highlight-ip">
            <span class="ip-label">realClientIp <small>X-Real-IP</small></span>
            <strong data-testid="latest-real-ip">{{ latest.realClientIp || '未提供' }}</strong>
            <span>Nginx 通过 proxy_set_header 写入的客户端地址</span>
          </div>
          <div class="ip-card">
            <span class="ip-label">remoteAddr <small>TCP peer</small></span>
            <strong data-testid="latest-remote-addr">{{ latest.remoteAddr }}</strong>
            <span>后端直接看到的连接对端：Nginx 容器 IP</span>
          </div>
        </div>
      </div>
      <div v-else class="probe-empty">
        <span class="spinner"></span>
        <span>正在向 <code>/api/whoami</code> 发起第一次请求…</span>
      </div>

      <div v-if="latest" class="meta-grid">
        <div><span>X-Forwarded-For</span><strong>{{ latest.xForwardedFor || '-' }}</strong></div>
        <div><span>X-Forwarded-Proto</span><strong>{{ latest.xForwardedProto || '-' }}</strong></div>
        <div><span>requestUri</span><strong>{{ latest.requestUri }}</strong></div>
        <div><span>observedAt</span><strong>{{ formatTime(latest.observedAt) }}</strong></div>
      </div>

      <div class="controls">
        <button data-testid="send-one" class="button button-primary" :disabled="busy" @click="sendOne">
          {{ busy ? '请求中…' : '发送 1 次请求' }}
        </button>
        <button data-testid="send-six" class="button button-accent" :disabled="busy" @click="sendBurst">
          连续发送 6 次
        </button>
        <button data-testid="clear-records" class="button button-ghost" :disabled="busy" @click="clearRecords">
          清空记录
        </button>
      </div>
      <p v-if="error" class="request-error">{{ error }}</p>
    </article>

    <article class="traffic-card">
      <div class="card-heading">
        <div>
          <span class="eyebrow"><i></i> UPSTREAM ROUND-ROBIN</span>
          <h2>轮询分配记录</h2>
        </div>
        <span class="rr-pill">默认轮询</span>
      </div>
      <div class="port-totals">
        <div class="total port-8080"><i></i><span>8080</span><strong>{{ counts[8080] }}</strong></div>
        <div class="total port-8081"><i></i><span>8081</span><strong>{{ counts[8081] }}</strong></div>
        <div class="total total-all"><span>共</span><strong>{{ records.length }}</strong><span>次</span></div>
      </div>
      <div class="sequence-row" data-testid="records">
        <span v-if="records.length === 0" class="sequence-empty">发送请求后，这里会出现端口序列</span>
        <span
          v-for="record in records"
          :key="record.seq"
          class="seq-chip"
          :class="`port-${record.instancePort}`"
          :title="`第 ${record.seq} 次请求 → ${record.instancePort}`"
        >
          <small>#{{ record.seq }}</small>{{ record.instancePort }}
        </span>
      </div>
      <div class="record-table-wrap">
        <table class="record-table">
          <thead>
            <tr><th>#</th><th>实例端口</th><th>realClientIp</th><th>remoteAddr（Nginx）</th><th>协议</th></tr>
          </thead>
          <tbody>
            <tr v-for="record in records.slice(-8)" :key="record.seq">
              <td>{{ record.seq }}</td>
              <td><span class="port-label" :class="`port-${record.instancePort}`">{{ record.instancePort }}</span></td>
              <td>{{ record.realClientIp || '-' }}</td>
              <td>{{ record.remoteAddr }}</td>
              <td><code>{{ record.xForwardedProto || '-' }}</code></td>
            </tr>
            <tr v-if="records.length === 0">
              <td colspan="5" class="empty-row">暂无请求记录，点击左侧按钮开始观察。</td>
            </tr>
          </tbody>
        </table>
      </div>
    </article>
  </section>

  <section class="signal-strip">
    <div><span class="signal-index">01</span><p><strong>真实客户端 IP</strong><small>X-Real-IP 来自 Nginx 的 $remote_addr，不是 TCP 对端地址。</small></p></div>
    <div><span class="signal-index">02</span><p><strong>两个后端实例</strong><small>同一个镜像按 SERVER_PORT 启动 8080 与 8081，默认 upstream 轮询。</small></p></div>
    <div><span class="signal-index">03</span><p><strong>HTTPS 与压缩</strong><small>HTTP 301 → HTTPS 自签；gzip 压缩静态资源与 JSON 响应。</small></p></div>
  </section>
</template>
