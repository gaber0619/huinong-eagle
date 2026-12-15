import { defineStore } from 'pinia'

// EventSource 不需要响应式，放在模块级变量里，避免被 Vue 代理
let es = null

function toPoint(snap) {
  return {
    ts: snap.ts,
    soil: snap.soil?.moisture ?? null,
    temp: snap.env?.air_temp ?? null,
    battery: snap.rover?.battery ?? null,
  }
}

export const useTelemetryStore = defineStore('telemetry', {
  state: () => ({
    latest: null,
    history: [],
    connected: false,
    health: null,
    lastAt: 0,
    commandMsg: '',
    bootError: '',
  }),

  getters: {
    device: (s) => s.latest?.device ?? '--',
    online: (s) => s.latest?.online ?? false,
    advice: (s) => s.latest?.advice ?? null,
    soil: (s) => s.latest?.soil?.moisture ?? null,
    airTemp: (s) => s.latest?.env?.air_temp ?? null,
    airHumidity: (s) => s.latest?.env?.air_humidity ?? null,
    light: (s) => s.latest?.env?.light ?? null,
    battery: (s) => s.latest?.rover?.battery ?? null,
    mode: (s) => s.latest?.rover?.mode ?? '--',
    progress: (s) => s.latest?.rover?.path_progress ?? 0,
    gps: (s) => s.latest?.gps ?? null,
    diseases: (s) => s.latest?.disease ?? [],
  },

  actions: {
    /** 首次进入页面：补最新值 + 最近 10 分钟历史 */
    async bootstrap() {
      try {
        const [latestRes, historyRes] = await Promise.all([
          fetch('/api/latest').then((r) => r.json()),
          fetch('/api/history?minutes=10').then((r) => r.json()),
        ])
        if (latestRes.data) {
          this.latest = latestRes.data
          this.lastAt = Date.now()
        }
        if (Array.isArray(historyRes.data)) this.history = historyRes.data
        this.bootError = ''
      } catch (err) {
        this.bootError = `后端没有响应：${err.message}`
      }
    },

    /** 建立 SSE 长连接，后端每秒推一条 */
    connect() {
      if (es) return
      es = new EventSource('/api/stream')
      es.onopen = () => {
        this.connected = true
        this.bootError = ''
      }
      es.onerror = () => {
        this.connected = false
      }
      es.onmessage = (event) => {
        try {
          this.apply(JSON.parse(event.data))
        } catch {
          /* 半条消息直接忽略，下一跳会补上 */
        }
      }
    },

    apply(snap) {
      this.latest = snap
      this.lastAt = Date.now()
      const point = toPoint(snap)
      const last = this.history[this.history.length - 1]
      if (!last || last.ts !== point.ts) {
        this.history.push(point)
        if (this.history.length > 1200) this.history.splice(0, this.history.length - 1200)
      }
    },

    async refreshHealth() {
      try {
        this.health = await fetch('/api/health').then((r) => r.json())
      } catch {
        this.health = { ok: false, mqtt_connected: false }
      }
    },

    /** 下行指令：POST 到后端，由后端发 MQTT */
    async sendCommand(action, params = {}) {
      try {
        const res = await fetch('/api/commands', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ device: this.device === '--' ? 'rover_01' : this.device, action, params }),
        })
        const body = await res.json().catch(() => ({}))
        this.commandMsg = body.ok
          ? `指令已下发：${body.command.action}（id ${body.command.id}）`
          : `下发失败：${body.error || res.status}`
        return body
      } catch (err) {
        this.commandMsg = `下发失败：${err.message}`
        return { ok: false }
      }
    },
  },
})
