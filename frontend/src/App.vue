<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { DataAnalysis, TrendCharts, User, Food, Bicycle, DocumentChecked, Collection, Grid } from '@element-plus/icons-vue'
import ChartView from './ChartView.vue'
import { api } from './api'
import './forecast.css'

const pages = [
  { id: 'overview', label: '研究总览', icon: Grid },
  { id: 'demographic', label: '人口特征', icon: User },
  { id: 'diet', label: '饮食行为', icon: Food },
  { id: 'activity', label: '身体活动', icon: Bicycle },
  { id: 'quality', label: '数据质量', icon: DocumentChecked },
  { id: 'forecast', label: '趋势外推', icon: TrendCharts },
  { id: 'model', label: '模型评估', icon: DataAnalysis },
  { id: 'method', label: '来源与方法', icon: Collection },
]
const hash = window.location.hash.slice(1)
const active = ref(pages.some(p => p.id === hash) ? hash : 'overview')
const overview = ref({ surveys: [], prevalence: [] })
const quality = ref({ survey_quality: [], analysis_sample_audit: [] })
const associations = ref({ estimates: [], tests: [] })
const model = ref({})
const modelMetrics = computed(() => model.value.metrics || model.value)
const trendData = ref({ obesity_code: { prevalence: [] }, overweight_code: { prevalence: [] } })
const forecast = ref({ history: [], forecasts: [], backtest: [] })
const selectedYear = ref(null)
const selectedSeries = ref('crude')
const loading = ref(true)
const pageLoading = ref(false)
const error = ref('')
let requestId = 0

