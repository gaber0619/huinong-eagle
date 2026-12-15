<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useTelemetryStore } from './stores/telemetry'
import StatCard from './components/StatCard.vue'
import LineChart from './components/LineChart.vue'
import AdvicePanel from './components/AdvicePanel.vue'

const store = useTelemetryStore()
const THRESHOLD = 18
const MODE_TEXT = {
  patrol: '巡检中',
  irrigating: '灌溉中',
  spraying: '喷药中',
  idle: '待命',
  returning: '返航中',
}

const now = ref(Date.now())
const busy = ref(false)
let clockTimer = null
let healthTimer = null
let msgTimer = null

const soil = computed(() => store.soil)
const advice = computed(() => store.advice)
const diseases = computed(() => store.diseases)
const topDisease = computed(
  () => [...diseases.value].sort((a, b) => (b.confidence || 0) - (a.confidence || 0))[0] || null
)
const modeText = computed(() => MODE_TEXT[store.mode] || store.mode || '--')
const clock = computed(() =>
  new Date(now.value).toLocaleString('zh-CN', { hour12: false })
)
const lastUpdate = computed(() =>
  store.lastAt ? new Date(store.lastAt).toLocaleTimeString('zh-CN', { hour12: false }) : '--'
)
const freshSec = computed(() =>
  store.lastAt ? Math.max(0, Math.round((now.value - store.lastAt) / 1000)) : 999
)
const freshness = computed(() =>
  freshSec.value >= 999 ? '无数据' : freshSec.value <= 2 ? '实时' : `${freshSec.value} 秒前`
)
const historyLabels = computed(() =>
  store.history.map((p) => new Date(p.ts).toLocaleTimeString('zh-CN', { hour12: false }))
)
const historyValues = computed(() => store.history.map((p) => p.soil))
const predValues = computed(() => store.latest?.prediction?.values || [])
const predLabels = computed(() => predValues.value.map((_, i) => `+${i + 1}h`))

const checks = computed(() => [
  {
    name: '浏览器 ↔ 后端',
    ok: store.connected,
    detail: store.connected ? 'SSE 已连接' : '断开，检查 Flask 是否启动',
  },
  {
    name: '后端 ↔ Broker',
    ok: Boolean(store.health?.mqtt_connected),
    detail: store.health?.mqtt_connected ? 'MQTT 已连接' : '未连接，检查 1883 端口',
  },
  {
    name: 'Broker ↔ 设备',
    ok: store.online,
    detail: store.online ? '设备在线' : '设备离线，检查模拟器',
  },
  {
    name: '数据新鲜度',
    ok: freshSec.value <= 3,
    detail: freshness.value,
  },
])

function fmt(value, digits = 1) {
  return value == null ? '--' : Number(value).toFixed(digits)
}

async function execute(action) {
  if (busy.value) return
  busy.value = true
  const params =
    action === 'irrigate'
      ? { water_mm: advice.value?.water_mm || 12, area: 'A12' }
      : { area: 'A12' }
  await store.sendCommand(action, params)
  busy.value = false
  clearTimeout(msgTimer)
  msgTimer = setTimeout(() => (store.commandMsg = ''), 5000)
}

onMounted(async () => {
  await store.bootstrap()
  store.connect()
  store.refreshHealth()
  clockTimer = setInterval(() => (now.value = Date.now()), 1000)
  healthTimer = setInterval(() => store.refreshHealth(), 5000)
})

onBeforeUnmount(() => {
  clearInterval(clockTimer)
  clearInterval(healthTimer)
  clearTimeout(msgTimer)
})
</script>

