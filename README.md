# Share Creators Orange · 企业级架构版

按原站技术架构方向重做的 DAM 系统 —— **Vue 2 + webpack + Vuex + Element UI + 微服务 + 对象存储抽象层**。

## 架构（对齐原站）

```
浏览器 (Vue 2 SPA)
   │  /api 统一前缀
   ▼
Gateway :8200  ── 按前缀路由转发 ──┬── user-service      :8102  认证/成员/权限/日志
                                  ├── asset-service     :8101  素材/文件夹/元数据/分享
                                  ├── ai-service        :8103  AIGC/AI 搜索/模型
                                  └── compliance-service:8104  合规规则/检查引擎
                                            │
                                   StorageBackend 抽象层
                                  ┌─────────┴─────────┐
                               LocalStorage        MinioStorage
                               (本地文件)          (S3 + 预签名 URL)
```

## 与原站对齐的点

| 维度 | 原站 Orange | 本版 |
|---|---|---|
| 前端框架 | Vue 2 + webpack | Vue 2.7 + webpack 5 |
| 状态管理 | Vuex | Vuex（4 个模块：user/asset/ai/compliance） |
| UI 库 | Element UI | Element UI 2.15 |
| 图表 | ECharts | ECharts 5 |
| 国际化 | vue-i18n 中英双语 | vue-i18n 中英双语（右上角切换） |
| 路由懒加载 | view.*.js 分包 | 10 个 view.*.js 分包 |
| API 风格 | 统一 /api 前缀 + 领域拆分 | Gateway /api 前缀 + 4 个领域微服务 |
| 对象存储 | S3/MinIO + 预签名 URL | StorageBackend 抽象层（local/minio 可切换） |

## 启动

### 1. 后端微服务（5 个进程）

```powershell
& "C:\Users\zhanghaibo\WorkBuddy\2026-12-03-14-06-11\sc-enterprise\start-all.ps1"
```

会启动 gateway(8200) + 4 个微服务(8101-8104)，日志在 `data/*.log`。

### 2. 前端（webpack-dev-server :8080）

```bash
cd frontend
node node_modules/webpack-dev-server/bin/webpack-dev-server.js --mode development --config webpack.config.js
```

访问 **http://127.0.0.1:8080**，账号 `admin` / `admin123`。

### 3. 生产构建

```bash
node node_modules/webpack-cli/bin/cli.js --mode production --config webpack.config.js
```

## 配置对象存储

默认用本地文件系统。切换 MinIO：

```bash
export STORAGE_BACKEND=minio
export MINIO_ENDPOINT=127.0.0.1:9000
export MINIO_BUCKET=orange-assets
export MINIO_KEY=minioadmin
export MINIO_SECRET=minioadmin
```

业务代码无需改动，上传/下载自动走预签名 URL。

## 演示账号

admin/admin123（管理员）、lina/chenyu（编辑者）、wangfang（查看者），密码均为 123456。

## 说明

- 这是**架构对齐版**：技术栈和分层方式按原站方向设计，但功能仍是 9 个核心模块，非原站全部 105 条路由。
- 微服务间目前共享数据目录（compliance 检查读取 asset 库），生产环境应改为服务间 API 调用或独立数据库。
- 鉴权用 JWT（原站为 Cookie + Token 混合），网关统一透传。
