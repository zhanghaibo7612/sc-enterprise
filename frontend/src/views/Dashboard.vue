<template>
  <div>
    <div class="page-head"><div><h1>{{ $t('dashboard') }}</h1><p class="subtitle">早上好，{{ profile?.displayName }} · 架构：Vue 2 + 微服务 + 对象存储</p></div><el-button type="primary" size="small" @click="$router.push('/assets')">进入素材库 →</el-button></div>
    <el-row :gutter="16" class="stats">
      <el-col :span="6" v-for="s in cards" :key="s.label"><el-card shadow="never"><div class="stat"><div class="ic" :style="{background:s.bg}"><i :class="s.icon"></i></div><div><div class="num">{{ s.value }}</div><div class="lb">{{ s.label }}</div></div></div></el-card></el-col>
    </el-row>
    <el-row :gutter="16">
      <el-col :span="16"><el-card shadow="never" header="最近动态"><el-timeline><el-timeline-item v-for="(l,i) in logs.slice(0,8)" :key="i" :timestamp="l.created_at" placement="top"><b>{{ l.user_name }}</b> {{ l.action }} <span class="hl">{{ l.target }}</span></el-timeline-item></el-timeline></el-card></el-col>
      <el-col :span="8"><el-card shadow="never" header="架构说明"><div class="arch"><p><b>前端</b> Vue 2.7 · webpack · Vuex · Element UI · vue-i18n</p><p><b>网关</b> Gateway :8200 统一转发</p><p><b>微服务</b> user :8102 / asset :8101 / ai :8103 / compliance :8104</p><p><b>存储</b> <code>{{ backend }}</code> + 预签名 URL</p></div></el-card></el-col>
    </el-row>
  </div>
</template>
<script>
import { mapState } from 'vuex'
import api from '@/api'
export default {
  name:'Dashboard',
  data(){return{logs:[],backend:'local',cards:[]}},
  computed:{...mapState('user',['profile'])},
  created(){
    Promise.all([api.get('/action-logs'),api.get('/asset-server/health').catch(()=>({storage:'local'}))]).then(([l,h])=>{
      this.logs=l;this.backend=h.storage||'local'
      this.cards=[{label:'素材总数',value:8,icon:'el-icon-picture',bg:'#eef0fb'},{label:'成员',value:4,icon:'el-icon-user',bg:'#e0f2fe'},{label:'合规规则',value:5,icon:'el-icon-circle-check',bg:'#fef3c7'},{label:'AIGC 任务',value:3,render:'el-icon-magic-stick',bg:'#f3e8ff'}]
    }).catch(e=>this.$message.error(e.message))
  }
}
</script>
<style scoped>
.page-head{display:flex;justify-content:space-between;align-items:flex-start;margin-bottom:16px}
.page-head h1{margin:0;font-size:22px;font-weight:800}.subtitle{margin:5px 0 0;font-size:12px;color:#86909c}
.stats{margin-bottom:16px}.stat{display:flex;align-items:center;gap:13px}.ic{width:44px;height:44px;border-radius:10px;display:flex;align-items:center;justify-content:center;font-size:20px;color:#2f8fe0}
.num{font-size:22px;font-weight:800;line-height:1}.lb{font-size:11.5px;color:#86909c;margin-top:5px}
.hl{color:#2f8fe0}.arch p{font-size:12px;line-height:1.8;color:#4e5262;margin:0 0 8px}.arch b{color:#323642}.arch code{background:#eef0fb;color:#2f8fe0;padding:2px 6px;border-radius:4px}
</style>
