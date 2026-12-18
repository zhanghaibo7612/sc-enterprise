<template>
  <div class="settings">
    <div class="page-head">
      <div><div class="title">系统参数</div><div class="desc">按分组修改参数，保存后即时生效，无需重启服务</div></div>
      <el-button icon="el-icon-refresh" :loading="loading" @click="reload">刷新</el-button>
    </div>

    <div v-if="!schema" class="loading"><i class="el-icon-loading"></i> 加载中…</div>

    <div v-for="g in groupList" :key="g.id" class="group-card">
      <div class="group-head">
        <div class="gicon" :class="'g-'+g.id"><i :class="iconFor(g.id)"></i></div>
        <div><div class="gname">{{ g.name }}</div><div class="gid">{{ g.id }}</div></div>
        <el-button size="mini" type="primary" :loading="saving===g.id"
                   :disabled="!dirty[g.id]" @click="save(g)">保存</el-button>
      </div>
      <div class="fields">
        <div class="field" v-for="f in fieldsOf(g.id)" :key="f.key">
          <div class="f-label">{{ f.label }}<span v-if="f.sensitive" class="sens">密</span></div>
          <div class="f-control">
            <el-select v-if="f.type==='select'" v-model="draft[g.id][f.key]" size="small" style="width:260px">
              <el-option v-for="o in f.options" :key="o" :label="o" :value="o" />
            </el-select>
            <el-switch v-else-if="f.type==='bool'" v-model="draft[g.id][f.key]"
                       active-color="#009e8e" @change="touch(g.id)" />
            <el-input-number v-else-if="f.type==='number'" v-model="draft[g.id][f.key]"
                             size="small" :controls="false" style="width:260px" @change="touch(g.id)" />
            <el-input v-else-if="f.type==='textarea'" type="textarea" v-model="draft[g.id][f.key]"
                      :rows="14" resize="vertical" class="ta" @input="touch(g.id)" />
            <el-input v-else v-model="draft[g.id][f.key]" size="small" style="width:360px"
                      :placeholder="f.sensitive ? (draft[g.id][f.key] ? '已配置，留空不修改' : '未配置') : ''"
                      @input="touch(g.id)" />
            <div v-if="f.hint" class="f-hint">{{ f.hint }}</div>
          </div>
        </div>
      </div>
    </div>

    <el-alert type="warning" :closable="false" class="tip"
              title="提示：修改 CAD 转换参数后，已缓存的模型需刷新（素材详情 → 重新生成）才会用新参数；修改 JWT 密钥后所有用户需重新登录。" />
  </div>
</template>

<script>
import { mapState, mapActions } from 'vuex'
export default {
  name: 'AdminSettings',
  data() { return { draft: {}, dirty: {}, saving: null } },
  computed: {
    ...mapState('admin', ['schema', 'values', 'groups', 'loading']),
    groupList() { return this.schema ? this.schema.groups : [] }
  },
  methods: {
    ...mapActions('admin', ['loadSchema', 'loadConfig', 'saveConfig']),
    iconFor(id) { return { search: 'el-icon-picture-outline', cad: 'el-icon-cpu', storage: 'el-icon-folder-opened', integration: 'el-icon-link' }[id] || 'el-icon-setting' },
    fieldsOf(gid) { const g = this.groupList.find(x => x.id === gid); return g ? g.fields : [] },
    touch(gid) { this.$set(this.dirty, gid, true) },
    async reload() {
      try {
        await this.loadSchema(); await this.loadConfig()
        this.draft = JSON.parse(JSON.stringify(this.values))
        this.dirty = {}
      } catch (e) { this.$message.error(e.message) }
    },
    async save(g) {
      // 脱敏占位符不回传，避免覆盖原密钥
      const values = {}
      this.fieldsOf(g.id).forEach(f => {
        const v = this.draft[g.id][f.key]
        if (f.sensitive && v === '******') return
        values[f.key] = v
      })
      this.saving = g.id
      try {
        await this.saveConfig({ group: g.id, values })
        this.dirty[g.id] = false
        this.$message.success(g.name + ' 已保存并即时生效')
      } catch (e) { this.$message.error(e.message) } finally { this.saving = null }
    }
  },
  created() { this.reload() }
}
</script>

<style scoped>
.settings{max-width:920px}
.page-head{display:flex;align-items:center;justify-content:space-between;margin-bottom:18px}
.title{font-size:19px;font-weight:700;color:#1d2433}.desc{font-size:12px;color:#8a90a0;margin-top:5px}
.loading{padding:40px;text-align:center;color:#8a90a0}
.group-card{background:#fff;border:1px solid #e8e9f1;border-radius:8px;margin-bottom:16px;overflow:hidden}
.group-head{display:flex;align-items:center;gap:11px;padding:14px 18px;background:#fafbfc;border-bottom:1px solid #eef0f4}
.group-head .el-button{margin-left:auto}
.gicon{width:34px;height:34px;border-radius:8px;display:flex;align-items:center;justify-content:center;color:#fff;font-size:16px}
.g-cad{background:#5b7fe0}.g-storage{background:#00a89c}.g-integration{background:#a05fd0}.g-search{background:#e08a2e}
.ta{width:100%;max-width:520px}
.ta ::v-deep .el-textarea__inner{font-family:Consolas,Menlo,monospace;font-size:12px;line-height:1.65;color:#2a3040}
.gname{font-size:14px;font-weight:600;color:#2a3040}.gid{font-size:10px;color:#a0a5b2;font-family:monospace;margin-top:2px}
.fields{padding:8px 18px 16px}
.field{display:flex;padding:12px 0;border-bottom:1px solid #f2f3f7}
.field:last-child{border-bottom:none}
.f-label{width:210px;flex-shrink:0;font-size:12.5px;color:#3a4152;padding-top:5px}
.sens{font-size:9px;color:#c08040;background:#fdf3e6;border-radius:3px;padding:1px 4px;margin-left:6px}
.f-control{flex:1}
.f-hint{font-size:11px;color:#9aa0ad;margin-top:6px;line-height:1.5}
.tip{margin-top:8px}
</style>
