import axios from 'axios'
import router from '@/router'

const http = axios.create({ baseURL: '/api', timeout: 30000 })
http.interceptors.request.use(cfg => {
  const token = localStorage.getItem('orange_token')
  if (token) cfg.headers.Authorization = `Bearer ${token}`
  return cfg
})
http.interceptors.response.use(
  res => res.data,
  err => {
    if (err.response?.status === 401) {
      localStorage.removeItem('orange_token'); localStorage.removeItem('orange_user')
      const inAdmin = router.currentRoute.path.startsWith('/admin')
      if (inAdmin) {
        if (router.currentRoute.path !== '/admin/login') router.push('/admin/login')
      } else if (router.currentRoute.path !== '/login') {
        router.push('/login')
      }
    }
    return Promise.reject(new Error(err.response?.data?.detail || '请求失败'))
  }
)
export default http
