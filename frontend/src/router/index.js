import Vue from 'vue'
import Router from 'vue-router'
import Login from '@/views/Login.vue'
import Layout from '@/views/Layout.vue'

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

export default new Router({
  mode: 'history',
  routes: [
    { path: '/login', name: 'login', component: Login },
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
