<template>
  <section class="dashboard-page" aria-live="polite">
    <div class="dashboard-toolbar">
      <div class="dashboard-context">
        <span class="dashboard-kicker">{{ t('dealsByStatus') }}</span>
        <span v-if="lastUpdated" class="dashboard-updated">{{ t('dashboardUpdated') }} {{ formatUpdated(lastUpdated) }}</span>
      </div>

      <div class="dashboard-controls">
        <label v-if="isAdmin && managers.length" class="dashboard-filter">
          <span>{{ t('managerFilter') }}</span>
          <select v-model="selectedOwnerId" @change="loadDashboard">
            <option value="">{{ t('allManagers') }}</option>
            <option v-for="manager in managers" :key="manager.id" :value="manager.id">{{ manager.full_name }}</option>
          </select>
        </label>
        <button class="dashboard-refresh" type="button" :disabled="loading" @click="loadDashboard">
          <span class="refresh-icon" :class="{ spinning: loading }">↻</span>
          {{ t('dashboardRefresh') }}
        </button>
      </div>
    </div>

    <div v-if="loading" class="dashboard-loading" aria-label="Loading">
      <article v-for="index in 4" :key="index" class="dashboard-skeleton metric-skeleton"></article>
      <section class="dashboard-skeleton chart-skeleton"></section>
      <aside class="dashboard-skeleton summary-skeleton"></aside>
    </div>

    <section v-else-if="error" class="dashboard-state dashboard-error">
      <div class="state-icon">!</div>
      <h3>{{ t('dashboardError') }}</h3>
      <p>{{ error }}</p>
      <button class="primary-btn dashboard-state-action" type="button" @click="loadDashboard">{{ t('dashboardRetry') }}</button>
    </section>

    <template v-else-if="summary">
      <div class="dashboard-kpis">
        <article class="dashboard-kpi kpi-customers">
          <div class="kpi-heading">
            <span class="kpi-icon"><Icon name="customers" /></span>
            <span>{{ t('totalCustomers') }}</span>
          </div>
          <strong class="kpi-value">{{ formatNumber(summary.total_customers) }}</strong>
          <span class="kpi-hint">{{ t('totalCustomersHint') }}</span>
        </article>

        <article class="dashboard-kpi kpi-pipeline">
          <div class="kpi-heading">
            <span class="kpi-icon currency-icon">₴</span>
            <span>{{ t('openPipeline') }}</span>
          </div>
          <strong class="kpi-value">{{ formatMoney(summary.open_deals_value) }}</strong>
          <span class="kpi-hint">{{ t('openPipelineHint') }}</span>
        </article>

        <article class="dashboard-kpi kpi-revenue">
          <div class="kpi-heading">
            <span class="kpi-icon currency-icon">↗</span>
            <span>{{ t('expectedRevenue') }}</span>
          </div>
          <strong class="kpi-value">{{ formatMoney(summary.expected_revenue) }}</strong>
          <span class="kpi-hint">{{ t('expectedRevenueHint') }}</span>
        </article>

        <article class="dashboard-kpi kpi-win-rate">
          <div class="kpi-heading">
            <span class="kpi-icon percent-icon">%</span>
            <span>{{ t('winRate') }}</span>
          </div>
          <strong class="kpi-value">{{ summary.win_rate === null ? t('notAvailable') : `${formatNumber(summary.win_rate)}%` }}</strong>
          <span class="kpi-hint">{{ t('winRateHint') }}</span>
        </article>
      </div>

      <section class="dashboard-card funnel-card">
        <div class="dashboard-card-heading funnel-heading">
          <div>
            <span class="dashboard-card-eyebrow">{{ t('pipelineAnalysis') }}</span>
            <h3>{{ t('pipelineOverview') }}</h3>
            <p>{{ t('pipelineOverviewHint') }}</p>
          </div>
          <span class="total-deals-badge">{{ formatNumber(totalDeals) }} {{ t(totalDeals === 1 ? 'dealSingular' : 'dealsPlural') }}</span>
        </div>

        <div v-if="!totalDeals" class="dashboard-empty-chart">
          <div class="empty-chart-icon">∅</div>
          <strong>{{ t('dashboardEmpty') }}</strong>
          <span>{{ t('dashboardEmptyHint') }}</span>
        </div>

        <div v-else class="funnel-analytics-grid">
          <section class="funnel-panel funnel-distribution">
            <div class="funnel-panel-heading"><div><span>{{ t('dealDistribution') }}</span><small>{{ t('byCount') }}</small></div><strong>{{ formatNumber(totalDeals) }}</strong></div>
            <div class="funnel-distribution-layout">
              <div class="donut-chart" role="img" :aria-label="t('dealsByStatus')">
                <svg viewBox="0 0 180 180" aria-hidden="true">
                  <circle class="donut-track" cx="90" cy="90" r="63"></circle>
                  <circle v-for="segment in donutSegments" :key="segment.value" class="donut-segment" cx="90" cy="90" r="63" :stroke="segment.color" :stroke-dasharray="segment.dashArray" :stroke-dashoffset="segment.dashOffset"></circle>
                </svg>
                <div class="donut-center"><strong>{{ formatNumber(totalDeals) }}</strong><span>{{ t('dealsPlural') }}</span></div>
              </div>
              <div class="donut-legend">
                <div v-for="row in statusRows" :key="row.value" class="legend-row">
                  <span class="legend-color" :style="{ background: row.color, boxShadow: `0 0 12px ${row.color}66` }"></span>
                  <div><strong>{{ row.label }}</strong><small>{{ row.count }} {{ t(row.count === 1 ? 'dealSingular' : 'dealsPlural') }}</small></div>
                  <b>{{ row.share }}%</b>
                </div>
              </div>
            </div>
          </section>

          <section class="funnel-panel funnel-value">
            <div class="funnel-panel-heading"><div><span>{{ t('pipelineValueByStage') }}</span><small>{{ t('pipelineValueHint') }}</small></div><span class="summary-orb">₴</span></div>
            <div v-if="!totalPipelineValue" class="funnel-empty"><strong>{{ t('dashboardEmpty') }}</strong><span>{{ t('dashboardEmptyHint') }}</span></div>
            <div v-else class="stage-value-list">
              <div v-for="row in valueRows" :key="row.value" class="stage-value-row">
                <div class="stage-value-heading"><span><i class="legend-color" :style="{ background: row.color }"></i>{{ row.label }}</span><strong>{{ formatMoney(row.amount) }}</strong></div>
                <div class="stage-value-track"><span :style="{ width: `${row.width}%`, background: row.color, boxShadow: `0 0 12px ${row.color}55` }"></span></div>
                <div class="stage-value-meta"><span>{{ row.count }} {{ t(row.count === 1 ? 'dealSingular' : 'dealsPlural') }}</span><span>{{ t('weightedRevenue') }} {{ formatMoney(row.expected) }}</span></div>
              </div>
              <div class="stage-total"><span>{{ t('pipelineValue') }}</span><strong>{{ formatMoney(totalPipelineValue) }}</strong></div>
            </div>
          </section>
        </div>
      </section>

      <section class="dashboard-card forecast-card">
        <div class="dashboard-card-heading forecast-heading">
          <div>
            <span class="dashboard-card-eyebrow">{{ t('forecastTitle') }}</span>
            <h3>{{ t('forecastConfidence') }}</h3>
            <p>{{ t('forecastSubtitle') }}</p>
          </div>
          <span class="confidence-badge">{{ summary.forecast.confidence_level }}%</span>
        </div>

        <div v-if="!summary.open_deals_count" class="forecast-empty">
          <strong>{{ t('dashboardEmpty') }}</strong>
          <span>{{ t('dashboardEmptyHint') }}</span>
        </div>
        <div v-else class="forecast-layout">
          <div class="forecast-main">
            <div class="forecast-scale-labels"><span>0</span><span>{{ formatMoney(summary.open_deals_value) }}</span></div>
            <div class="forecast-rail" :aria-label="t('forecastConfidence')">
              <span class="forecast-band" :style="{ left: `${forecastPositions.conservative}%`, width: `${Math.max(forecastPositions.optimistic - forecastPositions.conservative, 1)}%` }"></span>
              <span class="forecast-marker marker-conservative" :style="{ left: `${forecastPositions.conservative}%` }"></span>
              <span class="forecast-marker marker-expected" :style="{ left: `${forecastPositions.expected}%` }"></span>
              <span class="forecast-marker marker-optimistic" :style="{ left: `${forecastPositions.optimistic}%` }"></span>
            </div>
            <div class="forecast-axis"><span>{{ t('forecastConservative') }}</span><span>{{ t('forecastExpected') }}</span><span>{{ t('forecastOptimistic') }}</span></div>
            <div class="forecast-mini-grid">
              <article class="forecast-mini conservative"><span>{{ t('forecastConservative') }}</span><strong>{{ formatMoney(summary.forecast.conservative_revenue) }}</strong></article>
              <article class="forecast-mini expected"><span>{{ t('forecastExpected') }}</span><strong>{{ formatMoney(summary.forecast.expected_revenue) }}</strong></article>
              <article class="forecast-mini optimistic"><span>{{ t('forecastOptimistic') }}</span><strong>{{ formatMoney(summary.forecast.optimistic_revenue) }}</strong></article>
            </div>
          </div>

          <aside class="forecast-insight" :class="`risk-${riskLevel}`">
            <div class="insight-top"><span class="risk-pulse"></span><span>{{ t('riskLevel') }}</span><strong>{{ riskLabel }}</strong></div>
            <div class="risk-value">{{ formatNumber(summary.forecast.risk_percent) }}%</div>
            <p>{{ riskText }}</p>
            <small>{{ t('forecastMethod') }}</small>
          </aside>
        </div>
      </section>

      <section v-if="analytics" class="dashboard-card trend-card">
        <div class="dashboard-card-heading trend-heading">
          <div>
            <span class="dashboard-card-eyebrow">{{ t('trendEyebrow') }}</span>
            <h3>{{ t('trendTitle') }}</h3>
            <p>{{ t('trendSubtitle') }}</p>
          </div>
          <div class="trend-legend"><span><i class="trend-dot pipeline"></i>{{ t('trendPipeline') }}</span><span><i class="trend-dot expected"></i>{{ t('trendExpected') }}</span></div>
        </div>
        <div v-if="trendHasData" class="trend-chart-wrap">
          <svg class="trend-chart" viewBox="0 0 720 230" role="img" :aria-label="t('trendTitle')">
            <line v-for="line in [0, 1, 2, 3]" :key="line" x1="20" :y1="24 + line * 52" x2="700" :y2="24 + line * 52" class="trend-grid-line"></line>
            <polyline :points="trendPipelinePoints" class="trend-line trend-line-pipeline"></polyline>
            <polyline :points="trendExpectedPoints" class="trend-line trend-line-expected"></polyline>
            <g v-for="point in trendChartPoints" :key="point.period">
              <circle :cx="point.x" :cy="point.pipelineY" r="4.5" class="trend-point pipeline"></circle>
              <circle :cx="point.x" :cy="point.expectedY" r="4" class="trend-point expected"></circle>
            </g>
          </svg>
          <div class="trend-axis"><span v-for="point in trendPoints" :key="point.period">{{ formatPeriod(point.period) }}</span></div>
        </div>
        <div v-else class="analytics-empty">{{ t('analyticsNoData') }}</div>
      </section>

      <div v-if="analytics" class="advanced-analytics-grid">
        <section class="dashboard-card conversion-card">
          <div class="dashboard-card-heading compact-heading">
            <div><span class="dashboard-card-eyebrow">{{ t('conversionEyebrow') }}</span><h3>{{ t('conversionTitle') }}</h3><p>{{ t('conversionSubtitle') }}</p></div>
          </div>
          <div class="conversion-list">
            <div v-for="row in analytics.stage_conversion" :key="`${row.from_stage}-${row.to_stage}`" class="conversion-row">
              <div class="conversion-row-heading"><span>{{ statusLabel(row.from_stage) }} <b>→</b> {{ statusLabel(row.to_stage) }}</span><strong>{{ formatPercent(row.conversion_percent) }}</strong></div>
              <div class="conversion-track"><span :style="{ width: `${row.conversion_percent || 0}%` }"></span></div>
              <small>{{ row.progressed_count }} / {{ row.entered_count }} {{ t('conversionProgressed') }}</small>
            </div>
          </div>
          <div class="duration-section">
            <div class="subsection-heading"><span>{{ t('durationTitle') }}</span><small>{{ t('durationSubtitle') }}</small></div>
            <div class="duration-list">
              <div v-for="row in analytics.stage_durations" :key="row.stage" class="duration-row"><span>{{ statusLabel(row.stage) }}</span><strong>{{ row.average_days === null ? t('notAvailable') : `${formatNumber(row.average_days)} ${t('daysShort')}` }}</strong></div>
            </div>
          </div>
        </section>

        <section class="dashboard-card decision-card">
          <div class="dashboard-card-heading compact-heading">
            <div><span class="dashboard-card-eyebrow">{{ t('decisionEyebrow') }}</span><h3>{{ t('decisionTitle') }}</h3><p>{{ t('decisionSubtitle') }}</p></div>
          </div>
          <div class="accuracy-summary">
            <div><span>{{ t('forecastAccuracy') }}</span><strong>{{ formatPercent(analytics.forecast_accuracy.accuracy_percent) }}</strong></div>
            <div><span>{{ t('forecastPredicted') }}</span><strong>{{ formatMoney(analytics.forecast_accuracy.predicted_revenue) }}</strong></div>
            <div><span>{{ t('forecastActual') }}</span><strong>{{ formatMoney(analytics.forecast_accuracy.actual_revenue) }}</strong></div>
          </div>
          <div class="risk-deals-heading"><span>{{ t('riskDealsTitle') }}</span><small>{{ t('riskDealsSubtitle') }}</small></div>
          <div v-if="analytics.risk_deals.length" class="risk-deals-list">
            <div v-for="deal in analytics.risk_deals" :key="deal.id" class="risk-deal-row">
              <div><strong>{{ deal.title }}</strong><small>{{ deal.customer_name }} · {{ deal.probability }}%</small></div><b>{{ formatMoney(deal.risk_value) }}</b>
            </div>
          </div>
          <div v-else class="analytics-empty compact-analytics-empty">{{ t('noRiskDeals') }}</div>
        </section>
      </div>
    </template>
  </section>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import Icon from '../components/Icon.vue'
