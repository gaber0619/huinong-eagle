<script setup>
defineProps({
  advice: { type: Object, default: null },
  busy: { type: Boolean, default: false },
  device: { type: String, default: 'rover_01' },
})

const emit = defineEmits(['execute'])

const LEVEL_TEXT = { danger: '紧急', warn: '注意', ok: '正常', unknown: '等待' }
</script>

<template>
  <div class="card advice" :class="advice?.level || 'unknown'">
    <div class="card-head">
      <span>智能决策建议</span>
      <span class="pill">{{ LEVEL_TEXT[advice?.level] || '等待' }}</span>
    </div>

    <div class="advice-title">{{ advice?.title || '等待第一条遥测…' }}</div>

    <ul class="reasons">
      <li v-for="(reason, i) in advice?.reasons || []" :key="i">{{ reason }}</li>
    </ul>

    <div class="actions">
      <button class="primary" :disabled="busy || !advice" @click="emit('execute', 'irrigate')">
        {{ busy ? '下发中…' : '立即灌溉' }}
      </button>
      <button class="ghost" :disabled="busy || !advice" @click="emit('execute', 'spray')">
        喷药防控
      </button>
    </div>

    <p class="footnote">
      按钮 → POST /api/commands → MQTT <code>farm/{{ device }}/cmd</code> → 模拟器执行
    </p>
  </div>
</template>

<style scoped>
.advice {
  border-color: color-mix(in srgb, var(--level-color) 40%, var(--border));
  box-shadow: 0 18px 40px rgba(0, 0, 0, 0.35),
    inset 0 0 60px color-mix(in srgb, var(--level-color) 7%, transparent);
}

.advice.danger { --level-color: var(--red); }
.advice.warn { --level-color: var(--amber); }
.advice.ok { --level-color: var(--green); }
.advice.unknown { --level-color: var(--muted); }

.card-head .pill {
  color: var(--level-color);
  border: 1px solid color-mix(in srgb, var(--level-color) 45%, transparent);
  background: color-mix(in srgb, var(--level-color) 12%, transparent);
}

.advice-title {
  margin: 6px 0 12px;
  font-size: 22px;
  font-weight: 650;
  color: var(--level-color);
  line-height: 1.35;
}

.reasons {
  margin: 0;
  padding: 0;
  list-style: none;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.reasons li {
  position: relative;
  padding-left: 16px;
  font-size: 12.5px;
  color: #b9d0e4;
}

.reasons li::before {
  content: '';
  position: absolute;
  left: 2px;
  top: 7px;
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: var(--level-color);
}

.actions {
  display: flex;
  gap: 10px;
  margin-top: 16px;
}

button {
  border: 1px solid transparent;
  border-radius: 10px;
  padding: 9px 18px;
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
  transition: 0.18s;
  font-family: inherit;
}

button.primary {
  background: color-mix(in srgb, var(--level-color) 82%, #000);
  color: #06121c;
}

button.primary:hover:not(:disabled) {
  filter: brightness(1.12);
  transform: translateY(-1px);
}

button.ghost {
  background: transparent;
  border-color: var(--border);
  color: var(--text);
}

button.ghost:hover:not(:disabled) {
  border-color: color-mix(in srgb, var(--level-color) 55%, transparent);
}

button:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.footnote {
  margin: 12px 0 0;
  font-size: 11px;
  color: var(--muted);
}

code {
  color: #9fd0ff;
  font-size: 11px;
}
</style>
