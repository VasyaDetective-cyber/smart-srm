<template>
  <form class="entity-form" @submit.prevent="submit">
    <div class="form-grid">
      <label>
        {{ t('activityType') }} <span>*</span>
        <select v-model="form.activity_type" required>
          <option v-for="type in activityTypes" :key="type" :value="type">{{ t(`type${type}`) }}</option>
        </select>
      </label>
      <label>
        {{ t('scheduledDate') }}
        <input v-model="form.scheduled_date" type="datetime-local" :min="minDateTime" />
        <small class="field-hint">{{ t('scheduledDateHint') }}</small>
      </label>
      <label class="wide">
        {{ t('activityTitle') }} <span>*</span>
        <input v-model.trim="form.title" required maxlength="255" />
      </label>
      <label>
        {{ t('dealCustomer') }} <span>*</span>
        <select v-model="form.customer_id" required>
          <option value="" disabled>{{ t('selectCustomer') }}</option>
          <option v-for="customer in customers" :key="customer.id" :value="customer.id">{{ customer.name }}</option>
        </select>
      </label>
      <label>
        {{ t('relatedDeal') }}
        <select v-model="form.deal_id" :disabled="!form.customer_id">
          <option value="">{{ t('optionalDeal') }}</option>
          <option v-for="deal in customerDeals" :key="deal.id" :value="deal.id">{{ deal.title }}</option>
        </select>
      </label>
      <label class="wide">
        {{ t('activityDescription') }}
        <textarea v-model.trim="form.description" rows="3"></textarea>
      </label>
    </div>
    <p v-if="localError || error" class="form-error">{{ localError || error }}</p>
    <div class="form-actions">
      <button type="button" class="ghost-btn" @click="$emit('cancel')">{{ t('cancel') }}</button>
      <button class="primary-btn compact" :disabled="saving">{{ saving ? '…' : submitLabel }} <span>→</span></button>
    </div>
  </form>
</template>

<script setup>
import { computed, reactive, ref, watch } from 'vue'
import { t } from '../../i18n'

const activityTypes = ['Call', 'Meeting', 'Email', 'Note']
const props = defineProps({
  activity: { type: Object, default: null },
  editing: Boolean,
  customers: { type: Array, default: () => [] },
  deals: { type: Array, default: () => [] },
  saving: Boolean,
  error: String,
  submitLabel: { type: String, default: 'Save' },
})
const emit = defineEmits(['submit', 'cancel'])

const localError = ref('')
const form = reactive({
  activity_type: 'Note',
  title: '',
  description: '',
  customer_id: '',
  deal_id: '',
  scheduled_date: '',
})

function toLocalInput(value) {
  if (!value) return ''
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return ''
  const pad = n => String(n).padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`
}

const minDateTime = computed(() => toLocalInput(new Date()))
const customerDeals = computed(() => props.deals.filter(deal => deal.customer_id === form.customer_id))

watch(
  () => props.activity,
  value => {
    localError.value = ''
    Object.assign(form, {
      activity_type: value?.activity_type || 'Note',
      title: value?.title || '',
      description: value?.description || '',
      customer_id: value?.customer_id || '',
      deal_id: value?.deal_id || '',
      scheduled_date: toLocalInput(value?.scheduled_date),
    })
  },
  { immediate: true },
)

watch(
  () => form.customer_id,
  newCustomerId => {
    if (form.deal_id && !props.deals.some(deal => deal.id === form.deal_id && deal.customer_id === newCustomerId)) {
      form.deal_id = ''
    }
  },
)

function submit() {
  localError.value = ''
  const originalIso = props.activity?.scheduled_date ? new Date(props.activity.scheduled_date).toISOString() : null
  let scheduledIso = null
  if (form.scheduled_date) {
    const parsed = new Date(form.scheduled_date)
    scheduledIso = parsed.toISOString()
    if ((!props.editing || scheduledIso !== originalIso) && parsed.getTime() < Date.now() - 60000) {
      localError.value = t('invalidScheduledDate')
      return
    }
  }

  const payload = {
    activity_type: form.activity_type,
    title: form.title,
    description: form.description || null,
    customer_id: form.customer_id,
    deal_id: form.deal_id || null,
  }
  if (!props.editing || scheduledIso !== originalIso) {
    payload.scheduled_date = scheduledIso
  }
  emit('submit', payload)
}
</script>
