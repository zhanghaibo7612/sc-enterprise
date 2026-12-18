<template>
  <el-container class="admin-shell">
    <el-aside width="210px" class="aside">
      <div class="brand">
        <div class="shield"><svg viewBox="0 0 24 24" width="18" height="18"><path fill="none" stroke="currentColor" stroke-width="1.8" d="M12 2l8 3v6c0 5-3.4 9.2-8 11-4.6-1.8-8-6-8-11V5l8-3z"/><path fill="none" stroke="currentColor" stroke-width="1.8" d="M9 12l2 2 4-4"/></svg></div>
        <div><div class="bt">管理后台</div><div class="bs">ADMIN CONSOLE</div></div>
      </div>
      <el-menu :default-active="$route.path" router background-color="#101827" text-color="#8fa3bd" active-text-color="#5ac2f0" class="menu">
        <div class="sec">系统</div>
        <el-menu-item index="/admin/settings"><i class="el-icon-setting"></i><span>系统参数</span></el-menu-item>
        <el-menu-item index="/admin/users"><i class="el-icon-user-solid"></i><span>用户与角色</span></el-menu-item>
        <div class="sec">内容与安全</div>
        <el-menu-item index="/admin/compliance"><i class="el-icon-circle-check"></i><span>合规规则</span></el-menu-item>
        <el-menu-item index="/admin/audit"><i class="el-icon-tickets"></i><span>操作审计</span></el-menu-item>
      </el-menu>
      <div class="bottom">
        <router-link to="/dashboard" class="back-link"><i class="el-icon-back"></i> 返回工作台</router-link>
        <div class="user">
          <div class="avatar">{{ (profile?.displayName||'管').slice(0,1) }}</div>
          <div class="uinfo"><div class="un">{{ profile?.displayName }}</div><div class="ur">管理员</div></div>
          <el-button type="text" icon="el-icon-switch-button" class="logout" @click="logout"></el-button>
        </div>
      </div>
    </el-aside>
    <el-container>
      <el-header class="header">
        <div class="crumb">管理后台 <span>/</span> <b>{{ $route.meta.title }}</b></div>
        <div class="tag"><i class="el-icon-lock"></i> 管理员模式</div>
      </el-header>
      <el-main class="main"><router-view /></el-main>
    </el-container>
  </el-container>
</template>

<script>
import { mapState } from 'vuex'
export default {
  name: 'AdminLayout',
  computed: { ...mapState('user', ['profile']) },
  methods: {
    logout() { this.$store.commit('user/LOGOUT'); this.$router.push('/admin/login') }
  }
}
</script>

<style scoped>
.admin-shell{height:100%}
.aside{background:#101827;display:flex;flex-direction:column;overflow-y:auto}
.brand{display:flex;align-items:center;gap:10px;padding:18px 16px;border-bottom:1px solid #1c2942}
.shield{width:34px;height:34px;border-radius:8px;display:flex;align-items:center;justify-content:center;background:linear-gradient(135deg,#2b6cb0,#5ac2f0);color:#fff}
.bt{font-size:13px;font-weight:700;color:#fff}.bs{font-size:8px;color:#63799a;letter-spacing:1px;margin-top:2px}
.menu{flex:1;border-right:none}.menu .el-menu-item{height:42px;line-height:42px;font-size:12.5px}
.sec{color:#52647f;font-size:10px;padding:12px 20px 4px}
.bottom{padding:12px 14px;border-top:1px solid #1c2942}
.back-link{display:block;font-size:11px;color:#7f93b0;text-decoration:none;padding:6px 8px 12px}
.back-link:hover{color:#5ac2f0}
.user{display:flex;align-items:center;gap:8px}
.avatar{width:30px;height:30px;border-radius:50%;background:#5ac2f0;color:#fff;display:flex;align-items:center;justify-content:center;font-size:12px;font-weight:700}
.uinfo{flex:1;min-width:0}.un{font-size:11.5px;color:#fff;font-weight:600}.ur{font-size:10px;color:#63799a}
.logout{color:#7f93b0}
.header{background:#fff;border-bottom:1px solid #e8e9f1;display:flex;align-items:center;justify-content:space-between;padding:0 22px;height:52px}
.crumb{font-size:12.5px;color:#86909c}.crumb b{color:#323642}.crumb span{margin:0 6px;color:#c0c4d0}
.tag{font-size:11px;color:#0a8f7f;background:#e6f7f4;border:1px solid #b8e8df;padding:5px 12px;border-radius:20px}
.main{background:#f4f5fa;padding:22px}
</style>
