import Vue from 'vue'
import VueI18n from 'vue-i18n'
Vue.use(VueI18n)

const messages = {
  zh: {
    dashboard: '工作台', assets: '素材库', aigc: 'AIGC 创作', compliance: '合规检查',
    databoard: '数据看板', rights: '权限与共享', metadata: '元数据管理', members: '成员管理',
    logs: '操作日志', welcome: '欢迎回来', login: '登录', username: '账号', password: '密码',
    switchLang: 'Switch to English', search: '搜索'
  },
  en: {
    dashboard: 'Dashboard', assets: 'Assets', aigc: 'AIGC Studio', compliance: 'Compliance',
    databoard: 'Analytics', rights: 'Permissions', metadata: 'Metadata', members: 'Members',
    logs: 'Activity Log', welcome: 'Welcome back', login: 'Sign in', username: 'Account', password: 'Password',
    switchLang: '切换中文', search: 'Search'
  }
}

export default new VueI18n({ locale: localStorage.getItem('orange_locale') || 'zh', messages })
