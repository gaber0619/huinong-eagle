<script setup>
import * as echarts from 'echarts'
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'

const props = defineProps({
  xData: { type: Array, default: () => [] },
  values: { type: Array, default: () => [] },
  color: { type: String, default: '#4da6ff' },
  unit: { type: String, default: '' },
  threshold: { type: Number, default: null },
  yMin: { type: Number, default: null },
  yMax: { type: Number, default: null },
})

const el = ref(null)
let chart = null
let observer = null

function rgba(hex, alpha) {
  const h = hex.replace('#', '')
  const n = parseInt(h.length === 3 ? h.split('').map((c) => c + c).join('') : h, 16)
  return `rgba(${(n >> 16) & 255}, ${(n >> 8) & 255}, ${n & 255}, ${alpha})`
}

function render() {
  if (!chart) return
  const data = props.values.map((v) => (v == null ? null : Number(v)))

  chart.setOption({
    animationDuration: 280,
    grid: { left: 42, right: 14, top: 18, bottom: 26 },
    tooltip: {
      trigger: 'axis',
      backgroundColor: 'rgba(9, 20, 32, 0.94)',
      borderColor: 'rgba(90, 150, 200, 0.35)',
      textStyle: { color: '#dcf0ff', fontSize: 11 },
      valueFormatter: (v) => (v == null ? '--' : `${Number(v).toFixed(1)}${props.unit}`),
    },
    xAxis: {
      type: 'category',
      data: props.xData,
      boundaryGap: false,
      axisLine: { lineStyle: { color: 'rgba(90, 150, 200, 0.25)' } },
      axisTick: { show: false },
      axisLabel: { color: '#8aa8c2', fontSize: 10, hideOverlap: true },
    },
    yAxis: {
      type: 'value',
      min: props.yMin,
      max: props.yMax,
      axisLabel: { color: '#8aa8c2', fontSize: 10 },
      splitLine: { lineStyle: { color: 'rgba(90, 150, 200, 0.12)' } },
    },
    series: [
      {
        type: 'line',
        data,
        smooth: true,
        showSymbol: false,
        connectNulls: false,
        lineStyle: { width: 2.2, color: props.color },
        itemStyle: { color: props.color },
        areaStyle: {
          color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: rgba(props.color, 0.3) },
            { offset: 1, color: rgba(props.color, 0.02) },
          ]),
        },
        markLine:
          props.threshold == null
            ? undefined
            : {
                silent: true,
                symbol: 'none',
                data: [{ yAxis: props.threshold }],
                label: {
                  formatter: `阈值 ${props.threshold}${props.unit}`,
                  color: '#f87171',
                  fontSize: 10,
                  position: 'insideEndTop',
                },
                lineStyle: { color: 'rgba(248, 113, 113, 0.65)', type: 'dashed', width: 1 },
              },
      },
    ],
  })
}

onMounted(() => {
  chart = echarts.init(el.value)
  render()
  observer = new ResizeObserver(() => chart && chart.resize())
  observer.observe(el.value)
})

watch(() => [props.values, props.xData], render, { deep: true })

onBeforeUnmount(() => {
  if (observer) observer.disconnect()
  if (chart) chart.dispose()
  chart = null
})
</script>

<template>
  <div ref="el" class="chart"></div>
</template>

<style scoped>
.chart {
  width: 100%;
  height: 210px;
}
</style>