const titles = { overview: ['研究总览', '美国高中生体重状况的年度变化'], demographic: ['人口特征', '不同年龄、性别和年级的肥胖率'], diet: ['饮食行为', '饮食指标与肥胖的横断面关联'], activity: ['身体活动', '活动指标与肥胖的横断面关联'], quality: ['数据质量', '调查记录、结局缺失与分析样本'], forecast: ['趋势外推', '基于历史调查估计的探索性 2026 年外推'], model: ['模型评估', '跨年份留出验证的研究性分类实验'], method: ['来源与方法', '数据口径、统计设计及解释边界'] }
const labels = { age_code: '年龄', sex_code: '性别', grade_code: '年级', daily_pe_code: '每日体育课', inactive_7d_code: '过去 7 天均未达到 60 分钟活动', active_7d_code: '过去 7 天每天达到 60 分钟活动', soda_twice_daily_code: '每日饮用含糖汽水至少两次', no_vegetables_code: '不吃蔬菜', vegetables_daily_code: '每日吃蔬菜', vegetables_twice_daily_code: '每日吃蔬菜至少两次' }
const groupLabels = { female: '女生', male: '男生', yes: '是', no: '否', '18 or older': '18 岁及以上', '12 or younger': '12 岁及以下', 'ungraded/other': '其他年级', '9th grade': '9 年级', '10th grade': '10 年级', '11th grade': '11 年级', '12th grade': '12 年级' }
const years = computed(() => [...new Set((overview.value.surveys || []).map(x => Number(x.survey_year)))].sort((a, b) => a - b))
const total = computed(() => (overview.value.surveys || []).reduce((sum, row) => sum + Number(row.record_count || 0), 0))
const latestYear = computed(() => years.value.at(-1))
const latest = field => (overview.value.prevalence || []).find(r => Number(r.survey_year) === latestYear.value && r.outcome_field === field)
const topicFields = computed(() => [...new Set((associations.value.estimates || []).map(r => r.predictor_field))])
const metric = (v, digits = 1) => v == null || !Number.isFinite(Number(v)) ? '—' : `${(Number(v) * 100).toFixed(digits)}%`
const num = v => v == null || !Number.isFinite(Number(v)) ? '—' : Number(v).toLocaleString('zh-CN')
const pval = v => v == null ? '—' : Number(v) < 0.001 ? '< 0.001' : Number(v).toFixed(3)
const ci = r => r && r.ci_low != null && r.ci_high != null ? `${metric(r.ci_low)}–${metric(r.ci_high)}` : '—'
const formatGroup = s => {
  const value = String(s ?? '未知')
  if (/^\d+$/.test(value)) return `${value} 岁`
  if (/: yes$/i.test(value)) return '是'
  if (/: no$/i.test(value)) return '否'
  return groupLabels[value.toLowerCase()] || value
}
const chartText = '#52646b'
const grid = { left: 54, right: 22, top: 25, bottom: 45, containLabel: true }
const tooltipBox = lines => lines.join('<br/>')
const modelLabel = name => ({ linear: '线性回归', quadratic: '二次回归', last_observed: '最近观测值基线' })[name] || name || '—'
function trendSummary(field) {
  const rows = (trendData.value[field]?.prevalence || []).filter(r => r.estimate != null).slice().sort((a, b) => Number(a.survey_year) - Number(b.survey_year))
  if (rows.length < 2) return '当前数据不足以比较首末调查年份。'
  const first = rows[0], last = rows[rows.length - 1]
  const change = (Number(last.estimate) - Number(first.estimate)) * 100
  const direction = change > 0 ? '上升' : change < 0 ? '下降' : '持平'
  const peak = rows.reduce((a, b) => Number(a.estimate) >= Number(b.estimate) ? a : b)
  const t = trendData.value[field]?.trend
  const trendText = t?.linear_p_value == null ? '' : `线性趋势检验 p ${pval(t.linear_p_value)}；该检验针对整体线性趋势，不能单独证明首末两年差异。`
  return `${first.survey_year} 年为 ${metric(first.estimate)}，${last.survey_year} 年为 ${metric(last.estimate)}，首末点估计${direction}${change === 0 ? '' : ` ${Math.abs(change).toFixed(2)} 个百分点`}。最高点估计出现在 ${peak.survey_year} 年（${metric(peak.estimate)}）。${last.survey_year} 年的 95% 置信区间为 ${ci(last)}，未加权样本量 ${num(last.unweighted_n)}。${trendText}`
}
function groupSummary(field) {
  const rows = (associations.value.estimates || []).filter(r => r.predictor_field === field && r.estimate != null).slice().sort((a, b) => Number(a.estimate) - Number(b.estimate))
  if (rows.length < 2) return '当前可展示的分组不足以比较。'
  const lowest = rows[0], highest = rows[rows.length - 1]
  if (Number(highest.estimate) === Number(lowest.estimate)) return `已展示的各组点估计均为 ${metric(lowest.estimate)}。`
  const test = testFor(field)
  const testText = test?.p_value == null ? '没有可用的总体组间检验。' : `各组总体设计 Wald 检验 p ${pval(test.p_value)}${Number(test.p_value) < 0.05 ? '，达到 0.05 水平' : '，未达到 0.05 水平'}；该检验并非最高组与最低组的两两检验。`
  return `已展示分组中，${formatGroup(highest.group_label)}的点估计最高（${metric(highest.estimate)}，95% CI ${ci(highest)}，n=${num(highest.unweighted_n)}），${formatGroup(lowest.group_label)}最低（${metric(lowest.estimate)}，95% CI ${ci(lowest)}，n=${num(lowest.unweighted_n)}），相差 ${((Number(highest.estimate) - Number(lowest.estimate)) * 100).toFixed(1)} 个百分点。${testText}结果仅为横断面关联。`
}
const qualitySummary = computed(() => {
  const rows = (quality.value.survey_quality || []).filter(r => Number(r.record_count) > 0)
  if (!rows.length) return '暂无质量汇总数据。'
  const missingRate = row => Number(row.obesity_missing) / Number(row.record_count)
  const high = rows.reduce((a, b) => missingRate(a) >= missingRate(b) ? a : b)
  const low = rows.reduce((a, b) => missingRate(a) <= missingRate(b) ? a : b)
  const missing = rows.reduce((sum, r) => sum + Number(r.obesity_missing), 0)
  const count = rows.reduce((sum, r) => sum + Number(r.record_count), 0)
  return `合计 ${num(count)} 条调查记录中，肥胖结局缺失 ${num(missing)} 条（${metric(missing / count)}）。${high.survey_year} 年缺失比例最高（${metric(missingRate(high))}），${low.survey_year} 年最低（${metric(missingRate(low))}）。缺失会减少有效样本，可能影响结果的代表性；这些比例未加权。`
})