<template>
  <div class="shell">
    <header class="topbar">
      <div class="brand">
        <div class="logo">🦅</div>
        <div>
          <h1>慧农鹰巡</h1>
          <p>空地协同 · 智慧农田巡检 · 本地监控平台</p>
        </div>
      </div>

      <div class="top-right">
        <span class="status" :class="store.connected ? 'ok' : 'bad'">
          <i class="dot"></i>
          {{ store.connected ? '实时链路已连接' : '实时链路断开' }}
        </span>
        <span class="clock">{{ clock }}</span>
      </div>
    </header>

    <p v-if="store.bootError" class="banner">
      {{ store.bootError }} —— 请确认后端已在 5000 端口启动。
    </p>

    <section class="stats">
      <StatCard
        label="土壤湿度"
        :value="fmt(soil)"
        unit="%"
        :hint="`阈值 ${THRESHOLD}% · ${advice?.title || '等待数据'}`"
        :accent="advice?.level === 'danger' ? 'var(--red)' : 'var(--accent)'"
      />
      <StatCard
        label="空气温度 / 湿度"
        :value="fmt(store.airTemp)"
        unit="°C"
        :hint="`湿度 ${fmt(store.airHumidity)}% · 光照 ${fmt(store.light, 0)} lux`"
        accent="var(--amber)"
      />
      <StatCard
        label="地面车电量"
        :value="fmt(store.battery, 0)"
        unit="%"
        :hint="`${modeText} · 路径 ${(Number(store.progress) * 100).toFixed(0)}%`"
        accent="var(--green)"
      />
      <StatCard
        label="病害告警"
        :value="diseases.length"
        unit="处"
        :hint="
          topDisease
            ? `${topDisease.label || topDisease.class} ${fmt(topDisease.confidence * 100, 0)}%`
            : '暂无检测结果'
        "
        :accent="topDisease && topDisease.confidence >= 0.8 ? 'var(--red)' : 'var(--amber)'"
      />
    </section>

    <section class="grid two">
      <div class="card">
        <div class="card-head">
          <span>土壤湿度 · 最近 10 分钟</span>
          <span class="muted">实测 · 来自 SQLite</span>
        </div>
        <LineChart
          :x-data="historyLabels"
          :values="historyValues"
          color="#4da6ff"
          unit="%"
          :threshold="THRESHOLD"
          :y-min="10"
          :y-max="34"
        />
      </div>

      <div class="card">
        <div class="card-head">
          <span>土壤湿度 · 未来 9 小时</span>
          <span class="muted">CNN-LSTM-Attention 预测</span>
        </div>
        <LineChart
          :x-data="predLabels"
          :values="predValues"
          color="#f5b942"
          unit="%"
          :threshold="THRESHOLD"
          :y-min="10"
          :y-max="34"
        />
      </div>
    </section>

    <section class="grid two">
      <AdvicePanel :advice="advice" :busy="busy" :device="store.device" @execute="execute" />

      <div class="card">
        <div class="card-head">
          <span>链路自检</span>
          <span class="muted">哪一层断了，先看这里</span>
        </div>

        <ul class="checks">
          <li v-for="check in checks" :key="check.name">
            <i class="dot" :class="check.ok ? 'ok' : 'bad'"></i>
            <span class="check-name">{{ check.name }}</span>
            <span class="check-detail">{{ check.detail }}</span>
          </li>
        </ul>

        <div class="device-meta">
          <div><span>设备</span><b>{{ store.device }}</b></div>
          <div><span>地块</span><b>{{ store.latest?.field?.id || '--' }} · {{ store.latest?.field?.crop || '--' }}</b></div>
          <div><span>GPS</span><b>{{ store.gps ? `${store.gps.lat.toFixed(4)}, ${store.gps.lon.toFixed(4)}` : '--' }}</b></div>
          <div><span>模式</span><b>{{ modeText }}</b></div>
          <div><span>最后更新</span><b>{{ lastUpdate }}</b></div>
          <div><span>预测模型</span><b>{{ store.latest?.prediction?.model || '--' }}</b></div>
        </div>

        <div class="progress-row">
          <span>路径进度</span>
          <div class="progress"><i :style="{ width: `${Number(store.progress) * 100}%` }"></i></div>
          <b>{{ (Number(store.progress) * 100).toFixed(0) }}%</b>
        </div>

        <transition name="fade">
          <p v-if="store.commandMsg" class="toast">{{ store.commandMsg }}</p>
        </transition>
      </div>
    </section>

    <footer class="footer">
      <div class="badges">
        <span>MQTT + Flask + SQLite</span>
        <span>Vue 3 + Pinia + ECharts</span>
        <span>SSE 实时推送</span>
      </div>
      <span class="version">纵切版 v0.1 · 第 0 章</span>
    </footer>
  </div>
</template>
