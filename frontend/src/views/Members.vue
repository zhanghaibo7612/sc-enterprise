<template>
  <div>
    <div class="page-head"><div><h1>{{ $t('members') }}</h1><p class="subtitle">团队成员与角色管理</p></div><el-button v-if="isAdmin" type="primary" size="small" icon="el-icon-plus" @click="showAdd=true">添加成员</el-button></div>
    <el-card shadow="never" class="ldap-bar">
      <div class="ldap-info">
        <el-tag :type="ldap.enabled?'success':'info'" size="mini">{{ ldap.enabled?'域控已接入':'本地账号模式' }}</el-tag>
        <span v-if="ldap.enabled">{{ ldap.server }} · {{ ldap.counts.ldap_users }} 个域账号 · {{ ldap.counts.departments }} 个部门 · {{ ldap.counts.ad_groups }} 个组</span>
        <span v-else>管理员可在项目根目录 .env 中配置 LDAP_ENABLED 接入域控（未配置不影响本地登录）</span>
        <span class="sync-time" v-if="ldap.counts.last_sync">最近同步：{{ ldap.counts.last_sync }}</span>
      </div>
      <div class="ldap-ops" v-if="isAdmin">
        <el-button size="mini" :loading="testing" @click="testLdap" :disabled="!ldap.enabled">测试连接</el-button>
        <el-button size="mini" type="primary" plain :loading="syncing" @click="syncLdap" :disabled="!ldap.enabled">立即同步目录</el-button>
      </div>
    </el-card>
    <el-card shadow="never"><el-table :data="members" size="small"><el-table-column label="成员"><template slot-scope="s"><div class="who"><span class="av">{{ s.row.display_name.slice(0,1) }}</span><b>{{ s.row.display_name }}</b></div></template></el-table-column><el-table-column label="用户名" prop="username"></el-table-column><el-table-column label="来源" width="90"><template slot-scope="s"><el-tag :type="s.row.source==='ldap'?'warning':'info'" size="mini">{{ s.row.source==='ldap'?'域账号':'本地' }}</el-tag></template></el-table-column><el-table-column label="部门" prop="department" width="130"></el-table-column><el-table-column label="邮箱" prop="email"></el-table-column><el-table-column label="角色" width="110"><template slot-scope="s"><el-select v-if="isAdmin" :value="s.row.role" size="mini" @change="changeRole(s.row,$event)"><el-option label="管理员" value="admin"/><el-option label="编辑者" value="editor"/><el-option label="查看者" value="viewer"/></el-select><el-tag v-else size="mini">{{ {admin:'管理员',editor:'编辑者',viewer:'查看者'}[s.row.role] }}</el-tag></template></el-table-column><el-table-column label="状态" width="90"><template slot-scope="s"><el-tag :type="s.row.status==='active'?'success':'danger'" size="mini">{{ s.row.status==='active'?'正常':'禁用' }}</el-tag></template></el-table-column><el-table-column label="操作" width="140"><template slot-scope="s"><template v-if="isAdmin"><el-button type="text" size="mini" @click="toggle(s.row)">{{ s.row.status==='active'?'禁用':'启用' }}</el-button><el-button type="text" size="mini" @click="remove(s.row)">删除</el-button></template><span v-else>—</span></template></el-table-column></el-table></el-card>
    <el-dialog title="添加成员" :visible.sync="showAdd" width="440px"><el-form label-width="80px"><el-form-item label="姓名"><el-input v-model="form.displayName"/></el-form-item><el-form-item label="用户名"><el-input v-model="form.username"/></el-form-item><el-form-item label="邮箱"><el-input v-model="form.email"/></el-form-item><el-form-item label="角色"><el-select v-model="form.role"><el-option label="编辑者" value="editor"/><el-option label="查看者" value="viewer"/><el-option label="管理员" value="admin"/></el-select></el-form-item></el-form><span slot="footer"><el-button size="small" @click="showAdd=false">取消</el-button><el-button size="small" type="primary" @click="add">添加</el-button></span></el-dialog>
  </div>
</template>
<script>
import { mapState, mapActions } from 'vuex'
import api from '@/api'
export default{name:'Members',
  data(){return{showAdd:false,form:{displayName:'',username:'',email:'',role:'editor'},
    ldap:{enabled:false,server:'',counts:{}},testing:false,syncing:false}},
  computed:{...mapState('user',['members','profile']),isAdmin(){return this.profile?.role==='admin'}},
  created(){this.loadMembers().catch(e=>this.$message.error(e.message));this.loadLdapStatus()},
  methods:{...mapActions('user',['loadMembers','addMember','updateMember','deleteMember']),
    loadLdapStatus(){api.get('/ldap/status').then(r=>{this.ldap=r}).catch(()=>{})},
    testLdap(){this.testing=true;api.post('/ldap/test').then(r=>{this.$message[r.ok?'success':'warning'](r.msg||'测试完成')}).catch(e=>this.$message.error(e.message)).finally(()=>this.testing=false)},
    syncLdap(){this.syncing=true;api.post('/ldap/sync').then(r=>{this.$message.success(`同步完成：新增 ${r.users_new} / 更新 ${r.users_updated} / 部门 ${r.departments} / 组 ${r.groups}`);return this.loadMembers()}).then(()=>this.loadLdapStatus()).catch(e=>this.$message.error(e.message)).finally(()=>this.syncing=false)},
    changeRole(m,r){this.updateMember({id:m.id,data:{role:r}}).then(()=>this.$message.success('角色已更新'))},
    toggle(m){this.updateMember({id:m.id,data:{status:m.status==='active'?'disabled':'active'}}).then(()=>this.$message.success('状态已更新'))},
    remove(m){this.$confirm(`删除「${m.display_name}」？`).then(()=>this.deleteMember(m.id))},
    add(){if(!this.form.username||!this.form.displayName)return this.$message.warning('请填写姓名和用户名');this.addMember(this.form).then(()=>{this.$message.success('已添加');this.showAdd=false})}
  }}
</script>
<style scoped>
.page-head{display:flex;justify-content:space-between;align-items:flex-start;margin-bottom:16px}.page-head h1{margin:0;font-size:22px;font-weight:800}.subtitle{margin:5px 0 0;font-size:12px;color:#86909c}
.who{display:flex;align-items:center;gap:8px}.av{width:26px;height:26px;border-radius:50%;background:#5ac2f0;color:#fff;display:inline-flex;align-items:center;justify-content:center;font-size:11px}
.ldap-bar{margin-bottom:14px}.ldap-info{display:flex;align-items:center;gap:10px;font-size:12px;color:#606266;flex-wrap:wrap}.ldap-ops{display:flex;gap:8px;margin-top:10px}.sync-time{color:#909399}
</style>
