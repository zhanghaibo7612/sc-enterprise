import api from '@/api'
const state = { rules: [], checks: [] }
const mutations = { SET_RULES(s,v){s.rules=v}, SET_CHECKS(s,v){s.checks=v} }
const actions = {
  async loadRules({commit}){const r=await api.get('/compliance/rules');commit('SET_RULES',r);return r},
  async addRule({dispatch},d){await api.post('/compliance/rules',d);return dispatch('loadRules')},
  async toggleRule({dispatch},{id,enabled}){await api.put(`/compliance/rules/${id}`,{enabled});return dispatch('loadRules')},
  async deleteRule({dispatch},id){await api.delete(`/compliance/rules/${id}`);return dispatch('loadRules')},
  async loadChecks({commit}){const r=await api.get('/compliance/checks');commit('SET_CHECKS',r);return r},
  async runCheck({dispatch}){const r=await api.post('/compliance/check',{});await dispatch('loadChecks');return r}
}
export default { namespaced:true, state, mutations, actions }
