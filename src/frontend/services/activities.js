import { apiRequest } from '../api'

export const activityService = {
  list: (params = {}) => {
    const query = new URLSearchParams({ skip: params.skip || 0, limit: params.limit || 21 })
    for (const [key, value] of Object.entries(params)) {
      if (key !== 'skip' && key !== 'limit' && value !== '' && value !== null && value !== undefined) query.set(key, value)
    }
    return apiRequest(`/activities/?${query.toString()}`)
  },
  get: id => apiRequest(`/activities/${id}`),
  create: data => apiRequest('/activities/', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data) }),
  update: (id, data) => apiRequest(`/activities/${id}`, { method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data) }),
  remove: id => apiRequest(`/activities/${id}`, { method: 'DELETE' }),
}
