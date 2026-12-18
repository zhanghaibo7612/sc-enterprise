<template>
  <div class="login-page">
    <div class="bg">
      <svg viewBox="0 0 1080 560" preserveAspectRatio="xMidYMid slice">
        <defs>
          <linearGradient id="base" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#dbe3f5"/><stop offset="0.5" stop-color="#e8eef9"/><stop offset="1" stop-color="#f5ead9"/></linearGradient>
          <radialGradient id="sphere" cx="35%" cy="28%" r="75%"><stop offset="0" stop-color="#f6f1d8"/><stop offset="0.38" stop-color="#dcd6f0"/><stop offset="0.7" stop-color="#a9b8ec"/><stop offset="1" stop-color="#c3b0e8"/></radialGradient>
          <linearGradient id="wave2" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#e7d3f0"/><stop offset="0.5" stop-color="#b7a8ec"/><stop offset="1" stop-color="#8f7fe0"/></linearGradient>
          <linearGradient id="wave3" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#faf0dc"/><stop offset="1" stop-color="#e6c9a0"/></linearGradient>
          <filter id="blur"><feGaussianBlur stdDeviation="18"/></filter>
        </defs>
        <rect width="1080" height="560" fill="url(#base)"/>
        <path d="M480 560 Q680 400 1080 330 L1080 560 Z" fill="url(#wave3)" opacity="0.85"/>
        <path d="M620 560 Q760 300 1080 250 L1080 560 Z" fill="url(#wave2)" opacity="0.8"/>
        <path d="M700 560 Q840 360 1080 300" fill="none" stroke="#f4f6fd" stroke-width="46" opacity="0.5" filter="url(#blur)"/>
        <circle cx="640" cy="250" r="155" fill="url(#sphere)"/>
        <circle cx="640" cy="250" r="155" fill="none" stroke="#fff" stroke-width="1.5" opacity="0.5"/>
        <ellipse cx="600" cy="205" rx="55" ry="35" fill="#fff" opacity="0.18" transform="rotate(-25 600 205)"/>
        <circle cx="466" cy="140" r="20" fill="url(#sphere)"/>
      </svg>
    </div>

    <div class="login-card">
      <div class="card-top">
        <div class="brand">
          <div class="logo-bars"><i style="background:#00b2a8"></i><i style="background:#2fb8d8"></i><i style="background:#6b7fe0"></i><i style="background:#a05fd0"></i><i style="background:#e06aa8"></i></div>
          <div class="brand-text">SHARE<br/>CREATORS</div>
        </div>
        <button class="lang" @click="switchLang">{{ $t('switchLang') }}</button>
      </div>
      <div class="title">Share Creators</div>
      <div class="tabs">
        <button class="tab" @click="$message('演示环境仅提供登录')">注册</button><span class="sep">|</span>
        <button class="tab active">用户名密码登录</button><span class="sep">|</span>
        <button class="tab" @click="$message('请使用企业域账号登录')">域账号登录</button>
      </div>
      <el-form class="form" @submit.native.prevent="doLogin">
        <div class="input-row">
          <svg viewBox="0 0 24 24" width="15" height="15"><circle cx="12" cy="8" r="3.2" fill="none" stroke="currentColor" stroke-width="1.7"/><path fill="none" stroke="currentColor" stroke-width="1.7" d="M5 20a7 7 0 0 1 14 0"/></svg>
          <el-input v-model="username" :placeholder="$t('username')+'：手机号/邮箱'" />
        </div>
        <div class="input-row">
          <svg viewBox="0 0 24 24" width="15" height="15"><rect x="4" y="10" width="16" height="11" rx="2" fill="none" stroke="currentColor" stroke-width="1.7"/><path fill="none" stroke="currentColor" stroke-width="1.7" d="M8 10V7a4 4 0 0 1 8 0v3"/></svg>
          <el-input v-model="password" type="password" :placeholder="$t('password')" show-password @keyup.enter.native="doLogin" />
        </div>
        <div class="options">
          <el-checkbox v-model="remember" class="remember">保持登录状态</el-checkbox>
          <button class="forgot" @click="$message('演示环境无需找回')">忘记密码？</button>
        </div>
        <el-button class="login-btn" :loading="loading" @click="doLogin">{{ $t('login') }}</el-button>
        <div class="demo-hint">演示账号 <b>admin</b> / <b>admin123</b> <button @click="username='admin';password='admin123'">填入</button></div>
      </el-form>
      <div class="agreement">登录即同意 Share Creators 的 <a>隐私政策</a>和<a>服务条款</a></div>
    </div>
    <div class="corner-logo"><div class="logo-bars small"><i style="background:#00b2a8"></i><i style="background:#2fb8d8"></i><i style="background:#6b7fe0"></i><i style="background:#a05fd0"></i><i style="background:#e06aa8"></i></div><div>SHARE<br/>CREATORS</div></div>
  </div>