import { getDashboardSummary, getMe } from '../api'
import { userService } from '../services/users'
import { locale, t } from '../i18n'

const statuses = ['New', 'Qualified', 'Proposal', 'Negotiation', 'Won', 'Lost']
const user = ref(null)
const managers = ref([])
const selectedOwnerId = ref('')
const summary = ref(null)
const loading = ref(true)
const error = ref('')
const lastUpdated = ref(null)

const isAdmin = computed(() => user.value?.role === 'Admin')
const totalDeals = computed(() => statuses.reduce((total, status) => total + Number(summary.value?.deals_by_status?.[status] || 0), 0))
const totalPipelineValue = computed(() => statuses.reduce((total, status) => total + Number(summary.value?.pipeline_value_by_status?.[status] || 0), 0))
const maxPipelineValue = computed(() => Math.max(...statuses.map(status => Number(summary.value?.pipeline_value_by_status?.[status] || 0)), 1))
const chartColors = { new: '#5e9cff', qualified: '#44b6ff', proposal: '#6bc7ff', negotiation: '#b36eff', won: '#2bd6a1', lost: '#ff7088' }
const donutCircumference = 2 * Math.PI * 63
const statusRows = computed(() => statuses.map(status => {
  const count = Number(summary.value?.deals_by_status?.[status] || 0)
  const amount = Number(summary.value?.pipeline_value_by_status?.[status] || 0)
  const expected = Number(summary.value?.expected_revenue_by_status?.[status] || 0)
  return { value: status, slug: status.toLowerCase(), label: statusLabel(status), count, amount, expected, share: totalDeals.value ? Math.round((count / totalDeals.value) * 100) : 0, color: chartColors[status.toLowerCase()] }
}))
const donutSegments = computed(() => {
  let offset = 0
  return statusRows.value.map(row => {
    const length = totalDeals.value ? (row.count / totalDeals.value) * donutCircumference : 0
    const segment = { ...row, dashArray: `${length} ${donutCircumference - length}`, dashOffset: -offset }
    offset += length
    return segment
  })
})
// The distribution chart keeps every status visible, including zeroes. For the
// value chart, zero-value stages add noise and make the card unnecessarily tall,
// so only stages that currently contain deals are rendered.
const valueRows = computed(() => statusRows.value
  .filter(row => row.count > 0 || row.amount > 0)
  .map(row => ({ ...row, width: row.amount ? Math.max((row.amount / maxPipelineValue.value) * 100, 7) : 0 })))
