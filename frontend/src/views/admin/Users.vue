<template>
  <div class="users">
    <div class="page-head">
      <div><div class="title">用户与角色</div><div class="desc">管理成员账号、角色分配与域账号同步</div></div>
      <el-button type="primary" size="small" icon="el-icon-plus" @click="showAdd=true">添加成员</el-button>
    </div>

    <el-card shadow="never" class="ldap-bar">
      <div class="ldap-info">
        <el-tag :type="ldap.enabled?'success':'info'" size="mini">{{ ldap.enabled?'域控已接入':'本地账号模式' }}</el-tag>
        <span v-if="ldap.enabled">{{ ldap.server }} · {{ ldap.counts.ldap_users }} 个域账号 · {{ ldap.counts.departments }} 个部门 · {{ ldap.counts.ad_groups }} 个组</span>
        <span v-else>在「系统参数 → 集成配置」中启用 LDAP 后可接入域控</span>
        <span class="sync-time" v-if="ldap.counts.last_sync">最近同步：{{ ldap.counts.last_sync }}</span>
      </div>
      <div class="ldap-ops">
        <el-button size="mini" :loading="testing" @click="testLdap" :disabled="!ldap.enabled">测试连接</el-button>
        <el-button size="mini" type="primary" plain :loading="syncing" @click="syncLdap" :disabled="!ldap.enabled">立即同步目录</el-button>
      </div>
    </el-card>

    <el-card shadow="never">
      <el-table :data="members" size="small" v-loading="loading">
        <el-table-column label="成员" min-width="160">
          <template slot-scope="s"><div class="who"><span class="av">{{ (s.row.display_name||'?').slice(0,1) }}</span><b>{{ s.row.display_name }}</b></div></template>
        </el-table-column>
        <el-table-column label="用户名" prop="username" width="130"></el-table-column>
        <el-table-column label="来源" width="90"><template slot-scope="s"><el-tag :type="s.row.source==='ldap'?'warning':'info'" size="mini">{{ s.row.source==='ldap'?'域账号':'本地' }}</el-tag></template></el-table-column>
        <el-table-column label="邮箱" prop="email" min-width="180"></el-table-column>
        <el-table-column label="角色" width="120"><template slot-scope="s"><el-select :value="s.row.role" size="mini" @change="changeRole(s.row,$event)"><el-option label="管理员" value="admin"/><el-option label="编辑者" value="editor"/><el-option label="查看者" value="viewer"/></el-select></template></el-table-column>
        <el-table-column label="状态" width="90"><template slot-scope="s"><el-tag :type="s.row.status==='active'?'success':'danger'" size="mini">{{ s.row.status==='active'?'正常':'禁用' }}</el-tag></template></el-table-column>
        <el-table-column label="操作" width="210"><template slot-scope="s"><el-button type="text" size="mini" @click="toggle(s.row)">{{ s.row.status==='active'?'禁用':'启用' }}</el-button><el-button type="text" size="mini" :disabled="(s.row.source||'local')!=='local'" :title="(s.row.source||'local')==='local'?'重置本地账户密码':'域账号密码由域控管理'" @click="openPwd(s.row)">改密码</el-button><el-button type="text" size="mini" @click="remove(s.row)">删除</el-button></template></el-table-column>
      </el-table>
    </el-card>

    <el-dialog title="添加成员" :visible.sync="showAdd" width="440px">
      <el-form label-width="80px">
        <el-form-item label="姓名"><el-input v-model="form.displayName"/></el-form-item>
        <el-form-item label="用户名"><el-input v-model="form.username"/></el-form-item>
        <el-form-item label="邮箱"><el-input v-model="form.email"/></el-form-item>
        <el-form-item label="初始密码"><el-input v-model="form.password" placeholder="留空默认 123456"/></el-form-item>
        <el-form-item label="角色"><el-select v-model="form.role"><el-option label="编辑者" value="editor"/><el-option label="查看者" value="viewer"/><el-option label="管理员" value="admin"/></el-select></el-form-item>
      </el-form>
      <span slot="footer"><el-button size="small" @click="showAdd=false">取消</el-button><el-button size="small" type="primary" @click="add">添加</el-button></span>
    </el-dialog>

    <el-dialog title="重置本地账户密码" :visible.sync="showPwd" width="420px">
      <el-form label-width="88px" @submit.native.prevent>
        <el-form-item label="账户"><b>{{ pwdForm.displayName }}</b>（{{ pwdForm.username }}）</el-form-item>
        <el-form-item label="新密码"><el-input v-model="pwdForm.password" type="password" show-password placeholder="至少 6 位" autocomplete="new-password"/></el-form-item>
        <el-form-item label="确认密码"><el-input v-model="pwdForm.confirm" type="password" show-password placeholder="再次输入新密码" autocomplete="new-password" @keyup.enter.native="submitPwd"/></el-form-item>
      </el-form>
      <span slot="footer"><el-button size="small" @click="showPwd=false">取消</el-button><el-button size="small" type="primary" :loading="pwdSaving" @click="submitPwd">保存新密码</el-button></span>
    </el-dialog>
  </div>