</template>

<script>
import { mapActions } from 'vuex'
export default {
  name: 'Login',
  data() { return { username: 'admin', password: 'admin123', remember: true, loading: false } },
  methods: {
    ...mapActions('user', ['login']),
    switchLang() {
      const next = this.$i18n.locale === 'zh' ? 'en' : 'zh'
      this.$i18n.locale = next
      localStorage.setItem('orange_locale', next)
    },
    async doLogin() {
      this.loading = true
      try {
        await this.login({ username: this.username, password: this.password })
        const role = (this.$store.state.user.profile || {}).role
        this.$router.push(role === 'admin' ? '/dashboard' : '/assets')
      } catch (e) { this.$message.error(e.message) } finally { this.loading = false }
    }
  }
}
</script>

<style scoped>
.login-page{position:relative;width:100%;height:100%;overflow:hidden;font-family:Roboto,"PingFang SC",Arial,sans-serif}
.bg{position:absolute;inset:0}.bg svg{width:100%;height:100%;display:block}
.login-card{position:absolute;left:13.5%;top:50%;transform:translateY(-50%);width:366px;padding:20px 24px 18px;border-radius:4px;background:#323642;box-shadow:0 12px 40px rgba(20,24,50,.18);color:#fff}
.card-top{display:flex;align-items:flex-start;justify-content:space-between;margin-bottom:24px}
.brand{display:flex;align-items:center;gap:8px}.logo-bars{display:flex;align-items:flex-end;gap:2px;height:28px}.logo-bars i{display:block;width:4px;border-radius:1px}
.brand-text{font-size:13px;font-weight:800;line-height:1.05;letter-spacing:.3px}
.lang{background:none;border:none;color:#d9dcea;font-size:10.5px;cursor:pointer;padding:2px 0}
.title{font-size:15px;font-weight:600;margin-bottom:16px;color:#f5f6fa}
.tabs{display:flex;align-items:center;gap:8px;margin-bottom:18px}
.tab{background:none;border:none;color:#86909c;font-size:11.5px;cursor:pointer;padding:0}
.tab.active{color:#10b3a3;font-weight:600}.sep{color:#4e5262;font-size:11px}
.form{display:flex;flex-direction:column}
.input-row{display:flex;align-items:center;gap:9px;height:38px;padding:0 12px;background:#272b36;border-radius:4px;margin-bottom:12px;color:#86909c}
.input-row>>>.el-input__inner{background:transparent;border:none;color:#fff;font-size:12px;height:36px}
.input-row>>>.el-input__inner::placeholder{color:#86909c}
.input-row>>>.el-input__clear,.input-row>>>.el-input__password{color:#86909c}
.options{display:flex;align-items:center;justify-content:space-between;margin:4px 0 16px}
.remember>>>.el-checkbox__label{color:#86909c;font-size:11px}
.forgot{background:none;border:none;color:#10b3a3;font-size:11px;cursor:pointer}
.login-btn{width:100%;height:36px;border:none;border-radius:4px;background:#009e8e;color:#fff;font-size:12.5px;font-weight:600;letter-spacing:1px}
.login-btn:hover{background:#00ad9b}
.demo-hint{font-size:10px;color:#6e7282;text-align:center;margin-top:12px}
.demo-hint b{color:#a9adbd}.demo-hint button{background:none;border:none;color:#10b3a3;font-size:10px;cursor:pointer}
.agreement{font-size:10px;color:#6e7282;margin-top:18px}.agreement a{color:#86909c;text-decoration:underline;cursor:pointer}
.corner-logo{position:absolute;right:22px;bottom:16px;display:flex;align-items:center;gap:6px;color:#5b5f7a;font-size:9px;font-weight:800;line-height:1.05}
.logo-bars.small{height:18px}.logo-bars.small i{width:3px;height:100%}
</style>
