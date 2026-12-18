<template>
  <div class="adm-compliance">
    <div class="page-head">
      <div><div class="title">合规规则配置</div><div class="desc">管理内容检查规则。此处改动仅管理员可操作，普通用户界面只读</div></div>
      <el-button type="primary" size="small" icon="el-icon-plus" @click="showAdd=true">新增规则</el-button>
    </div>
    <el-card shadow="never">
      <el-table :data="rules" size="small" v-loading="loading">
        <el-table-column label="规则名称" prop="name" min-width="180"></el-table-column>
        <el-table-column label="分类" prop="category" width="140"></el-table-column>
        <el-table-column label="级别" width="100"><template slot-scope="s"><span class="sev" :class="'sev-'+s.row.severity">{{ sevText(s.row.severity) }}</span></template></el-table-column>
        <el-table-column label="关键词" prop="keywords" min-width="180"></el-table-column>
        <el-table-column label="启用" width="90"><template slot-scope="s"><el-switch :value="!!s.row.enabled" active-color="#009e8e" @change="toggle(s.row,$event)"/></template></el-table-column>
        <el-table-column label="操作" width="80"><template slot-scope="s"><el-button type="text" size="mini" @click="remove(s.row)">删除</el-button></template></el-table-column>
      </el-table>
      <div v-if="!rules.length && !loading" class="empty">暂无规则</div>
    </el-card>

    <el-dialog title="新增合规规则" :visible.sync="showAdd" width="460px">
      <el-form label-width="90px">
        <el-form-item label="规则名称"><el-input v-model="form.name"/></el-form-item>
        <el-form-item label="分类"><el-input v-model="form.category" placeholder="如：敏感内容 / 版权合规"/></el-form-item>
        <el-form-item label="级别"><el-select v-model="form.severity"><el-option label="高" value="high"/><el-option label="中" value="medium"/><el-option label="低" value="low"/></el-select></el-form-item>
        <el-form-item label="关键词"><el-input v-model="form.keywords" placeholder="逗号分隔"/></el-form-item>
        <el-form-item label="说明"><el-input v-model="form.description" type="textarea" :rows="2"/></el-form-item>
      </el-form>
      <span slot="footer"><el-button size="small" @click="showAdd=false">取消</el-button><el-button size="small" type="primary" @click="add">添加</el-button></span>
    </el-dialog>
  </div>
</template>

<script>
import { mapState, mapActions } from 'vuex'
export default {
  name: 'AdminCompliance',
  data() { return { loading: false, showAdd: false, form: { name:'', category:'敏感内容', severity:'high', keywords:'', description:'' } } },
  computed: { ...mapState('compliance', ['rules']) },
  created() { this.reload() },
  methods: {
    ...mapActions('compliance', ['loadRules', 'addRule', 'toggleRule', 'deleteRule']),
    async reload() { this.loading = true; try { await this.loadRules() } catch (e) { this.$message.error(e.message) } finally { this.loading = false } },
    sevText(s) { return { high:'高', medium:'中', low:'低' }[s] || s },
    toggle(r, v) { this.toggleRule({ id: r.id, enabled: v }).then(() => this.$message.success('已更新')).catch(e => this.$message.error(e.message)) },
    remove(r) { this.$confirm(`删除规则「${r.name}」？`).then(() => this.deleteRule(r.id)).then(() => this.$message.success('已删除')).catch(() => {}) },
    add() {
      if (!this.form.name) return this.$message.warning('请填写规则名称')
      this.addRule(this.form).then(() => { this.$message.success('已添加'); this.showAdd = false; this.form = { name:'', category:'敏感内容', severity:'high', keywords:'', description:'' } }).catch(e => this.$message.error(e.message))
    }
  }
}
</script>

<style scoped>
.adm-compliance{max-width:1080px}
.page-head{display:flex;align-items:center;justify-content:space-between;margin-bottom:18px}
.title{font-size:19px;font-weight:700;color:#1d2433}.desc{font-size:12px;color:#8a90a0;margin-top:5px}
.sev{font-size:11px;padding:2px 8px;border-radius:10px}.sev-high{background:#fde8e8;color:#c0392b}.sev-medium{background:#fdf3e6;color:#b9770e}.sev-low{background:#e8f4fd;color:#2471a3}
.empty{padding:30px;text-align:center;color:#9aa0ad;font-size:12px}
</style>
