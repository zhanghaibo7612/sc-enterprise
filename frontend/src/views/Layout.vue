<template>
  <el-container class="shell">
    <el-aside width="200px" class="sidebar">
      <div class="side-brand">
        <div class="logo-bars"><i style="background:#00b2a8"></i><i style="background:#2fb8d8"></i><i style="background:#6b7fe0"></i><i style="background:#a05fd0"></i><i style="background:#e06aa8"></i></div>
        <div class="brand-text">SHARE<br/>CREATORS</div>
      </div>
      <el-menu :default-active="$route.path" router background-color="#1b1d28" text-color="#a9adbd" active-text-color="#5ac2f0" class="nav-menu">
        <div class="sec">工作空间</div>
        <el-menu-item v-if="isAdmin" index="/dashboard"><i class="el-icon-s-grid"></i><span>{{ $t('dashboard') }}</span></el-menu-item>
        <el-menu-item index="/assets"><i class="el-icon-folder-opened"></i><span>{{ $t('assets') }}</span></el-menu-item>
        <el-menu-item index="/aigc"><i class="el-icon-magic-stick"></i><span>{{ $t('aigc') }}</span></el-menu-item>
        <el-menu-item index="/compliance"><i class="el-icon-circle-check"></i><span>{{ $t('compliance') }}</span></el-menu-item>
        <template v-if="isAdmin">
          <div class="sec">管理</div>
          <el-menu-item index="/databoard"><i class="el-icon-data-line"></i><span>{{ $t('databoard') }}</span></el-menu-item>
          <el-menu-item index="/rights"><i class="el-icon-lock"></i><span>{{ $t('rights') }}</span></el-menu-item>
          <el-menu-item index="/metadata"><i class="el-icon-document"></i><span>{{ $t('metadata') }}</span></el-menu-item>
          <el-menu-item index="/members"><i class="el-icon-user"></i><span>{{ $t('members') }}</span></el-menu-item>
          <el-menu-item index="/logs"><i class="el-icon-tickets"></i><span>{{ $t('logs') }}</span></el-menu-item>
        </template>
      </el-menu>
      <div class="side-bottom">
        <div class="storage"><div class="storage-head"><span>存储空间</span><span>32%</span></div><div class="bar"><i></i></div><div class="storage-sub">3.2 GB / 10 GB</div></div>
        <div class="user-mini">
          <div class="avatar">{{ (profile?.displayName||'用').slice(0,1) }}</div>
          <div class="um-info"><div class="um-name">{{ profile?.displayName }}</div><div class="um-role">{{ profile?.role }}</div></div>
          <el-button type="text" icon="el-icon-switch-button" class="logout" @click="logout"></el-button>
        </div>
      </div>
    </el-aside>
    <el-container>
      <el-header class="topbar">
        <div class="crumb">Share Creators / <b>{{ $t($route.meta.title === '工作台' ? 'dashboard' : 'assets') }}</b> {{ $route.meta.title }}</div>
        <div class="top-actions">
          <el-button type="text" @click="switchLang">{{ $t('switchLang') }}</el-button>
          <el-button type="text" icon="el-icon-bell"></el-button>
          <div class="avatar small">{{ (profile?.displayName||'用').slice(0,1) }}</div>
          <span class="top-name">{{ profile?.displayName }}</span>
        </div>
      </el-header>
      <el-main class="content"><router-view /></el-main>
    </el-container>
  </el-container>
</template>

<script>
import { mapState } from 'vuex'
export default {
  name: 'Layout',
  computed: {
    ...mapState('user', ['profile']),
    isAdmin() { return !!(this.profile && this.profile.role === 'admin') }
  },
  methods: {
    logout() { this.$store.commit('user/LOGOUT'); this.$router.push('/login') },
    switchLang() {
      const next = this.$i18n.locale === 'zh' ? 'en' : 'zh'
      this.$i18n.locale = next; localStorage.setItem('orange_locale', next)
    }
  }
}
</script>

<style scoped>
.shell{height:100%}
.sidebar{background:#1b1d28;display:flex;flex-direction:column;overflow-y:auto}
.side-brand{display:flex;align-items:center;gap:9px;padding:18px 16px 18px}
.logo-bars{display:flex;align-items:flex-end;gap:2px;height:26px}.logo-bars i{display:block;width:4px;height:100%;border-radius:1px}
.logo-bars i:nth-child(3){height:60%}.logo-bars i:nth-child(5){height:70%}
.brand-text{font-size:12px;font-weight:800;line-height:1.05;color:#fff}
.nav-menu{flex:1;border-right:none}.nav-menu .el-menu-item{height:40px;line-height:40px;font-size:12.5px}
.sec{color:#6e7282;font-size:10px;padding:10px 20px 4px}
.side-bottom{padding:12px}
.storage{background:#242733;border-radius:5px;padding:11px;margin-bottom:10px}
.storage-head{display:flex;justify-content:space-between;font-size:11px;color:#b2b5c7}
.bar{height:4px;background:#363a49;border-radius:4px;margin:8px 0 6px;overflow:hidden}.bar i{display:block;height:100%;width:32%;background:#5ac2f0}
.storage-sub{font-size:10px;color:#6e7282}
.user-mini{display:flex;align-items:center;gap:8px;padding-top:8px;border-top:1px solid #2b2e39}
.avatar{width:30px;height:30px;border-radius:50%;background:#5ac2f0;color:#fff;display:flex;align-items:center;justify-content:center;font-size:12px;font-weight:700;flex-shrink:0}
.avatar.small{width:26px;height:26px;font-size:11px}
.um-info{flex:1;min-width:0}.um-name{font-size:11.5px;color:#fff;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.um-role{font-size:10px;color:#6e7282}
.logout{color:#8588a6}
.topbar{background:#fff;border-bottom:1px solid #e8e9f1;display:flex;align-items:center;justify-content:space-between;padding:0 22px;height:52px}
.crumb{font-size:12.5px;color:#86909c}.crumb b{color:#323642}
.top-actions{display:flex;align-items:center;gap:12px}
.top-name{font-size:12px;font-weight:600}
.content{background:#f4f5fa;padding:20px 22px}
</style>
