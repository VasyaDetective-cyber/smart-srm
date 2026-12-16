<template>
  <section class="workspace-page">
    <div class="customer-actions action-only"><button class="primary-btn add-btn" @click="openCreate">{{ t('addActivity') }}</button></div>
    <div v-if="error" class="feedback error">{{ error }}</div>
    <div class="filter-bar deal-filters">
      <div class="search-box">
        <span aria-hidden="true"><Icon name="search" /></span>
        <input v-model="filters.search" @input="onSearch" :placeholder="t('searchActivities')" :aria-label="t('searchActivities')" />
      </div>
      <select v-model="filters.activity_type" @change="refresh" :aria-label="t('activityType')">
        <option value="">{{ t('allTypes') }}</option>
        <option v-for="type in activityTypes" :key="type" :value="type">{{ t(`type${type}`) }}</option>
      </select>
      <select v-model="filters.customer_id" @change="onCustomerFilterChange" :aria-label="t('dealCustomer')">
        <option value="">{{ t('allCustomers') }}</option>
        <option v-for="customer in customers" :key="customer.id" :value="customer.id">{{ customer.name }}</option>
      </select>
      <select v-model="filters.deal_id" @change="refresh" :aria-label="t('relatedDeal')">
        <option value="">{{ t('allDeals') }}</option>
        <option v-for="deal in filteredDealOptions" :key="deal.id" :value="deal.id">{{ deal.title }}</option>
      </select>
    </div>
    <div class="deal-advanced-filters">
      <label><span>{{ t('dateFrom') }}</span><input v-model="filters.date_from" type="date" lang="uk-UA" /></label>
      <label><span>{{ t('dateTo') }}</span><input v-model="filters.date_to" type="date" lang="uk-UA" /></label>
      <button class="ghost-btn filter-apply" @click="refresh">{{ t('applyFilters') }}</button>
      <button v-if="hasFilters()" class="ghost-btn filter-clear" @click="clearFilters">{{ t('clearFilters') }}</button>
    </div>
    <div v-if="loading" class="state-card"><span class="spinner"></span><p>{{ t('loading') }}</p></div>
    <div v-else-if="!displayedActivities.length" class="state-card">
      <div class="empty-icon">◷</div>
      <h3>{{ hasFilters() ? t('noActivityResults') : t('noActivities') }}</h3>
      <p class="muted">{{ hasFilters() ? t('tryAgain') : t('activitiesSubtitle') }}</p>
      <button v-if="!hasFilters()" class="primary-btn compact" @click="openCreate">{{ t('addFirstActivity') }}</button>
    </div>
    <template v-else>
      <div class="activity-list">
        <article v-for="activity in displayedActivities" :key="activity.id" class="activity-item">
          <div class="activity-item-head">
            <div class="activity-item-main">
              <div class="activity-item-title-row">
                <span class="activity-badge" :class="activity.activity_type.toLowerCase()"><i></i>{{ t(`type${activity.activity_type}`) }}</span>
                <h3>{{ activity.title }}</h3>
              </div>
              <p v-if="activity.description" class="activity-description">{{ activity.description }}</p>
            </div>
            <div class="row-actions">
              <button @click="openEdit(activity)"><span aria-hidden="true">✎</span> {{ t('edit') }}</button>
              <button class="danger-link" @click="confirmDelete(activity)"><span aria-hidden="true">⌫</span> {{ t('delete') }}</button>
            </div>
          </div>
          <div class="activity-meta">
            <span>{{ t('dealCustomer') }}: <RouterLink class="inline-link" :to="`/customers/${activity.customer_id}`">{{ customerName(activity.customer_id) }}</RouterLink></span>
            <span v-if="activity.deal_id">{{ t('relatedDeal') }}: <RouterLink class="inline-link" :to="`/deals/${activity.deal_id}`">{{ dealTitle(activity.deal_id) }}</RouterLink></span>
            <span v-if="activity.scheduled_date">{{ t('scheduledFor') }}: {{ formatDateTime(activity.scheduled_date) }}</span>
            <span>{{ t('loggedAt') }}: {{ formatDateTime(activity.created_at) }}</span>
          </div>
        </article>
      </div>
      <div class="pagination activity-pagination">
        <span>{{ t('page') }} {{ page }}</span>
        <div>
          <button class="ghost-btn" :disabled="page === 1" @click="goPage(page - 1)">← {{ t('previous') }}</button>
          <button class="ghost-btn" :disabled="!hasMore" @click="goPage(page + 1)">{{ t('next') }} →</button>
        </div>
      </div>
    </template>
    <div v-if="modal" class="modal-backdrop" @click.self="closeModal">
      <section class="modal-card">
        <button class="modal-close" @click="closeModal">×</button>
        <span class="eyebrow">{{ modal === 'create' ? t('newActivity') : t('editActivity') }}</span>
        <h2>{{ modal === 'create' ? t('createActivity') : t('edit') }}</h2>
        <p class="muted">{{ t('activitiesSubtitle') }}</p>
        <ActivityForm
          :activity="selected || (modal === 'create' && (filters.customer_id || filters.deal_id) ? { customer_id: filters.customer_id, deal_id: filters.deal_id } : null)"
          :editing="modal === 'edit'"
          :customers="customers"
          :deals="deals"
          :saving="saving"
          :error="formError"
          :submit-label="modal === 'create' ? t('createActivity') : t('saveActivity')"
          @submit="saveActivity"
          @cancel="closeModal"
        />
      </section>
    </div>
    <div v-if="deleteTarget" class="modal-backdrop" @click.self="deleteTarget = null">
      <section class="modal-card confirm-card">
        <div class="warning-icon">!</div>
        <h2>{{ t('deleteActivityQuestion') }}</h2>
        <p class="muted">{{ t('deleteActivityText') }} <strong>{{ deleteTarget.title }}</strong>.</p>
        <div class="form-actions">
          <button class="ghost-btn" @click="deleteTarget = null">{{ t('cancel') }}</button>
          <button class="danger-btn" :disabled="saving" @click="removeActivity">{{ saving ? '…' : t('confirmDeleteActivity') }}</button>
        </div>
      </section>
    </div>
  </section>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute } from 'vue-router'