function trendOption(field, color) {
  const rows = trendData.value[field]?.prevalence || []
  return {
    color: [color], grid, tooltip: { trigger: 'axis', formatter: params => { const r = rows[params[0]?.dataIndex]; return r ? tooltipBox([`<b>${r.survey_year} 年</b>`, `估计：${metric(r.estimate)}`, `95% 置信区间：${ci(r)}`, `未加权样本数：${num(r.unweighted_n)}`]) : '' } },
    xAxis: { type: 'category', data: rows.map(r => String(r.survey_year)), axisLine: { lineStyle: { color: '#b9c9c9' } }, axisLabel: { color: chartText } },
    yAxis: { type: 'value', name: '%', min: 0, axisLabel: { color: chartText }, splitLine: { lineStyle: { color: '#e6eded' } } },
    series: [
      { type: 'line', data: rows.map(r => Number(r.estimate) * 100), symbolSize: 8, lineStyle: { width: 2.5 }, z: 3 },
      { type: 'custom', silent: true, renderItem: (params, api) => { const x = api.value(0); const low = api.coord([x, api.value(1)]); const high = api.coord([x, api.value(2)]); return { type: 'group', children: [{ type: 'line', shape: { x1: low[0], y1: low[1], x2: high[0], y2: high[1] }, style: { stroke: color, lineWidth: 1.5 } }, { type: 'line', shape: { x1: low[0] - 4, y1: low[1], x2: low[0] + 4, y2: low[1] }, style: { stroke: color, lineWidth: 1.5 } }, { type: 'line', shape: { x1: high[0] - 4, y1: high[1], x2: high[0] + 4, y2: high[1] }, style: { stroke: color, lineWidth: 1.5 } }] } }, data: rows.map((r, i) => [i, Number(r.ci_low) * 100, Number(r.ci_high) * 100]), z: 2 }
    ]
  }
}
function groupOption(field) {
  const rows = (associations.value.estimates || []).filter(r => r.predictor_field === field)
  const color = active.value === 'demographic' ? '#087c83' : active.value === 'diet' ? '#bf673c' : '#617aad'
  return {
    grid: { left: 12, right: 25, top: 12, bottom: 24, containLabel: true },
    tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' }, formatter: params => { const r = rows[params[0]?.dataIndex]; return r ? tooltipBox([`<b>${formatGroup(r.group_label)}</b>`, `肥胖率：${metric(r.estimate)}`, `95% 置信区间：${ci(r)}`, `未加权样本数：${num(r.unweighted_n)}`]) : '' } },
    xAxis: { type: 'value', name: '%', min: 0, axisLabel: { color: chartText }, splitLine: { lineStyle: { color: '#e6eded' } } },
    yAxis: { type: 'category', inverse: true, data: rows.map(r => formatGroup(r.group_label)), axisLabel: { color: chartText, width: 110, overflow: 'break' }, axisLine: { show: false }, axisTick: { show: false } },
    series: [
      { type: 'bar', data: rows.map(r => Number(r.estimate) * 100), barMaxWidth: 25, itemStyle: { color, borderRadius: [0, 3, 3, 0] } },
      { type: 'custom', silent: true, renderItem: (params, api) => { const y = api.value(0); const low = api.coord([api.value(1), y]); const high = api.coord([api.value(2), y]); return { type: 'group', children: [{ type: 'line', shape: { x1: low[0], y1: low[1], x2: high[0], y2: high[1] }, style: { stroke: '#263f45', lineWidth: 1.5 } }, { type: 'line', shape: { x1: low[0], y1: low[1] - 4, x2: low[0], y2: low[1] + 4 }, style: { stroke: '#263f45', lineWidth: 1.5 } }, { type: 'line', shape: { x1: high[0], y1: high[1] - 4, x2: high[0], y2: high[1] + 4 }, style: { stroke: '#263f45', lineWidth: 1.5 } }] } }, data: rows.map((r, i) => [i, Number(r.ci_low) * 100, Number(r.ci_high) * 100]), z: 4 }
    ]
  }
}
const sampleOption = computed(() => {
  const rows = quality.value.survey_quality || []
  return { color: ['#087c83', '#d59063'], grid, tooltip: { trigger: 'axis', valueFormatter: v => num(v) }, legend: { bottom: 0, textStyle: { color: chartText } }, xAxis: { type: 'category', data: rows.map(r => r.survey_year), axisLabel: { color: chartText } }, yAxis: { type: 'value', axisLabel: { color: chartText }, splitLine: { lineStyle: { color: '#e6eded' } } }, series: [{ name: '肥胖结局有效', type: 'bar', stack: 'sample', barMaxWidth: 32, data: rows.map(r => Number(r.record_count) - Number(r.obesity_missing)) }, { name: '肥胖结局缺失', type: 'bar', stack: 'sample', data: rows.map(r => Number(r.obesity_missing)) }] }
})
function forecastRows(field) {
  return (forecast.value.history || []).filter(r => r.outcome_field === field).slice().sort((a, b) => Number(a.survey_year) - Number(b.survey_year))
}
function forecastResult(field) { return (forecast.value.forecasts || []).find(r => r.outcome_field === field && Number(r.forecast_year) === 2026) }
function forecastBacktest(field) {
  const result = forecastResult(field)
  return (forecast.value.backtest || []).find(r => r.outcome_field === field && r.model_name === result?.model_name)
}
function forecastOption(field, color) {
  const rows = forecastRows(field), result = forecastResult(field), last = rows.at(-1)
  return {
    color: [color], grid,
    tooltip: { trigger: 'item', formatter: params => { const value = params.data; if (!value) return ''; const observed = rows.find(r => Number(r.survey_year) === value[0]); return observed ? tooltipBox([`<b>${value[0]} 年调查</b>`, `加权估计：${metric(value[1] / 100)}`, `95% 置信区间：${ci(observed)}`, `未加权样本数：${num(observed.unweighted_n)}`]) : `<b>${value[0]} 年外推</b><br/>点估计：${metric(value[1] / 100)}` } },
    legend: { bottom: 0, textStyle: { color: chartText } },
    xAxis: { type: 'value', min: 2013, max: 2026, minInterval: 1, axisLabel: { color: chartText, formatter: value => String(value) }, splitLine: { show: false } },
    yAxis: { type: 'value', name: '%', min: 0, axisLabel: { color: chartText }, splitLine: { lineStyle: { color: '#e6eded' } } },
    series: [
      { name: '历史调查', type: 'line', data: rows.map(r => [Number(r.survey_year), Number(r.estimate) * 100]), symbolSize: 8, lineStyle: { width: 2.5 } },
      { name: '探索性外推', type: 'line', data: last && result ? [[Number(last.survey_year), Number(last.estimate) * 100], [Number(result.forecast_year), Number(result.estimate) * 100]] : [], symbolSize: 9, lineStyle: { width: 2, type: 'dashed' }, itemStyle: { color: '#c8764f' } }
    ]
  }
}
function forecastSummary(field) {
  const rows = forecastRows(field), result = forecastResult(field), last = rows.at(-1), backtest = forecastBacktest(field)
  if (!last || !result) return '暂无可用的外推结果。'
  const change = (Number(result.estimate) - Number(last.estimate)) * 100
  const backtestText = backtest?.mae == null ? '暂无可用滚动回测结果。' : `所选模型滚动回测 ${num(backtest.n)} 次，平均绝对误差为 ${(Number(backtest.mae) * 100).toFixed(2)} 个百分点。`
  const comparison = change === 0 ? '二者数值相同' : `外推点估计比最近观测${change > 0 ? '高' : '低'} ${Math.abs(change).toFixed(2)} 个百分点`
  const baseline = result.model_name === 'last_observed' ? '最近观测值基线直接沿用最近调查值，因滚动回测误差较低而被选中；数值相同不代表真实变化为零。' : ''
  return `${last.survey_year} 年调查点估计为 ${metric(last.estimate)}，2026 年外推点估计为 ${metric(result.estimate)}，${comparison}。${backtestText}${baseline}外推没有可靠的预测区间，不是 2026 年实际调查结果。`
}
function testFor(field) { return (associations.value.tests || []).find(r => r.predictor_field === field) }
async function loadTrends() {
  const id = ++requestId
  pageLoading.value = true
  try { const [obesity, overweight] = await Promise.all([api.trend('obesity_code', selectedSeries.value), api.trend('overweight_code', selectedSeries.value)]); if (id === requestId) trendData.value = { obesity_code: obesity, overweight_code: overweight } }
  catch (e) { if (id === requestId) error.value = e.response?.data?.error || e.message }
  finally { if (id === requestId) pageLoading.value = false }
}
async function loadTopic() {
  if (!selectedYear.value) return
  const id = ++requestId
  pageLoading.value = true
  try { const data = await api.associations(active.value, selectedYear.value); if (id === requestId) associations.value = data }
  catch (e) { if (id === requestId) error.value = e.response?.data?.error || e.message }
  finally { if (id === requestId) pageLoading.value = false }
}
async function loadForecast() {
  const id = ++requestId
  pageLoading.value = true
  try { const data = await api.forecast('all'); if (id === requestId) forecast.value = data }
  catch (e) { if (id === requestId) error.value = e.response?.data?.error || e.message }
  finally { if (id === requestId) pageLoading.value = false }
}
async function startup() {
  try {
    const [summary, audit, modelData] = await Promise.all([api.overview(), api.quality(), api.model()])
    overview.value = summary; quality.value = audit; model.value = modelData
    selectedYear.value = years.value.at(-1)
    if (active.value === 'overview') await loadTrends()
    else if (['demographic', 'diet', 'activity'].includes(active.value)) await loadTopic()
    else if (active.value === 'forecast') await loadForecast()
  } catch (e) { error.value = e.response?.data?.error || e.message }
  finally { loading.value = false }
}
watch(active, page => { window.history.replaceState(null, '', `#${page}`); error.value = ''; requestId++; if (page === 'overview') loadTrends(); else if (['demographic', 'diet', 'activity'].includes(page)) loadTopic(); else if (page === 'forecast') loadForecast(); else pageLoading.value = false })
watch(selectedYear, () => { if (!loading.value && ['demographic', 'diet', 'activity'].includes(active.value)) loadTopic() })
watch(selectedSeries, () => { if (!loading.value && active.value === 'overview') loadTrends() })
onMounted(startup)
</script>

