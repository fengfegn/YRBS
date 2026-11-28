<script setup>
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import * as echarts from 'echarts'

const props = defineProps({ option: { type: Object, required: true }, height: { type: Number, default: 300 }, label: { type: String, required: true } })
const node = ref(null)
let chart
let observer
onMounted(() => {
  chart = echarts.init(node.value)
  chart.setOption(props.option, true)
  observer = new ResizeObserver(() => chart?.resize())
  observer.observe(node.value)
})
watch(() => props.option, value => chart?.setOption(value, true), { deep: true })
onBeforeUnmount(() => { observer?.disconnect(); chart?.dispose() })
</script>

<template><div ref="node" class="chart" :style="{ height: `${height}px` }" role="img" :aria-label="label"></div></template>