import { activityService } from '../services/activities'
import { customerService } from '../services/customers'
import { dealService } from '../services/deals'
import ActivityForm from '../components/activities/ActivityForm.vue'
import Icon from '../components/Icon.vue'
import { t } from '../i18n'
import { formatDateTime } from '../date'

const activityTypes = ['Call', 'Meeting', 'Email', 'Note']
const route = useRoute()
const activities = ref([])
const customers = ref([])
const deals = ref([])
const loading = ref(true)
const error = ref('')
const page = ref(1)
const hasMore = ref(false)
const modal = ref(null)
const selected = ref(null)
const deleteTarget = ref(null)
const saving = ref(false)
const formError = ref('')
const filters = reactive({ search: '', activity_type: '', customer_id: '', deal_id: '', date_from: '', date_to: '' })

let searchTimer
let requestId = 0
const displayedActivities = computed(() => activities.value.slice(0, 20))
const filteredDealOptions = computed(() => (filters.customer_id ? deals.value.filter(deal => deal.customer_id === filters.customer_id) : deals.value))

async function load(showLoading = true) {
  const currentRequest = ++requestId
  if (showLoading) {
    loading.value = true
    activities.value = []
    hasMore.value = false
  }
  error.value = ''
  try {
    const result = await activityService.list({ ...filters, skip: (page.value - 1) * 20, limit: 21 })
    if (currentRequest !== requestId) return
    if (page.value > 1 && result.length === 0) {
      page.value -= 1
      return load(showLoading)
    }
    activities.value = result
    hasMore.value = result.length > 20
  } catch (e) {
    if (currentRequest === requestId) {
      activities.value = []
      hasMore.value = false
      error.value = e.message
    }
  } finally {
    if (currentRequest === requestId) loading.value = false
  }
}

async function refresh() { page.value = 1; await load() }
function onSearch() { clearTimeout(searchTimer); page.value = 1; searchTimer = setTimeout(() => load(true), 300) }
function onCustomerFilterChange() {
  if (filters.deal_id && !deals.value.some(deal => deal.id === filters.deal_id && (!filters.customer_id || deal.customer_id === filters.customer_id))) {
    filters.deal_id = ''
  }
  refresh()
}
function hasFilters() { return Object.values(filters).some(value => value !== '' && value !== null && value !== undefined) }
function clearFilters() { Object.keys(filters).forEach(key => { filters[key] = '' }); refresh() }
function goPage(nextPage) { page.value = nextPage; load() }
function customerName(id) { return customers.value.find(c => c.id === id)?.name || '—' }
function dealTitle(id) { return deals.value.find(d => d.id === id)?.title || '—' }
function openCreate() { selected.value = null; formError.value = ''; modal.value = 'create' }
function openEdit(activity) { selected.value = activity; formError.value = ''; modal.value = 'edit' }
function closeModal() { modal.value = null; selected.value = null }

async function saveActivity(data) {
  saving.value = true
  formError.value = ''
  try {
    if (modal.value === 'create') await activityService.create(data)
    else await activityService.update(selected.value.id, data)
    closeModal()
    await load()
  } catch (e) {
    formError.value = e.message
  } finally {
    saving.value = false
  }
}

function confirmDelete(activity) { deleteTarget.value = activity }
async function removeActivity() {
  saving.value = true
  try {
    await activityService.remove(deleteTarget.value.id)
    deleteTarget.value = null
    await load()
  } catch (e) {
    error.value = e.message
  } finally {
    saving.value = false
  }
}

onMounted(async () => {
  try {
    [customers.value, deals.value] = await Promise.all([customerService.list('', 0, 100), dealService.list({ skip: 0, limit: 100 })])
    if (route.query.customer_id) filters.customer_id = route.query.customer_id
    if (route.query.deal_id) {
      filters.deal_id = route.query.deal_id
      if (!filters.customer_id) {
        const linkedDeal = deals.value.find(d => d.id === route.query.deal_id)
        if (linkedDeal) filters.customer_id = linkedDeal.customer_id
      }
    }
    await load()
    if (route.query.create) openCreate()
  } catch (e) {
    error.value = e.message
    loading.value = false
  }
})
</script>
