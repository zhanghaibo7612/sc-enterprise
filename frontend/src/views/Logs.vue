<template>
  <div>
    <div class="page-head"><div><h1>{{ $t('logs') }}</h1><p class="subtitle">团队操作审计记录</p></div><el-input v-model="search" prefix-icon="el-icon-search" size="small" style="width:220px" placeholder="搜索…"/></div>
    <el-card shadow="never"><el-table :data="filtered" size="small"><el-table-column label="操作人" prop="user_name" width="120"></el-table-column><el-table-column label="操作" prop="action" width="160"></el-table-column><el-table-column label="目标" prop="target"></el-table-column><el-table-column label="时间" prop="created_at" width="180"></el-table-column></el-table></el-card>
  </div>
</template>
<script>
import api from '@/api'
export default{name:'Logs',data(){return{logs:[],search:''}},
  computed:{filtered(){return this.logs.filter(l=>!this.search||((l.action||'')+(l.target||'')+(l.user_name||'')).includes(this.search))}},
  created(){api.get('/action-logs').then(r=>this.logs=r).catch(e=>this.$message.error(e.message))}}
</script>
<style scoped>
.page-head{display:flex;justify-content:space-between;align-items:flex-start;margin-bottom:16px}.page-head h1{margin:0;font-size:22px;font-weight:800}.subtitle{margin:5px 0 0;font-size:12px;color:#86909c}
</style>
