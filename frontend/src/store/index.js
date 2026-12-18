import Vue from 'vue'
import Vuex from 'vuex'
import user from './modules/user'
import asset from './modules/asset'
import ai from './modules/ai'
import compliance from './modules/compliance'
import admin from './modules/admin'

Vue.use(Vuex)

export default new Vuex.Store({
  modules: { user, asset, ai, compliance, admin },
  state: { appLoading: false },
  mutations: {
    SET_LOADING(state, v) { state.appLoading = v }
  }
})
