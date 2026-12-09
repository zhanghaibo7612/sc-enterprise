<template>
  <div>
    <div class="page-head"><div><h1>{{ $t('rights') }}</h1><p class="subtitle">角色权限与外部分享</p></div></div>
    <el-tabs v-model="tab">
      <el-tab-pane label="角色权限矩阵" name="roles"><el-card shadow="never"><el-table :data="perms" size="small"><el-table-column label="权限" prop="name"></el-table-column><el-table-column label="管理员" width="100"><template slot-scope="s"><span :class="s.row.admin?'yes':'no'">{{ s.row.admin?'✓':'—' }}</span></template></el-table-column><el-table-column label="编辑者" width="100"><template slot-scope="s"><span :class="s.row.editor?'yes':'no'">{{ s.row.editor?'✓':'—' }}</span></template></el-table-column><el-table-column label="查看者" width="100"><template slot-scope="s"><span :class="s.row.viewer?'yes':'no'">{{ s.row.viewer?'✓':'—' }}</span></template></el-table-column></el-table></el-card></el-tab-pane>
      <el-tab-pane label="分享链接" name="shares"><el-card shadow="never" header="外部分享"><el-table :data="shares" size="small"><el-table-column label="分享码" prop="code"></el-table-column><el-table-column label="素材" prop="asset_name"></el-table-column><el-table-column label="权限" prop="permission"></el-table-column><el-table-column label="访问量" prop="views"></el-table-column><el-table-column label="状态" prop="status"></el-table-column></el-table></el-card></el-tab-pane>
    </el-tabs>
  </div>
</template>
<script>
import { mapState, mapActions } from 'vuex'
export default{name:'Rights',data(){return{tab:'roles',perms:[
  {name:'上传素材',admin:true,editor:true,viewer:false},{name:'编辑素材',admin:true,editor:true,viewer:false},
  {name:'删除素材',admin:true,editor:false,viewer:false},{name:'管理成员',admin:true,editor:false,viewer:false},
  {name:'查看素材',admin:true,editor:true,viewer:true},{name:'下载素材',admin:true,editor:true,viewer:true}]}},
  computed:{...mapState('asset',['shares'])},
  created(){this.loadShares().catch(e=>this.$message.error(e.message))},
  methods:{...mapActions('asset',['loadShares'])}}
</script>
<style scoped>
.page-head{margin-bottom:16px}.page-head h1{margin:0;font-size:22px;font-weight:800}.subtitle{margin:5px 0 0;font-size:12px;color:#86909c}
.yes{color:#16a34a;font-weight:800}.no{color:#c8ccdb}
</style>
