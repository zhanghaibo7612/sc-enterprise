import api from '@/api'

const state = {
  schema: null,        // 配置字段元数据
  values: {},          // 当前配置值（敏感字段已脱敏）
  groups: {},          // 分组名称
  audit: [],
  loading: false
}
const mutations = {
  SET_SCHEMA(state, s) { state.schema = s },
  SET_VALUES(state, v) { state.values = v },
  SET_GROUPS(state, g) { state.groups = g },
  SET_AUDIT(state, a) { state.audit = a },
  SET_LOADING(state, v) { state.loading = v }
}
const actions = {
  async loadSchema({ commit }) {
    const s = await api.get('/admin/config/schema')
    commit('SET_SCHEMA', s)
    return s
  },
  async loadConfig({ commit }) {
    const r = await api.get('/admin/config')
    commit('SET_VALUES', r.values); commit('SET_GROUPS', r.groups)
    return r
  },
  async saveConfig({ commit }, { group, values }) {
    commit('SET_LOADING', true)
    try {
      const r = await api.put('/admin/config', { group, values })
      commit('SET_VALUES', { ...state.values, [group]: r.values })
      return r
    } finally { commit('SET_LOADING', false) }
  },
  async loadAudit({ commit }, limit = 100) {
    const r = await api.get('/admin/config/audit', { params: { limit } })
    commit('SET_AUDIT', r); return r
  }
}
export default { namespaced: true, state, mutations, actions }