<template>
  <div class="shell">
    <aside class="sidebar">
      <div class="brand"><div class="brand-mark"><el-icon><TrendCharts /></el-icon></div><div><strong>YRBS 健康观察</strong><span>青少年肥胖研究</span></div></div>
      <div class="nav-caption">研究工作台</div>
      <nav class="navigation" aria-label="主导航"><button v-for="page in pages" :key="page.id" :class="{ selected: active === page.id }" @click="active = page.id"><el-icon><component :is="page.icon" /></el-icon><span>{{ page.label }}</span></button></nav>
      <div class="sidebar-foot"><span class="status-dot"></span>全国调查 · {{ years.length || '—' }} 个波次<br><small>CDC Youth Risk Behavior Survey</small></div>
    </aside>
    <main class="main">
      <header class="topbar"><div><div class="breadcrumb">YRBS / {{ titles[active][0] }}</div><h1>{{ titles[active][0] }}</h1><p>{{ titles[active][1] }}</p></div><div class="top-meta"><span class="status-dot"></span>全国高中生调查</div></header>
      <div class="content">
        <div v-if="error" class="alert error" role="alert">数据加载失败：{{ error }} <button @click="startup">重试</button></div>
        <div v-if="loading" class="empty">正在加载研究数据…</div>
        <template v-else>
          <template v-if="active === 'overview'">
            <div class="intro"><div><div class="section-kicker">NATIONAL YRBS</div><h2>多年度肥胖与超重趋势</h2><p>按调查设计加权，呈现各波次美国高中生的体重状况。</p></div><div class="year-badge">{{ years[0] }} — {{ latestYear }}</div></div>
            <div class="metrics"><div class="metric"><span>调查记录</span><strong>{{ num(total) }}</strong><small>{{ years.length }} 个独立调查波次</small></div><div class="metric"><span>{{ latestYear }} 年肥胖率</span><strong>{{ metric(latest('obesity_code')?.estimate) }}</strong><small>95% CI {{ ci(latest('obesity_code')) }}</small></div><div class="metric"><span>{{ latestYear }} 年超重率</span><strong>{{ metric(latest('overweight_code')?.estimate) }}</strong><small>95% CI {{ ci(latest('overweight_code')) }}</small></div><div class="metric"><span>{{ latestYear }} 年肥胖分析样本</span><strong>{{ num(latest('obesity_code')?.unweighted_n) }}</strong><small>未加权人数</small></div></div>
            <div class="section-heading"><div><h2>年度患病率</h2><p>点为估计值，误差线为 95% 置信区间。</p></div><div class="segmented" aria-label="估计类型"><button :class="{ chosen: selectedSeries === 'crude' }" @click="selectedSeries = 'crude'">粗率</button><button :class="{ chosen: selectedSeries === 'sex_grade_standardized' }" @click="selectedSeries = 'sex_grade_standardized'">性别年级标准化率</button></div></div>
            <div v-if="pageLoading" class="empty small">正在更新图表…</div><div v-else class="chart-grid"><section class="chart-panel"><div class="chart-title"><div><span class="legend-dot teal"></span><h3>肥胖</h3></div><span>加权比例</span></div><ChartView :option="trendOption('obesity_code', '#087c83')" label="各调查年份的肥胖率及置信区间" /><p class="chart-conclusion">{{ trendSummary('obesity_code') }}</p><p class="chart-note">BMI 年龄别百分位数 ≥ 95。</p></section><section class="chart-panel"><div class="chart-title"><div><span class="legend-dot coral"></span><h3>超重</h3></div><span>加权比例</span></div><ChartView :option="trendOption('overweight_code', '#be6943')" label="各调查年份的超重率及置信区间" /><p class="chart-conclusion">{{ trendSummary('overweight_code') }}</p><p class="chart-note">BMI 年龄别百分位数 ≥ 85 且 &lt; 95，与肥胖互斥。</p></section></div>
            <div class="callout"><strong>如何阅读</strong><span>各年份是独立横断面调查。误差线反映抽样不确定性；调查间变化不应直接解释为因果关系。</span></div>
          </template>
          <template v-else-if="['demographic','diet','activity'].includes(active)">
            <div class="section-heading topic-head"><div><div class="section-kicker">分组比较</div><h2>{{ titles[active][0] }}与肥胖</h2><p>比较同一调查年份各组的加权肥胖率。</p></div><label class="year-control">调查年份<select v-model.number="selectedYear"><option v-for="year in years" :key="year" :value="year">{{ year }}</option></select></label></div>
            <div v-if="pageLoading" class="empty">正在更新分组结果…</div><div v-else-if="!topicFields.length" class="empty">该年份暂无可展示的分组结果。</div><div v-else class="topic-grid"><section v-for="field in topicFields" :key="field" class="chart-panel topic-panel"><div class="chart-title"><div><h3>{{ labels[field] || field }}</h3></div><span>{{ selectedYear }} 年</span></div><ChartView :option="groupOption(field)" :height="Math.max(200, associations.estimates.filter(r => r.predictor_field === field).length * 44 + 65)" :label="`${labels[field] || field}分组肥胖率及置信区间`"/><p class="chart-conclusion">{{ groupSummary(field) }}</p><div class="topic-detail"><span>设计 Wald F 检验 p {{ pval(testFor(field)?.p_value) }}</span><span v-if="testFor(field)?.excluded_sparse_groups">稀疏组排除：{{ testFor(field).excluded_sparse_groups }}</span></div><details><summary>查看估计值与样本量</summary><div class="table-wrap"><table><thead><tr><th>分组</th><th>肥胖率</th><th>95% 置信区间</th><th>未加权 n</th></tr></thead><tbody><tr v-for="row in associations.estimates.filter(r => r.predictor_field === field)" :key="row.group_code"><td>{{ formatGroup(row.group_label) }}</td><td>{{ metric(row.estimate) }}</td><td>{{ ci(row) }}</td><td>{{ num(row.unweighted_n) }}</td></tr></tbody></table></div></details></section></div>
            <div class="callout"><strong>解释边界</strong><span>误差线为 95% 置信区间。检验为同年横断面关联，p 值未作多重比较校正，不代表因果关系。</span></div>
          </template>
          <template v-else-if="active === 'quality'"><div class="section-heading"><div><div class="section-kicker">数据完整性</div><h2>从调查记录到分析样本</h2><p>肥胖结局缺失的记录不进入对应患病率估计。</p></div></div><div class="quality-grid"><section class="chart-panel"><div class="chart-title"><h3>各年份结局完整性</h3><span>未加权人数</span></div><ChartView :option="sampleOption" label="每年肥胖结局有效及缺失记录数" /><p class="chart-conclusion">{{ qualitySummary }}</p></section><section class="chart-panel quality-explain"><h3>分析样本口径</h3><p>调查记录数是原始波次中的记录数。结局有效数是该波次肥胖指标非缺失的记录数；各专题还会按对应分组变量的可用情况确定样本。</p><p>患病率使用调查权重计算，因此图表中的未加权人数不能直接用于计算加权患病率。</p><div class="quality-stat"><span>调查波次</span><strong>{{ years.length }}</strong></div><div class="quality-stat"><span>调查记录合计</span><strong>{{ num(total) }}</strong></div></section></div><section class="table-section"><h3>年度质量明细</h3><div class="table-wrap"><table><thead><tr><th>调查年份</th><th>调查记录</th><th>肥胖结局缺失</th><th>缺失比例</th><th>分层数</th><th>PSU 数</th></tr></thead><tbody><tr v-for="row in quality.survey_quality" :key="row.survey_year"><td>{{ row.survey_year }}</td><td>{{ num(row.record_count) }}</td><td>{{ num(row.obesity_missing) }}</td><td>{{ metric(Number(row.obesity_missing) / Number(row.record_count)) }}</td><td>{{ num(row.strata) }}</td><td>{{ num(row.psus) }}</td></tr></tbody></table></div></section></template>
          <template v-else-if="active === 'forecast'">
            <div class="section-heading"><div><div class="section-kicker">探索性外推</div><h2>2026 年肥胖与超重估计</h2><p>基于 2013—2025 年七期调查粗率，分别比较最近观测值基线和线性趋势模型。</p></div></div>
            <div class="callout forecast-warning"><strong>解释边界</strong><span>仅有七个两年一度的调查估计，模型对起止年份和形式敏感。虚线是模型外推，非调查观测；本结果没有可靠预测区间，不是 CDC 官方预测或个人健康判断。</span></div>
            <div v-if="pageLoading" class="empty">正在加载外推结果…</div>
            <div v-else-if="!forecast.forecasts?.length" class="empty">暂无可展示的外推结果。</div>
            <div v-else class="chart-grid forecast-grid">
              <section v-for="item in [{ field: 'obesity_code', label: '肥胖', color: '#087c83' }, { field: 'overweight_code', label: '超重', color: '#be6943' }]" :key="item.field" class="chart-panel">
                <div class="chart-title"><h3>{{ item.label }}率外推</h3><span>2026 年点估计</span></div>
                <ChartView :option="forecastOption(item.field, item.color)" :label="`${item.label}率历史调查和 2026 年探索性外推`" />
                <p class="chart-conclusion">{{ forecastSummary(item.field) }}</p>
                <p class="chart-note">历史点为调查加权粗率；预测点不含预测区间。模型：{{ modelLabel(forecastResult(item.field)?.model_name) }}。</p>
              </section>
            </div>
            <section v-if="forecast.backtest?.length" class="table-section"><h3>滚动回测结果</h3><div class="table-wrap"><table><thead><tr><th>指标</th><th>候选模型</th><th>回测次数</th><th>平均绝对误差</th><th>均方根误差</th></tr></thead><tbody><tr v-for="row in forecast.backtest" :key="`${row.outcome_field}-${row.model_name}`"><td>{{ row.outcome_field === 'obesity_code' ? '肥胖' : '超重' }}</td><td>{{ modelLabel(row.model_name) }}{{ row.selected ? '（选中）' : '' }}</td><td>{{ num(row.n) }}</td><td>{{ (Number(row.mae) * 100).toFixed(2) }} 个百分点</td><td>{{ (Number(row.rmse) * 100).toFixed(2) }} 个百分点</td></tr></tbody></table></div><p class="chart-note table-note">回测预测下一期调查，间隔为两年；2026 年距最近调查仅一年。回测点少，误差受调查抽样影响，不能保证未来表现。</p></section>
          </template>
          <template v-else-if="active === 'model'"><div class="section-heading"><div><div class="section-kicker">研究实验</div><h2>跨年份模型评估</h2><p>了解特征对肥胖状态分类的预测能力，而非个人诊断。</p></div></div><div class="model-banner"><div><span>留出测试集</span><strong>{{ model.test_year || model.test_years || '—' }}</strong></div><div><span>模型</span><strong>{{ ({ hist_gradient_boosting: '直方图梯度提升', random_forest: '随机森林', logistic_regression: '逻辑回归' })[model.selected_model || model.model_name] || model.selected_model || model.model_name || '—' }}</strong></div><div><span>训练年份</span><strong>{{ Array.isArray(model.train_years) ? model.train_years.join('、') : (model.train_years || '—') }}</strong></div></div><div class="metrics model-metrics"><div class="metric"><span>ROC-AUC</span><strong>{{ modelMetrics.roc_auc != null ? Number(modelMetrics.roc_auc).toFixed(3) : '—' }}</strong><small>区分能力</small></div><div class="metric"><span>PR-AUC</span><strong>{{ modelMetrics.pr_auc != null ? Number(modelMetrics.pr_auc).toFixed(3) : '—' }}</strong><small>精确率-召回率曲线面积</small></div><div class="metric"><span>精确率</span><strong>{{ metric(modelMetrics.precision ?? modelMetrics.precision_score) }}</strong><small>分类阈值 0.5</small></div><div class="metric"><span>召回率</span><strong>{{ metric(modelMetrics.recall ?? modelMetrics.recall_score) }}</strong><small>分类阈值 0.5</small></div></div><div class="callout"><strong>使用限制</strong><span>测试集指标使用调查权重点估计。在 0.5 阈值下，当前模型未检出肥胖样本；模型不能用于个人健康判断或医学诊断。</span></div></template>
          <template v-else><article class="prose"><div class="section-kicker">研究说明</div><h2>数据来源与方法</h2><h3>数据来源</h3><p>美国疾病控制与预防中心（CDC）全国青年风险行为调查（YRBS），覆盖 {{ years.join('、') }} 年的高中生调查。各波次为独立的横断面样本。</p><h3>结局定义</h3><p>使用调查提供的年龄别 BMI 派生指标：肥胖为百分位数 ≥ 95；超重为 ≥ 85 且 &lt; 95。身高和体重来自自报，可能存在测量偏差。</p><h3>调查设计与估计</h3><p>年度估计使用抽样权重、分层与初级抽样单元（PSU），以 Taylor 线性化方法估计标准误和置信区间。分组比较使用设计 Wald F 检验；不同年份分别估计。</p><h3>缺失与可比性</h3><p>正式统计按分析变量排除缺失记录，未加权样本量随年份和指标变化。问卷内容、样本构成和调查条件可能随年份变化，跨年及分组比较需要结合数据质量与指标定义。</p><h3>解释边界</h3><p>本系统展示的是群体层面的描述和关联，不能据此推断因果，也不能用于个人诊断。数据清洗、字段映射和统计方法的详细记录见项目报告与分析文件。</p><a href="https://www.cdc.gov/yrbs/" target="_blank" rel="noopener noreferrer">访问 CDC YRBS 官方网站 ↗</a></article></template>
        </template>
      </div>
    </main>
  </div>
</template>
