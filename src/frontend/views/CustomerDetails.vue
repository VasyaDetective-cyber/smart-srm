<template>
  <section>
    <div v-if="loading" class="state-card"><span class="spinner"></span><p>{{ t('loading') }}</p></div>
    <div v-else-if="error" class="feedback error">{{ error }}</div>
    <template v-else-if="customer">
      <RouterLink class="back-link" to="/customers">{{ t('back') }}</RouterLink>
      <div class="details-heading">
        <div>
          <span class="eyebrow">{{ t('details') }}</span>
          <h1>{{ customer.name }}</h1>
        </div>
        <div>
          <button class="ghost-btn" @click="goEdit">{{ t('edit') }}</button>
          <button class="danger-btn" @click="showDelete = true">{{ t('delete') }}</button>
        </div>
      </div>
      <div class="details-grid">
        <article class="detail-card">
          <span class="detail-label">{{ t('companyInfo') }}</span>
          <h3>{{ customer.name }}</h3>
          <dl>
            <div><dt>{{ t('industry') }}</dt><dd>{{ customer.industry || t('notSpecified') }}</dd></div>
            <div><dt>{{ t('email') }}</dt><dd>{{ customer.email || t('notSpecified') }}</dd></div>
            <div><dt>{{ t('phone') }}</dt><dd>{{ customer.phone || t('notSpecified') }}</dd></div>
            <div><dt>{{ t('address') }}</dt><dd>{{ customer.address || t('notSpecified') }}</dd></div>
          </dl>
        </article>
        <article class="detail-card">
          <span class="detail-label">{{ t('recordInfo') }}</span>
          <dl>
            <div><dt>{{ t('created') }}</dt><dd>{{ formatDate(customer.created_at) }}</dd></div>
            <div><dt>{{ t('updated') }}</dt><dd>{{ formatDate(customer.updated_at) }}</dd></div>
            <div><dt>{{ t('id') }}</dt><dd class="id-value">{{ customer.id }}</dd></div>
          </dl>
        </article>
      </div>
      <div class="related-grid">
        <article class="related-card">
          <div class="related-head">
            <div><span class="detail-label">{{ t('relatedContacts') }}</span><h3>{{ contacts.length }}</h3></div>
            <RouterLink class="ghost-btn" :to="`/contacts?customer_id=${customer.id}`">{{ t('viewAll') }}</RouterLink>
          </div>
          <div v-if="contactsError" class="related-empty related-error">{{ contactsError }}</div>
          <div v-else-if="!contacts.length" class="related-empty">{{ t('noRelated') }}</div>
          <RouterLink v-for="contact in contacts.slice(0, 5)" :key="contact.id" class="related-row" :to="`/contacts/${contact.id}`">
            <span class="company-avatar contact-avatar">{{ initials(contact) }}</span>
            <span><strong>{{ contact.first_name }} {{ contact.last_name }}</strong><small>{{ contact.title || t('notSpecified') }}</small></span>
            <span class="related-arrow">→</span>
          </RouterLink>
          <RouterLink v-if="!contactsError" class="related-add" :to="`/contacts?customer_id=${customer.id}&create=1`">＋ {{ t('addRelatedContact') }}</RouterLink>
        </article>
        <article class="related-card">
          <div class="related-head">
            <div><span class="detail-label">{{ t('relatedDeals') }}</span><h3>{{ deals.length }}</h3></div>
            <RouterLink class="ghost-btn" :to="`/deals?customer_id=${customer.id}`">{{ t('viewAll') }}</RouterLink>
          </div>
          <div v-if="dealsError" class="related-empty related-error">{{ dealsError }}</div>
          <div v-else-if="!deals.length" class="related-empty">{{ t('noRelated') }}</div>
          <RouterLink v-for="deal in deals.slice(0, 5)" :key="deal.id" class="related-row" :to="`/deals/${deal.id}`">
            <span class="company-avatar deal-avatar">◇</span>
            <span><strong>{{ deal.title }}</strong><small>{{ statusLabel(deal.status) }} · {{ formatAmount(deal.amount) }} {{ t('currency') }}</small></span>
            <span class="related-arrow">→</span>
          </RouterLink>
          <RouterLink v-if="!dealsError" class="related-add" :to="`/deals?customer_id=${customer.id}&create=1`">＋ {{ t('addRelatedDeal') }}</RouterLink>
        </article>
      </div>
      <article class="related-card related-full">
        <div class="related-head">
          <div><span class="detail-label">{{ t('relatedActivities') }}</span><h3>{{ activities.length }}</h3></div>
          <div class="related-head-actions">
            <button v-if="!activitiesError" class="ghost-btn" @click="openActivityModal">＋ {{ t('addRelatedActivity') }}</button>
            <RouterLink class="ghost-btn" :to="`/activities?customer_id=${customer.id}`">{{ t('viewAll') }}</RouterLink>
          </div>
        </div>
        <div v-if="activitiesError" class="related-empty related-error">{{ activitiesError }}</div>
        <div v-else-if="!activities.length" class="related-empty">{{ t('noRelated') }}</div>
        <div v-for="activity in activities.slice(0, 5)" :key="activity.id" class="related-row">
          <span class="activity-badge" :class="activity.activity_type.toLowerCase()"><i></i>{{ t(`type${activity.activity_type}`) }}</span>
          <span>
            <strong>{{ activity.title }}</strong>
            <small>{{ formatDateTime(activity.created_at) }}<template v-if="activity.scheduled_date"> · {{ t('scheduledFor') }}: {{ formatDateTime(activity.scheduled_date) }}</template></small>
          </span>
        </div>
      </article>
    </template>
    <div v-if="activityModal" class="modal-backdrop" @click.self="activityModal = false">
      <section class="modal-card">
        <button class="modal-close" @click="activityModal = false">×</button>
        <span class="eyebrow">{{ t('newActivity') }}</span>
        <h2>{{ t('createActivity') }}</h2>
        <p class="muted">{{ customer?.name }}</p>
        <ActivityForm
          :activity="{ customer_id: customer?.id }"
          :customers="customer ? [customer] : []"
          :deals="deals"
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
        <h2>{{ t('deleteQuestion') }}</h2>
        <p class="muted">{{ t('deleteText') }} <strong>{{ customer?.name }}</strong>.</p>
        <div class="form-actions">
          <button class="ghost-btn" @click="showDelete = false">{{ t('cancel') }}</button>
          <button class="danger-btn" :disabled="deleting" @click="remove">{{ deleting ? '…' : t('confirmDelete') }}</button>
        </div>
      </section>
    </div>
  </section>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { customerService } from '../services/customers'
