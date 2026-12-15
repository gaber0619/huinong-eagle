<script setup>
defineProps({
  label: { type: String, required: true },
  value: { type: [String, Number], default: '--' },
  unit: { type: String, default: '' },
  hint: { type: String, default: '' },
  accent: { type: String, default: 'var(--accent)' },
})
</script>

<template>
  <article class="stat" :style="{ '--accent-color': accent }">
    <div class="stat-label">{{ label }}</div>
    <div class="stat-value">
      {{ value }}<span class="stat-unit">{{ unit }}</span>
    </div>
    <div class="stat-hint">{{ hint }}</div>
  </article>
</template>

<style scoped>
.stat {
  position: relative;
  padding: 18px 20px 16px;
  border-radius: 18px;
  background: linear-gradient(180deg, rgba(18, 36, 54, 0.9), rgba(10, 22, 35, 0.82));
  border: 1px solid var(--border);
  overflow: hidden;
  box-shadow: 0 14px 30px rgba(0, 0, 0, 0.28);
}

.stat::before {
  content: '';
  position: absolute;
  inset: 0 auto 0 0;
  width: 3px;
  background: var(--accent-color);
  box-shadow: 0 0 18px var(--accent-color);
}

.stat-label {
  font-size: 12px;
  letter-spacing: 1px;
  color: var(--muted);
}

.stat-value {
  margin: 8px 0 6px;
  font-size: 34px;
  font-weight: 650;
  line-height: 1;
  color: var(--accent-color);
  font-variant-numeric: tabular-nums;
}

.stat-unit {
  margin-left: 4px;
  font-size: 14px;
  font-weight: 500;
  color: var(--muted);
}

.stat-hint {
  font-size: 11px;
  color: var(--muted);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
</style>
