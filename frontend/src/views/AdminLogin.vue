<template>
  <div class="admin-login">
    <div class="grid-bg"></div>
    <div class="wrap">
      <div class="head">
        <div class="shield"><svg viewBox="0 0 24 24" width="26" height="26"><path fill="none" stroke="currentColor" stroke-width="1.6" d="M12 2l8 3v6c0 5-3.4 9.2-8 11-4.6-1.8-8-6-8-11V5l8-3z"/><path fill="none" stroke="currentColor" stroke-width="1.6" d="M9 12l2 2 4-4"/></svg></div>
        <div class="head-txt"><div class="h1">系统管理后台</div><div class="h2">SHARE CREATORS · ADMIN CONSOLE</div></div>
      </div>
      <div class="card">
        <div class="card-title">管理员登录</div>
        <div class="card-sub">仅限管理员账号访问，登录将记录审计日志</div>
        <el-form @submit.native.prevent="doLogin">
          <div class="row">
            <svg viewBox="0 0 24 24" width="16" height="16"><circle cx="12" cy="8" r="3.2" fill="none" stroke="currentColor" stroke-width="1.7"/><path fill="none" stroke="currentColor" stroke-width="1.7" d="M5 20a7 7 0 0 1 14 0"/></svg>
            <el-input v-model="username" placeholder="管理员账号" />
          </div>
          <div class="row">
            <svg viewBox="0 0 24 24" width="16" height="16"><rect x="4" y="10" width="16" height="11" rx="2" fill="none" stroke="currentColor" stroke-width="1.7"/><path fill="none" stroke="currentColor" stroke-width="1.7" d="M8 10V7a4 4 0 0 1 8 0v3"/></svg>
            <el-input v-model="password" type="password" placeholder="密码" show-password @keyup.enter.native="doLogin" />
          </div>
          <el-button class="btn" type="primary" :loading="loading" @click="doLogin">进入管理后台</el-button>
        </el-form>
        <div class="hint">演示管理员 <b>admin</b> / <b>admin123</b> <button @click="username='admin';password='admin123'">填入</button></div>
        <router-link class="back" to="/login">← 返回普通用户登录</router-link>
      </div>
    </div>
  </div>
</template>

<script>
import { mapActions } from 'vuex'
export default {
  name: 'AdminLogin',
  data() { return { username: 'admin', password: 'admin123', loading: false } },
  methods: {
    ...mapActions('user', ['login']),
    async doLogin() {
      this.loading = true
      try {
        await this.login({ username: this.username, password: this.password })
        const profile = JSON.parse(localStorage.getItem('orange_user') || '{}')
        if (profile.role !== 'admin') {
          this.$store.commit('user/LOGOUT')
          throw new Error('该账号没有管理员权限')
        }
        this.$router.push('/admin/settings')
      } catch (e) {
        this.$message.error(e.message || '登录失败')
      } finally { this.loading = false }
    }
  }
}
</script>

<style scoped>
.admin-login{position:relative;width:100%;height:100%;overflow:hidden;display:flex;align-items:center;justify-content:center;background:radial-gradient(circle at 30% 20%,#1b2740 0%,#111827 45%,#0a0f1c 100%);font-family:Roboto,"PingFang SC",Arial,sans-serif}
.grid-bg{position:absolute;inset:0;background-image:linear-gradient(rgba(90,194,240,.05) 1px,transparent 1px),linear-gradient(90deg,rgba(90,194,240,.05) 1px,transparent 1px);background-size:36px 36px;mask-image:radial-gradient(circle at 50% 50%,#000 20%,transparent 75%)}
.wrap{position:relative;width:400px;z-index:1}
.head{display:flex;align-items:center;gap:14px;margin-bottom:22px;color:#e6edf7}
.shield{width:48px;height:48px;border-radius:10px;display:flex;align-items:center;justify-content:center;background:linear-gradient(135deg,#2b6cb0,#5ac2f0);color:#fff;box-shadow:0 6px 20px rgba(90,194,240,.25)}
.h1{font-size:20px;font-weight:700;letter-spacing:.5px}
.h2{font-size:10px;color:#7f93b0;letter-spacing:1.6px;margin-top:4px}
.card{background:rgba(23,32,51,.92);border:1px solid #2a3854;border-radius:10px;padding:28px 30px 24px;box-shadow:0 20px 60px rgba(0,0,0,.45)}
.card-title{font-size:16px;font-weight:600;color:#eef3fa;margin-bottom:6px}
.card-sub{font-size:11px;color:#6f829e;margin-bottom:22px}
.row{display:flex;align-items:center;gap:10px;height:42px;padding:0 13px;background:#121b2e;border:1px solid #26334d;border-radius:6px;margin-bottom:14px;color:#5f7597}
.row >>> .el-input__inner{background:transparent;border:none;color:#e6edf7}
.btn{width:100%;height:42px;margin-top:6px;font-size:13px;letter-spacing:.5px}
.hint{font-size:11px;color:#6f829e;margin-top:16px;text-align:center}
.hint b{color:#9fc4ea}
.hint button{background:none;border:none;color:#5ac2f0;cursor:pointer;font-size:11px;margin-left:6px}
.back{display:block;text-align:center;margin-top:18px;font-size:11px;color:#6f829e;text-decoration:none}
.back:hover{color:#5ac2f0}
</style>
