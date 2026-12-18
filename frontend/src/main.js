import Vue from 'vue'
import App from './App.vue'
import router from './router'
import store from './store'
import i18n from './i18n'
import ElementUI from 'element-ui'
import 'element-ui/lib/theme-chalk/index.css'
import NProgress from 'nprogress'
import 'nprogress/nprogress.css'
import './styles.css'

Vue.use(ElementUI, { size: 'small' })
Vue.config.productionTip = false

function role() {
  try { return (JSON.parse(localStorage.getItem('orange_user') || '{}') || {}).role || '' } catch (e) { return '' }
}

router.beforeEach((to, from, next) => {
  NProgress.start()
  const token = localStorage.getItem('orange_token')
  const meta = to.meta || {}
  const isAdminArea = meta.admin === true || (to.path || '').startsWith('/admin')
  const isAdminLogin = to.path === '/admin/login'

  if (isAdminLogin) {
    // 管理后台登录页：已登录且是 admin 直接进后台，否则允许进入（可重新登录）
    if (token && role() === 'admin') return next('/admin/settings')
    return next()
  }

  if (!token) {
    // 已在对应登录页则放行，避免重定向到自身导致死循环
    const loginPath = isAdminArea ? '/admin/login' : '/login'
    return next(to.path === loginPath ? undefined : loginPath)
  }

  if (isAdminArea) {
    // 管理后台：必须是 admin 角色
    if (role() !== 'admin') {
      return next('/assets')
    }
    return next()
  }

  // 工作台仅管理员可见：普通用户一律落到素材库
  if (to.path === '/dashboard' && role() !== 'admin') return next('/assets')

  // 普通用户界面：/login 已登录则跳各自首页（管理员→工作台，其他→素材库）
  if (to.path === '/login') return next(role() === 'admin' ? '/dashboard' : '/assets')
  next()
})
router.afterEach(() => NProgress.done())

new Vue({ router, store, i18n, render: h => h(App) }).$mount('#app')