</template>

<script>
import { mapState, mapActions } from 'vuex'
import api from '@/api'
export default {
  name: 'AdminUsers',
  data() { return {
    showAdd: false, loading: false,
    form: { displayName: '', username: '', email: '', password: '', role: 'editor' },
    showPwd: false, pwdSaving: false,
    pwdForm: { id: null, username: '', displayName: '', password: '', confirm: '' },
    ldap: { enabled: false, server: '', counts: {} }, testing: false, syncing: false
  } },
  computed: { ...mapState('user', ['members']) },
  created() { this.reload(); this.loadLdapStatus() },
  methods: {
    ...mapActions('user', ['loadMembers', 'addMember', 'updateMember', 'deleteMember', 'resetPassword']),
    async reload() {
      this.loading = true
      try { await this.loadMembers() } catch (e) { this.$message.error(e.message) } finally { this.loading = false }
    },
    loadLdapStatus() { api.get('/ldap/status').then(r => { this.ldap = r }).catch(() => {}) },
    testLdap() { this.testing = true; api.post('/ldap/test').then(r => this.$message[r.ok?'success':'warning'](r.msg||'测试完成')).catch(e => this.$message.error(e.message)).finally(() => this.testing = false) },
    syncLdap() { this.syncing = true; api.post('/ldap/sync').then(r => { this.$message.success(`同步完成：新增 ${r.users_new} / 更新 ${r.users_updated}`); return this.reload() }).then(() => this.loadLdapStatus()).catch(e => this.$message.error(e.message)).finally(() => this.syncing = false) },
    changeRole(m, r) { this.updateMember({ id: m.id, data: { role: r } }).then(() => this.$message.success('角色已更新')).catch(e => this.$message.error(e.message)) },
    toggle(m) { this.updateMember({ id: m.id, data: { status: m.status==='active'?'disabled':'active' } }).then(() => this.$message.success('状态已更新')).catch(e => this.$message.error(e.message)) },
    remove(m) { this.$confirm(`删除「${m.display_name}」？`).then(() => this.deleteMember(m.id)).then(() => this.$message.success('已删除')).catch(() => {}) },
    openPwd(m) {
      if ((m.source || 'local') !== 'local') return this.$message.warning('域账号密码由域控管理，不能在本地修改')
      this.pwdForm = { id: m.id, username: m.username, displayName: m.display_name, password: '', confirm: '' }
      this.showPwd = true
    },
    submitPwd() {
      const f = this.pwdForm
      if (!f.password || f.password.length < 6) return this.$message.warning('密码长度至少 6 位')
      if (f.password !== f.confirm) return this.$message.warning('两次输入的密码不一致')
      this.pwdSaving = true
      this.resetPassword({ id: f.id, password: f.password })
        .then(() => { this.$message.success(`已更新「${f.displayName}」的登录密码`); this.showPwd = false })
        .catch(e => this.$message.error(e.message))
        .finally(() => { this.pwdSaving = false })
    },
    add() {
      if (!this.form.username || !this.form.displayName) return this.$message.warning('请填写姓名和用户名')
      this.addMember(this.form).then(() => { this.$message.success('已添加'); this.showAdd = false; this.form = { displayName:'',username:'',email:'',password:'',role:'editor' } }).catch(e => this.$message.error(e.message))
    }
  }
}
</script>

<style scoped>
.users{max-width:1080px}
.page-head{display:flex;align-items:center;justify-content:space-between;margin-bottom:18px}
.title{font-size:19px;font-weight:700;color:#1d2433}.desc{font-size:12px;color:#8a90a0;margin-top:5px}
.ldap-bar{margin-bottom:14px}
.ldap-info{display:flex;align-items:center;gap:10px;font-size:12px;color:#606266;flex-wrap:wrap}
.ldap-ops{display:flex;gap:8px;margin-top:10px}.sync-time{color:#909399}
.who{display:flex;align-items:center;gap:8px}.av{width:26px;height:26px;border-radius:50%;background:#5ac2f0;color:#fff;display:inline-flex;align-items:center;justify-content:center;font-size:11px}
</style>
