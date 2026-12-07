<template>
  <section>
    <div v-if="loading" class="state-card"><span class="spinner"></span><p>{{ t('loading') }}</p></div>
    <div v-else-if="error" class="feedback error">{{ error }}</div>
    <template v-else-if="deal">
      <RouterLink class="back-link" to="/deals">← {{ t('deals') }}</RouterLink>
      <div class="details-heading">
        <div>
          <span class="eyebrow">{{ t('dealDetails') }}</span>
          <h1>{{ deal.title }}</h1>
          <p class="muted">{{ customerName }}</p>
        </div>
        <div>
          <button class="ghost-btn" @click="modal = true">{{ t('edit') }}</button>
          <button class="danger-btn" @click="showDelete = true">{{ t('delete') }}</button>
        </div>
      </div>
      <div class="details-grid">
        <article class="detail-card">
          <span class="detail-label">{{ t('dealInfo') }}</span>
          <h3>{{ deal.title }}</h3>
          <div class="deal-hero-status">
            <span class="status-chip" :class="statusClass(deal.status)"><i></i>{{ statusLabel(deal.status) }}</span>
            <span>{{ deal.probability }}% {{ t('probability').toLowerCase() }}</span>
          </div>
          <div v-if="nextStatuses(deal.status).length" class="status-transition-box">
            <select v-model="selectedNextStatus" :aria-label="t('changeStatus')">
              <option value="">{{ t('selectNextStage') }}</option>
              <option v-for="status in nextStatuses(deal.status)" :key="status" :value="status">{{ statusLabel(status) }}</option>
            </select>
            <button class="primary-btn compact" :disabled="!selectedNextStatus || updatingStatus" @click="changeStatus">
              {{ updatingStatus ? '…' : t('updateStatus') }}
            </button>
          </div>
          <dl>
            <div><dt>{{ t('amount') }}</dt><dd class="big-value">{{ formatAmount(deal.amount) }} {{ t('currency') }}</dd></div>
            <div><dt>{{ t('expectedCloseDate') }}</dt><dd>{{ formatDate(deal.expected_close_date) }}</dd></div>
            <div><dt>{{ t('dealCustomer') }}</dt><dd><RouterLink class="inline-link" :to="`/customers/${deal.customer_id}`">{{ customerName }}</RouterLink></dd></div>
          </dl>
        </article>
        <article class="detail-card">
          <span class="detail-label">{{ t('recordInfo') }}</span>
          <dl>
            <div><dt>{{ t('created') }}</dt><dd>{{ formatDate(deal.created_at) }}</dd></div>
            <div><dt>{{ t('updated') }}</dt><dd>{{ formatDate(deal.updated_at) }}</dd></div>
            <div><dt>{{ t('id') }}</dt><dd class="id-value">{{ deal.id }}</dd></div>
            <div><dt>{{ t('status') }}</dt><dd>{{ statusLabel(deal.status) }}</dd></div>
            <div v-if="deal.closed_at"><dt>{{ t('closedAt') }}</dt><dd>{{ formatDateTime(deal.closed_at) }}</dd></div>
          </dl>
        </article>
      </div>
      <article class="related-card related-full">
        <div class="related-head">
          <div><span class="detail-label">{{ t('dealActivities') }}</span><h3>{{ activities.length }}</h3></div>
          <div class="related-head-actions">
            <button class="ghost-btn" @click="openActivityModal">＋ {{ t('addRelatedActivity') }}</button>
            <RouterLink class="ghost-btn" :to="`/activities?customer_id=${deal.customer_id}&deal_id=${deal.id}`">{{ t('viewAll') }}</RouterLink>
          </div>
        </div>
        <div v-if="activitiesError" class="related-empty related-error">{{ activitiesError }}</div>
        <div v-else-if="!activities.length" class="related-empty">{{ t('noRelated') }}</div>
        <div v-for="activity in activities" :key="activity.id" class="related-row">
          <span class="activity-badge" :class="activity.activity_type.toLowerCase()"><i></i>{{ t(`type${activity.activity_type}`) }}</span>
          <span>
            <strong>{{ activity.title }}</strong>
            <small>
              <template v-if="activity.description">{{ activity.description }} · </template>
              {{ formatDateTime(activity.created_at) }}
              <template v-if="activity.scheduled_date"> · {{ t('scheduledFor') }}: {{ formatDateTime(activity.scheduled_date) }}</template>
            </small>
          </span>
        </div>
      </article>
    </template>
    <div v-if="modal" class="modal-backdrop" @click.self="modal = false">
      <section class="modal-card">
        <button class="modal-close" @click="modal = false">×</button>
        <span class="eyebrow">{{ t('editDeal') }}</span>
        <h2>{{ t('edit') }}</h2>
        <p class="muted">{{ t('dealsSubtitle') }}</p>
        <DealForm :deal="deal" editing :customers="customers" :status-options="nextStatuses(deal.status)" :saving="saving" :error="formError" :submit-label="t('saveDeal')" @submit="save" @cancel="modal = false" />
      </section>
    </div>
    <div v-if="activityModal" class="modal-backdrop" @click.self="activityModal = false">
      <section class="modal-card">
        <button class="modal-close" @click="activityModal = false">×</button>
        <span class="eyebrow">{{ t('newActivity') }}</span>
        <h2>{{ t('createActivity') }}</h2>
        <p class="muted">{{ deal?.title }}</p>
        <ActivityForm
          :activity="{ customer_id: deal?.customer_id, deal_id: deal?.id }"
          :customers="customers"
          :deals="deal ? [deal] : []"
          :saving="savingActivity"
          :error="activityFormError"
          :submit-label="t('createActivity')"
          @submit="saveActivity"
          @cancel="activityModal = false"
        />
      </section>
    </div>
    <div v-if="showDelete" class="modal-backdrop" @click.self="showDelete = false">
      <section class="modal-card confirm-card">
        <div class="warning-icon">!</div>
        <h2>{{ t('deleteDealQuestion') }}</h2>
        <p class="muted">{{ t('deleteDealText') }}</p>
        <div class="form-actions">
          <button class="ghost-btn" @click="showDelete = false">{{ t('cancel') }}</button>
          <button class="danger-btn" :disabled="saving" @click="remove">{{ saving ? '…' : t('confirmDeleteDeal') }}</button>
        </div>
      </section>
    </div>
  </section>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { customerService } from '../services/customers'
