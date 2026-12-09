import api from '@/api'

const state = { assets: [], folders: [], schemas: [], shares: [], currentFolder: null }
const mutations = {
  SET_ASSETS(state, v) { state.assets = v },
  SET_FOLDERS(state, v) { state.folders = v },
  SET_SCHEMAS(state, v) { state.schemas = v },
  SET_SHARES(state, v) { state.shares = v },
  SET_FOLDER(state, v) { state.currentFolder = v }
}
const actions = {
  async loadAssets({ commit }, params = {}) { const r = await api.get('/asset-server/asset/list', { params }); commit('SET_ASSETS', r); return r },
  async loadFolders({ commit }) { const r = await api.get('/asset-server/folders'); commit('SET_FOLDERS', r); return r },
  async addFolder({ dispatch }, data) { await api.post('/asset-server/folders', data); return dispatch('loadFolders') },
  async upload({ dispatch }, { files, folderId }) {
    const fd = new FormData(); files.forEach(f => fd.append('files', f))
    return api.post(`/asset-server/asset/upload?folder_id=${folderId || 0}`, fd)
  },
  async updateAsset({ dispatch }, { id, data }) { await api.put(`/asset-server/asset/${id}`, data); return dispatch('loadAssets') },
  async deleteAsset({ dispatch }, id) { await api.delete(`/asset-server/asset/${id}`); return dispatch('loadAssets') },
  async loadSchemas({ commit }) { const r = await api.get('/asset-server/metadata/schemas'); commit('SET_SCHEMAS', r); return r },
  async addSchema({ dispatch }, data) { await api.post('/asset-server/metadata/schemas', data); return dispatch('loadSchemas') },
  async loadShares({ commit }) { const r = await api.get('/asset-server/shares'); commit('SET_SHARES', r); return r },
  async addShare({ dispatch }, data) { const r = await api.post('/asset-server/shares', data); await dispatch('loadShares'); return r }
}
export default { namespaced: true, state, mutations, actions }
