<template>
  <div>
    <div class="page-head"><div><h1>{{ $t('members') }}</h1><p class="subtitle">团队成员与角色管理</p></div><el-button type="primary" size="small" icon="el-icon-plus" @click="showAdd=true">添加成员</el-button></div>
    <el-card shadow="never"><el-table :data="members" size="small"><el-table-column label="成员"><template slot-scope="s"><div class="who"><span class="av">{{ s.row.display_name.slice(0,1) }}</span><b>{{ s.row.display_name }}</b></div></template></el-table-column><el-table-column label="用户名" prop="username"></el-table-column><el-table-column label="邮箱" prop="email"></el-table-column><el-table-column label="角色" width="110"><template slot-scope="s"><el-select :value="s.row.role" size="mini" @change="changeRole(s.row,$event)"><el-option label="管理员" value="admin"/><el-option label="编辑者" value="editor"/><el-option label="查看者" value="viewer"/></el-select></template></el-table-column><el-table-column label="状态" width="90"><template slot-scope="s"><el-tag :type="s.row.status==='active'?'success':'danger'" size="mini">{{ s.row.status==='active'?'正常':'禁用' }}</el-tag></template></el-table-column><el-table-column label="操作" width="140"><template slot-scope="s"><el-button type="text" size="mini" @click="toggle(s.row)">{{ s.row.status==='active'?'禁用':'启用' }}</el-button><el-button type="text" size="mini" @click="remove(s.row)">删除</el-button></template></el-table-column></el-table></el-card>
    <el-dialog title="添加成员" :visible.sync="showAdd" width="440px"><el-form label-width="80px"><el-form-item label="姓名"><el-input v-model="form.displayName"/></el-form-item><el-form-item label="用户名"><el-input v-model="form.username"/></el-form-item><el-form-item label="邮箱"><el-input v-model="form.email"/></el-form-item><el-form-item label="角色"><el-select v-model="form.role"><el-option label="编辑者" value="editor"/><el-option label="查看者" value="viewer"/><el-option label="管理员" value="admin"/></el-select></el-form-item></el-form><span slot="footer"><el-button size="small" @click="showAdd=false">取消</el-button><el-button size="small" type="primary" @click="add">添加</el-button></span></el-dialog>
  </div>
</template>
<script>
import { mapState, mapActions } from 'vuex'
export default{name:'Members',data(){return{showAdd:false,form:{displayName:'',username:'',email:'',role:'editor'}}},
  computed:{...mapState('user',['members'])},
  created(){this.loadMembers().catch(e=>this.$message.error(e.message))},
  methods:{...mapActions('user',['loadMembers','addMember','updateMember','deleteMember']),
    changeRole(m,r){this.updateMember({id:m.id,data:{role:r}}).then(()=>this.$message.success('角色已更新'))},
    toggle(m){this.updateMember({id:m.id,data:{status:m.status==='active'?'disabled':'active'}}).then(()=>this.$message.success('状态已更新'))},
    remove(m){this.$confirm(`删除「${m.display_name}」？`).then(()=>this.deleteMember(m.id))},
    add(){if(!this.form.username||!this.form.displayName)return this.$message.warning('请填写姓名和用户名');this.addMember(this.form).then(()=>{this.$message.success('已添加');this.showAdd=false})}
  }}
</script>
<style scoped>
.page-head{display:flex;justify-content:space-between;align-items:flex-start;margin-bottom:16px}.page-head h1{margin:0;font-size:22px;font-weight:800}.subtitle{margin:5px 0 0;font-size:12px;color:#86909c}
.who{display:flex;align-items:center;gap:8px}.av{width:26px;height:26px;border-radius:50%;background:#5ac2f0;color:#fff;display:inline-flex;align-items:center;justify-content:center;font-size:11px}
</style>
