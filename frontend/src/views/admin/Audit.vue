<template>
  <div class="audit">
    <div class="page-head">
      <div><div class="title">操作审计</div><div class="desc">配置变更、角色调整等敏感操作记录</div></div>
      <el-button icon="el-icon-refresh" size="small" @click="reload">刷新</el-button>
    </div>
    <el-card shadow="never">
      <el-table :data="audit" size="small" v-loading="loading">
        <el-table-column label="时间" prop="created_at" width="170"></el-table-column>
        <el-table-column label="操作人" prop="user_name" width="140"></el-table-column>
        <el-table-column label="操作" prop="action" min-width="200"></el-table-column>
        <el-table-column label="对象" prop="target" min-width="200"></el-table-column>
      </el-table>
      <div v-if="!audit.length && !loading" class="empty">暂无审计记录</div>
    </el-card>
  </div>
</template>

<script>
import { mapState, mapActions } from 'vuex'
export default {
  name: 'AdminAudit',
  data() { return { loading: false } },
  computed: { ...mapState('admin', ['audit']) },
  created() { this.reload() },
  methods: {
    ...mapActions('admin', ['loadAudit']),
    async reload() { this.loading = true; try { await this.loadAudit(200) } catch (e) { this.$message.error(e.message) } finally { this.loading = false } }
  }
}
</script>

<style scoped>
.audit{max-width:1080px}
.page-head{display:flex;align-items:center;justify-content:space-between;margin-bottom:18px}
.title{font-size:19px;font-weight:700;color:#1d2433}.desc{font-size:12px;color:#8a90a0;margin-top:5px}
.empty{padding:30px;text-align:center;color:#9aa0ad;font-size:12px}
</style>
