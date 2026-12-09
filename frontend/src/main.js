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

router.beforeEach((to, from, next) => {
  NProgress.start()
  const token = localStorage.getItem('orange_token')
  if (to.path !== '/login' && !token) return next('/login')
  if (to.path === '/login' && token) return next('/dashboard')
  next()
})
router.afterEach(() => NProgress.done())

new Vue({ router, store, i18n, render: h => h(App) }).$mount('#app')
