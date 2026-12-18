import api from '@/api'

const state = { token: localStorage.getItem('orange_token') || '', profile: JSON.parse(localStorage.getItem('orange_user') || 'null'), members: [] }
const mutations = {
  SET_TOKEN(state, t) { state.token = t; localStorage.setItem('orange_token', t) },
  SET_PROFILE(state, p) { state.profile = p; localStorage.setItem('orange_user', JSON.stringify(p)) },
  SET_MEMBERS(state, m) { state.members = m },
  LOGOUT(state) { state.token = ''; state.profile = null; localStorage.removeItem('orange_token'); localStorage.removeItem('orange_user') }
}
const actions = {
  async login({ commit }, data) {
    const res = await api.post('/auth/login', data)
    commit('SET_TOKEN', res.token); commit('SET_PROFILE', res.user); return res
  },
  async loadMembers({ commit }) { const r = await api.get('/users'); commit('SET_MEMBERS', r); return r },
  async addMember({ dispatch }, data) { await api.post('/users', data); return dispatch('loadMembers') },
  async updateMember({ dispatch }, { id, data }) { await api.put(`/users/${id}`, data); return dispatch('loadMembers') },
  async resetPassword({ dispatch }, { id, password }) { await api.put(`/users/${id}/password`, { password }); return dispatch('loadMembers') },
  async deleteMember({ dispatch }, id) { await api.delete(`/users/${id}`); return dispatch('loadMembers') }
}
export default { namespaced: true, state, mutations, actions }
