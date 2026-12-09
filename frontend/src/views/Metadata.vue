<template>
  <div>
    <div class="page-head"><div><h1>{{ $t('metadata') }}</h1><p class="subtitle">自定义素材元数据字段（Schema）</p></div></div>
    <el-card shadow="never"><el-table :data="schemas" size="small"><el-table-column label="字段名称" prop="name"></el-table-column><el-table-column label="标识" prop="field_key"></el-table-column><el-table-column label="类型" prop="field_type" width="100"></el-table-column><el-table-column label="必填" width="80"><template slot-scope="s"><el-tag :type="s.row.required?'danger':'info'" size="mini">{{ s.row.required?'是':'否' }}</el-tag></template></el-table-column><el-table-column label="选项" prop="options"></el-table-column></el-table></el-card>
  </div>
</template>
<script>
import { mapState, mapActions } from 'vuex'
export default{name:'Metadata',computed:{...mapState('asset',['schemas'])},created(){this.loadSchemas().catch(e=>this.$message.error(e.message))},methods:{...mapActions('asset',['loadSchemas'])}}
</script>
<style scoped>
.page-head{margin-bottom:16px}.page-head h1{margin:0;font-size:22px;font-weight:800}.subtitle{margin:5px 0 0;font-size:12px;color:#86909c}
</style>