const forecastPositions = computed(() => {
  const total = Number(summary.value?.open_deals_value || 0)
  const forecast = summary.value?.forecast
  const position = value => total ? Math.min(Math.max((Number(value || 0) / total) * 100, 0), 100) : 0
  return {
    conservative: position(forecast?.conservative_revenue),
    expected: position(forecast?.expected_revenue),
    optimistic: position(forecast?.optimistic_revenue),
  }
})
const riskLevel = computed(() => {
  const risk = Number(summary.value?.forecast?.risk_percent || 0)
  if (risk >= 35) return 'high'
  if (risk >= 20) return 'medium'
  return 'low'
})
const riskLabel = computed(() => t(`risk${riskLevel.value.charAt(0).toUpperCase()}${riskLevel.value.slice(1)}`))
const riskText = computed(() => t(`risk${riskLevel.value.charAt(0).toUpperCase()}${riskLevel.value.slice(1)}Text`))
const analytics = computed(() => summary.value?.analytics || null)
const trendPoints = computed(() => analytics.value?.monthly_trend || [])
const trendMax = computed(() => Math.max(...trendPoints.value.map(point => Number(point.pipeline_value || 0)), 1))
const trendChartPoints = computed(() => {
  const width = 680
  const height = 170
  const top = 24
  const count = Math.max(trendPoints.value.length - 1, 1)
  return trendPoints.value.map((point, index) => {
    const x = 20 + (index / count) * width
    const pipeline = Number(point.pipeline_value || 0)
    const expected = Number(point.expected_revenue || 0)
    return {
      period: point.period,
      x,
      pipelineY: top + height - (pipeline / trendMax.value) * height,
      expectedY: top + height - (expected / trendMax.value) * height,
    }
  })
})
const trendPipelinePoints = computed(() => trendChartPoints.value.map(point => `${point.x},${point.pipelineY}`).join(' '))
const trendExpectedPoints = computed(() => trendChartPoints.value.map(point => `${point.x},${point.expectedY}`).join(' '))
const trendHasData = computed(() => trendPoints.value.some(point => Number(point.pipeline_value || 0) > 0 || Number(point.expected_revenue || 0) > 0))

