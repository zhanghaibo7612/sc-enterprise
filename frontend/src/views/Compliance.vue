<template>
  <div>
    <div class="page-head">
      <div><h1>{{ $t('compliance') }}</h1><p class="subtitle">合规规则与内容检查引擎</p></div>
      <el-button type="primary" size="small" icon="el-icon-search" :loading="busy" @click="run">开始全量检查</el-button>
    </div>
    <el-row :gutter="16">
      <el-col :span="12">
        <el-card shadow="never">
          <div slot="header"><b>检查规则</b><span class="hint">{{ rules.length }} 条</span></div>
          <table class="tbl">
            <thead><tr><th style="text-align:left">规则</th><th>分类</th><th>级别</th><th>启用</th></tr></thead>
            <tbody>
              <tr v-for="r in rules" :key="r.id">
                <td>{{ r.name }}</td>
                <td>{{ r.category }}</td>
                <td><span class="sev" :class="'sev-'+r.severity">{{ severityText(r.severity) }}</span></td>
                <td><input type="checkbox" :checked="!!r.enabled" @change="toggle(r, $event.target.checked)"></td>
              </tr>
            </tbody>
          </table>
          <div v-if="!rules.length" class="empty">加载中或无数据</div>
        </el-card>
      </el-col>
      <el-col :span="12">
        <el-card shadow="never">
          <div slot="header"><b>检查结果</b><span class="hint">{{ warnings }} 项警告 / {{ checks.length }} 条</span></div>
          <div class="check-scroll">
            <table class="tbl">
              <thead><tr><th style="text-align:left">素材</th><th style="text-align:left">规则</th><th>结果</th></tr></thead>
              <tbody>
                <tr v-for="(c,i) in checks.slice(0,20)" :key="i">
                  <td>{{ c.asset_name }}</td>
                  <td>{{ c.rule_name }}</td>
                  <td><span class="res" :class="c.result==='warn'?'warn':'pass'">{{ c.result==='warn'?'警告':'通过' }}</span></td>
                </tr>
              </tbody>
            </table>
          </div>
          <div v-if="!checks.length" class="empty">点击「开始全量检查」生成结果</div>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>
<script>
import { mapState, mapActions } from 'vuex'
export default {
  name: 'Compliance',
  data() { return { busy: false, loading: true } },
  computed: {
    ...mapState('compliance', ['rules', 'checks']),
    warnings() { return (this.checks || []).filter(c => c.result === 'warn').length }
  },
  created() {
    Promise.all([this.loadRules(), this.loadChecks()])
      .catch(e => this.$message.error('加载失败：' + e.message))
      .finally(() => { this.loading = false })
  },
  methods: {
    ...mapActions('compliance', ['loadRules', 'loadChecks', 'runCheck', 'toggleRule']),
    severityText(s) { return { high: '高', medium: '中', low: '低' }[s] || s },
    toggle(r, v) { this.toggleRule({ id: r.id, enabled: v ? 1 : 0 }) },
    run() {
      this.busy = true
      this.runCheck().then(r => {
        this.$message.success(`检查 ${r.count} 项，命中 ${r.warnings} 项`)
        this.busy = false
      }).catch(e => { this.$message.error(e.message); this.busy = false })
    }
  }
}
</script>
<style scoped>
.page-head{display:flex;justify-content:space-between;align-items:flex-start;margin-bottom:16px}
.page-head h1{margin:0;font-size:22px;font-weight:800}
.subtitle{margin:5px 0 0;font-size:12px;color:#86909c}
.hint{float:right;font-size:11px;color:#86909c;font-weight:400}
.tbl{width:100%;border-collapse:collapse;font-size:12.5px}
.tbl th{background:#fafbfe;padding:9px 12px;color:#86909c;font-weight:600;font-size:11px;text-align:center;border-bottom:1px solid #e8e9f1}
.tbl td{padding:10px 12px;border-bottom:1px solid #f0f1f7;text-align:center}
.tbl tr:last-child td{border-bottom:none}
.tbl tr:hover td{background:#fafaff}
.sev,.res{display:inline-block;padding:2px 8px;border-radius:4px;font-size:10.5px;font-weight:700}
.sev-high{background:#fee2e2;color:#b91c1c}.sev-medium{background:#fef3c7;color:#b45309}.sev-low{background:#f1f5f9;color:#64748b}
.res-warn{background:#fef3c7;color:#b45309}.res-pass{background:#dcfce7;color:#15803d}
.check-scroll{max-height:380px;overflow:auto}
.empty{padding:30px;text-align:center;color:#a0a3ba;font-size:12px}
</style>
