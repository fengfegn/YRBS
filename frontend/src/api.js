import axios from 'axios'
const client = axios.create({ baseURL: import.meta.env.VITE_API_BASE || 'http://127.0.0.1:5000/api', timeout: 15000 })
export const api = {
  overview: () => client.get('/overview').then(r => r.data),
  trend: (outcome, series) => client.get('/trends', { params: { outcome, series } }).then(r => r.data),
  associations: (topic, year) => client.get('/associations', { params: { topic, year } }).then(r => r.data),
  quality: () => client.get('/quality').then(r => r.data),
  forecast: basis => client.get('/forecast', { params: { basis } }).then(r => r.data),
  model: () => client.get('/model').then(r => r.data)
}