function statusLabel(status) {
  const key = `status${status.charAt(0).toUpperCase()}${status.slice(1).toLowerCase()}`
  return t(key)
}

function formatNumber(value) {
  return new Intl.NumberFormat(locale.value === 'uk' ? 'uk-UA' : 'en-US', { maximumFractionDigits: 2 }).format(Number(value || 0))
}

function formatMoney(value) {
  return new Intl.NumberFormat(locale.value === 'uk' ? 'uk-UA' : 'en-US', { style: 'currency', currency: 'UAH', currencyDisplay: 'symbol', maximumFractionDigits: 2 }).format(Number(value || 0))
}

function formatPercent(value) {
  return value === null || value === undefined ? t('notAvailable') : `${formatNumber(value)}%`
}

function formatPeriod(value) {
  const date = new Date(`${value}-01T00:00:00Z`)
  return new Intl.DateTimeFormat(locale.value === 'uk' ? 'uk-UA' : 'en-US', { month: 'short' }).format(date)
}

function formatUpdated(value) {
  return new Intl.DateTimeFormat(locale.value === 'uk' ? 'uk-UA' : 'en-US', { dateStyle: 'short', timeStyle: 'short' }).format(value)
}

async function loadManagers() {
  try {
    const users = await userService.list()
    managers.value = users.filter(item => item.role === 'Manager')
  } catch {
    managers.value = []
  }
}

async function loadDashboard() {
  loading.value = true
  error.value = ''
  summary.value = null
  try {
    summary.value = await getDashboardSummary(isAdmin.value ? selectedOwnerId.value : '')
    lastUpdated.value = new Date()
  } catch (requestError) {
    error.value = requestError?.message || t('dashboardError')
  } finally {
    loading.value = false
  }
}

onMounted(async () => {
  try {
    user.value = await getMe()
    if (isAdmin.value) await loadManagers()
  } catch (requestError) {
    error.value = requestError?.message || t('dashboardError')
    loading.value = false
    return
  }
  await loadDashboard()
})
</script>
