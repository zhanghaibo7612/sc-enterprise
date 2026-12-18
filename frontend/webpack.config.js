const path = require('path')
const { VueLoaderPlugin } = require('vue-loader')
const HtmlWebpackPlugin = require('html-webpack-plugin')

module.exports = (env, argv) => ({
  entry: './src/main.js',
  output: {
    path: path.resolve(__dirname, 'dist'),
    filename: '[name].[contenthash:8].js',
    chunkFilename: 'view.[name].[contenthash:8].js',
    // dev 下深链接（如 /admin/login）用 'auto' 会把 bundle 解析成 /admin/main.xxx.js 而 404；
    // 开发服务器固定用绝对路径 '/'，生产构建保持 'auto'（相对部署）。
    publicPath: argv && argv.mode === 'development' ? '/' : 'auto'
  },
  resolve: {
    extensions: ['.js', '.vue', '.json'],
    alias: {
      '@': path.resolve(__dirname, 'src'),
      // 关键修复：Vue 2.7 + webpack + element-ui 已知问题
      // element-ui(require vue→CJS) 与业务源码(import vue→ESM) 会加载两个不同的 Vue 构造函数，
      // 导致 el-table-column 无法注册、表格渲染空白。统一指向同一份 ESM 构建。
      vue$: path.resolve(__dirname, 'node_modules/vue/dist/vue.esm.js')
    }
  },
  module: {
    rules: [
      { test: /\.vue$/, loader: 'vue-loader' },
      { test: /\.js$/, loader: 'babel-loader', exclude: /node_modules/ },
      { test: /\.css$/, use: ['vue-style-loader', 'css-loader'] }
    ]
  },
  plugins: [
    new VueLoaderPlugin(),
    new HtmlWebpackPlugin({ template: './index.html' })
  ],
  devServer: {
    port: 8080,
    host: '0.0.0.0',
    historyApiFallback: true,
    proxy: [{ context: ['/api'], target: 'http://127.0.0.1:8200', changeOrigin: true }]
  }
})
