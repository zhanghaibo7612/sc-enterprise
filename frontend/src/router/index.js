import Vue from 'vue'
import Router from 'vue-router'
import Login from '@/views/Login.vue'
import AdminLogin from '@/views/AdminLogin.vue'
import Layout from '@/views/Layout.vue'
import AdminLayout from '@/views/AdminLayout.vue'

Vue.use(Router)

// 路由级懒加载（仿原站 view.*.js 分包）
const Dashboard = () => import(/* webpackChunkName: "dashboard" */ '@/views/Dashboard.vue')
const Assets = () => import(/* webpackChunkName: "assets" */ '@/views/Assets.vue')
const Aigc = () => import(/* webpackChunkName: "aigc" */ '@/views/Aigc.vue')
const Compliance = () => import(/* webpackChunkName: "compliance" */ '@/views/Compliance.vue')
const DataBoard = () => import(/* webpackChunkName: "databoard" */ '@/views/DataBoard.vue')
const Rights = () => import(/* webpackChunkName: "rights" */ '@/views/Rights.vue')
const Members = () => import(/* webpackChunkName: "members" */ '@/views/Members.vue')
const Logs = () => import(/* webpackChunkName: "logs" */ '@/views/Logs.vue')
const Metadata = () => import(/* webpackChunkName: "metadata" */ '@/views/Metadata.vue')
// 管理后台页面
const AdminSettings = () => import(/* webpackChunkName: "admin" */ '@/views/admin/Settings.vue')
const AdminUsers = () => import(/* webpackChunkName: "admin" */ '@/views/admin/Users.vue')
const AdminCompliance = () => import(/* webpackChunkName: "admin" */ '@/views/admin/Compliance.vue')
const AdminAudit = () => import(/* webpackChunkName: "admin" */ '@/views/admin/Audit.vue')

export default new Router({
  mode: 'history',
  routes: [
    { path: '/login', name: 'login', component: Login },
    { path: '/admin/login', name: 'admin-login', component: AdminLogin },
    { path: '/admin', component: AdminLayout, redirect: '/admin/settings', meta: { admin: true }, children: [
      { path: 'settings', name: 'admin-settings', component: AdminSettings, meta: { title: '系统参数', admin: true } },
      { path: 'users', name: 'admin-users', component: AdminUsers, meta: { title: '用户与角色', admin: true } },
      { path: 'compliance', name: 'admin-compliance', component: AdminCompliance, meta: { title: '合规规则', admin: true } },
      { path: 'audit', name: 'admin-audit', component: AdminAudit, meta: { title: '操作审计', admin: true } },
    ]},
    { path: '/', component: Layout, redirect: '/dashboard', children: [
      { path: 'dashboard', name: 'dashboard', component: Dashboard, meta: { title: '工作台' } },
      { path: 'assets', name: 'assets', component: Assets, meta: { title: '素材库' } },
      { path: 'aigc', name: 'aigc', component: Aigc, meta: { title: 'AIGC 创作' } },
      { path: 'compliance', name: 'compliance', component: Compliance, meta: { title: '合规检查' } },
      { path: 'databoard', name: 'databoard', component: DataBoard, meta: { title: '数据看板' } },
      { path: 'rights', name: 'rights', component: Rights, meta: { title: '权限与共享' } },
      { path: 'metadata', name: 'metadata', component: Metadata, meta: { title: '元数据管理' } },
      { path: 'members', name: 'members', component: Members, meta: { title: '成员管理' } },
      { path: 'logs', name: 'logs', component: Logs, meta: { title: '操作日志' } },
    ]},
  ]
})
