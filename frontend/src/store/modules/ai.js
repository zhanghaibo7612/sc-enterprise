import api from '@/api'
const state = { tasks: [], models: [] }
const mutations = { SET_TASKS(s,v){s.tasks=v}, SET_MODELS(s,v){s.models=v} }
const actions = {
  async loadTasks({commit}){const r=await api.get('/ai/tasks');commit('SET_TASKS',r);return r},
  async generate({dispatch},d){await api.post('/ai/generate',d);return dispatch('loadTasks')},
  async deleteTask({dispatch},id){await api.delete(`/ai/tasks/${id}`);return dispatch('loadTasks')},
  async loadModels({commit}){const r=await api.get('/ai/models');commit('SET_MODELS',r);return r}
}
export default { namespaced:true, state, mutations, actions }