import { dealService } from '../services/deals'
import { activityService } from '../services/activities'
import DealForm from '../components/deals/DealForm.vue'
import ActivityForm from '../components/activities/ActivityForm.vue'
import { t } from '../i18n'
import { formatDate, formatDateTime } from '../date'

const transitions = { New: ['Qualified'], Qualified: ['Proposal'], Proposal: ['Negotiation'], Negotiation: ['Won', 'Lost'], Won: [], Lost: [] }
const route = useRoute()
const router = useRouter()
const deal = ref(null)
const customers = ref([])
const activities = ref([])
const activitiesError = ref('')
const loading = ref(true)
const error = ref('')
const modal = ref(false)
const showDelete = ref(false)
const saving = ref(false)
const formError = ref('')
const selectedNextStatus = ref('')
const updatingStatus = ref(false)
const activityModal = ref(false)
const savingActivity = ref(false)
const activityFormError = ref('')

const customerName = computed(() => customers.value.find(customer => customer.id === deal.value?.customer_id)?.name || t('notSpecified'))
function nextStatuses(status) { return transitions[status] || [] }
function statusLabel(status) { return t(`status${status}`) }
function statusClass(status) { return status.toLowerCase() }
function formatAmount(value) { return Number(value).toLocaleString(localStorage.getItem('smart_crm_locale') === 'en' ? 'en-US' : 'uk-UA', { minimumFractionDigits: 2, maximumFractionDigits: 2 }) }

async function loadActivities() {
  activitiesError.value = ''
  try {
    activities.value = await activityService.list({ deal_id: route.params.id, skip: 0, limit: 100 })
  } catch {
    activities.value = []
    activitiesError.value = t('relatedActivitiesLoadError')
  }
}

async function load() {
  try {
    [deal.value, customers.value] = await Promise.all([dealService.get(route.params.id), customerService.list('', 0, 100)])
    await loadActivities()
  } catch (e) {
    error.value = e.message
  } finally {
    loading.value = false
  }
}

async function changeStatus() {
  if (!selectedNextStatus.value) return
  updatingStatus.value = true
  error.value = ''
  try {
    deal.value = await dealService.update(deal.value.id, { status: selectedNextStatus.value })
    selectedNextStatus.value = ''
    await loadActivities()
  } catch (e) {
    error.value = e.message
  } finally {
    updatingStatus.value = false
  }
}

async function save(data) {
  saving.value = true
  formError.value = ''
  try {
    deal.value = await dealService.update(deal.value.id, data)
    modal.value = false
    await loadActivities()
  } catch (e) {
    formError.value = e.message
  } finally {
    saving.value = false
  }
}

function openActivityModal() {
  activityFormError.value = ''
  activityModal.value = true
}

async function saveActivity(data) {
  savingActivity.value = true
  activityFormError.value = ''
  try {
    await activityService.create(data)
    activityModal.value = false
    await loadActivities()
  } catch (e) {
    activityFormError.value = e.message
  } finally {
    savingActivity.value = false
  }
}

async function remove() {
  saving.value = true
  try {
    await dealService.remove(deal.value.id)
    router.push('/deals')
  } catch (e) {
    error.value = e.message
    showDelete.value = false
  } finally {
    saving.value = false
  }
}

onMounted(load)
</script>