import { contactService } from '../services/contacts'
import { dealService } from '../services/deals'
import { activityService } from '../services/activities'
import ActivityForm from '../components/activities/ActivityForm.vue'
import { t } from '../i18n'
import { formatDate, formatDateTime } from '../date'

const route = useRoute()
const router = useRouter()
const customer = ref(null)
const contacts = ref([])
const deals = ref([])
const activities = ref([])
const contactsError = ref('')
const dealsError = ref('')
const activitiesError = ref('')
const loading = ref(true)
const error = ref('')
const showDelete = ref(false)
const deleting = ref(false)
const activityModal = ref(false)
const savingActivity = ref(false)
const activityFormError = ref('')

async function load() {
  try {
    customer.value = await customerService.get(route.params.id)
    contactsError.value = ''
    dealsError.value = ''
    activitiesError.value = ''
    const results = await Promise.allSettled([
      contactService.list('', customer.value.id, 0, 100),
      dealService.list({ customer_id: customer.value.id, skip: 0, limit: 100 }),
      activityService.list({ customer_id: customer.value.id, skip: 0, limit: 100 }),
    ])
    if (results[0].status === 'fulfilled') contacts.value = results[0].value
    else { contacts.value = []; contactsError.value = t('relatedContactsLoadError') }

    if (results[1].status === 'fulfilled') deals.value = results[1].value
    else { deals.value = []; dealsError.value = t('relatedDealsLoadError') }

    if (results[2].status === 'fulfilled') activities.value = results[2].value
    else { activities.value = []; activitiesError.value = t('relatedActivitiesLoadError') }
  } catch (e) {
    error.value = e.message
  } finally {
    loading.value = false
  }
}

function goEdit() { router.push({ path: '/customers', query: { edit: customer.value.id } }) }
function initials(contact) { return `${contact.first_name?.[0] || ''}${contact.last_name?.[0] || ''}`.toUpperCase() }
function statusLabel(status) { return t(`status${status}`) }
function formatAmount(value) { return Number(value).toLocaleString(localStorage.getItem('smart_crm_locale') === 'en' ? 'en-US' : 'uk-UA', { minimumFractionDigits: 2, maximumFractionDigits: 2 }) }
function openActivityModal() { activityFormError.value = ''; activityModal.value = true }

async function saveActivity(data) {
  savingActivity.value = true
  activityFormError.value = ''
  try {
    await activityService.create(data)
    activityModal.value = false
    activities.value = await activityService.list({ customer_id: customer.value.id, skip: 0, limit: 100 })
  } catch (e) {
    activityFormError.value = e.message
  } finally {
    savingActivity.value = false
  }
}

async function remove() {
  deleting.value = true
  try {
    await customerService.remove(customer.value.id)
    router.push('/customers')
  } catch (e) {
    error.value = e.message
    showDelete.value = false
  } finally {
    deleting.value = false
  }
}

onMounted(load)
</script>
