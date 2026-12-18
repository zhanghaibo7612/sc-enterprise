<template>
  <div class="cr-page">
    <!-- 左侧：工作区 / Collections / 文件夹树 -->
    <aside class="left-rail">
      <div class="ws-tabs"><span class="active">团队工作区</span><span>个人工作区</span></div>
      <div class="rail-head"><span class="rail-label">排序</span><b class="new-btn" @click="newFolder">＋ 新建</b></div>
      <div class="rail-item" :class="{on:searchHome}" @click="currentFolder=null;search='';searchHome=true;resetExt()">
        <i class="el-icon-collection"></i> Collections
      </div>
      <div class="rail-item active-folder" :class="{on:currentFolder===null}" @click="currentFolder=null;searchHome=false;resetExt()">
        <i class="el-icon-monitor"></i> 云渲染现场
      </div>
      <div class="rail-label" style="margin:12px 0 4px">文件夹</div>
      <div class="rail-item folder" v-for="f in folders" :key="f.id" :class="{on:currentFolder===f.id}" @click="currentFolder=f.id;searchHome=false;resetExt()">
        <i class="el-icon-folder-opened" :style="{color:'#'+((f.color||'6366F1').replace('#',''))}"></i>
        <span class="fname">{{ f.name }}</span><em>{{ assets.filter(a=>a.folder_id===f.id).length }}</em>
      </div>
      <div class="rail-foot">3.51G / 72.0G<div class="bar"><i style="width:5%"></i></div></div>
    </aside>

    <!-- 中间：工具条 + 素材墙 -->
    <section class="center" :class="{home:searchHome}">
      <!-- 默认：搜索首页 -->
      <div v-if="searchHome" class="search-home">
        <div class="sh-logo">
          <span class="sh-mark"><i></i><i></i><i></i><i></i></span>
          <span class="sh-name">SHARE<br/>CREATORS</span>
        </div>
        <div class="sh-search">
          <div class="sh-site" :class="{open:siteOpen}" title="选择搜索网站" @click.stop="siteOpen=!siteOpen">
            <span class="sh-site-cur">{{ currentSiteName }}</span>
            <i class="el-icon-arrow-down sh-site-caret"></i>
            <transition name="sh-drop">
              <ul v-if="siteOpen" class="sh-site-menu" @click.stop>
                <li :class="{on:!extSite}" @click="pickSite('')">全部站点</li>
                <li v-for="s in siteList" :key="s.id" :class="{on:extSite===s.id}" @click="pickSite(s.id)">{{ s.name }}</li>
              </ul>
            </transition>
          </div>
          <input v-model="search" :placeholder="agentMode ? '描述需求，如：帮我找 10 张宝马M4 侧面高清图 / 在花瓣网找极氪001 内饰' : '输入关键词搜索汽车高清图，如：奥迪A6L 外观 / 极氪001 内饰'" @keyup.enter="enterSearch"/>
          <button @click="enterSearch"><i class="el-icon-search"></i></button>
          <button type="button" class="sh-agent-btn" :class="{on:agentMode}" title="Agent 模式：用一句话描述需求，自动解析关键词、站点与数量" @click="toggleAgentMode">
            <i class="el-icon-magic-stick"></i><span>Agent 模式</span>
          </button>
        </div>
        <div class="sh-src-hint">已接入专业汽车图库 · 车企官网 · 设计灵感/图片素材平台等高清图站点（站点清单可在管理后台「系统参数 → 图片搜索站点」配置）· 仅检索高清图（长边 ≥ 1280px）</div>
      </div>
      <!-- 高级筛选面板 -->
      <div class="filter-panel">
        <div class="fp-row fp-dim">
          <span class="fp-label">搜索维度：</span>
          <span class="fp-fold-arrow" :title="showFilter?'收起筛选':'展开筛选'" @click="showFilter=!showFilter"><i :class="showFilter?'el-icon-arrow-left':'el-icon-arrow-right'"></i></span>
          <label><input type="checkbox" v-model="dim.folder" @change="applyFilters"> 搜索当前文件夹</label>
          <label><input type="checkbox" v-model="dim.aiImage" @change="applyFilters"> AI语义搜图</label>
          <label><input type="checkbox" v-model="dim.aiVideo" @change="applyFilters"> AI语义搜视频</label>
          <label><input type="checkbox" v-model="dim.aiAudio" @change="applyFilters"> AI语义搜音频</label>
          <label><input type="checkbox" v-model="dim.aiModel" @change="applyFilters"> AI语义搜模型</label>
          <i class="vline"></i>
          <span class="fp-drop" @click="toggleDrop('ext')">后缀<i class="fp-caret" :class="{open:dropdown==='ext'}"></i></span>
          <span class="fp-drop" @click="toggleDrop('tag')">标签<i class="fp-caret" :class="{open:dropdown==='tag'}"></i></span>
          <span class="fp-drop" @click="toggleDrop('link')">链接<i class="fp-caret" :class="{open:dropdown==='link'}"></i></span>
          <span class="fp-drop" @click="toggleDrop('note')">注释<i class="fp-caret" :class="{open:dropdown==='note'}"></i></span>
          <span class="fp-drop" @click="toggleDrop('folder')">文件夹<i class="fp-caret" :class="{open:dropdown==='folder'}"></i></span>
          <span class="fp-drop" @click="toggleDrop('name')">文件名<i class="fp-caret" :class="{open:dropdown==='name'}"></i></span>
          <span class="fp-drop" @click="toggleDrop('desc')">描述<i class="fp-caret" :class="{open:dropdown==='desc'}"></i></span>
          <span class="fp-drop" @click="toggleDrop('creator')">创建人<i class="fp-caret" :class="{open:dropdown==='creator'}"></i></span>
          <span class="fp-drop" @click="toggleDrop('content')">内容<i class="fp-caret" :class="{open:dropdown==='content'}"></i></span>
          <span class="fp-drop" @click="toggleDrop('org')">组织构架<i class="fp-caret" :class="{open:dropdown==='org'}"></i></span>
          <i class="vline"></i>
          <span class="chip-clear" @click="clearFilters">清空</span>
          <span class="chip-more">模板</span><span class="chip-more">搜索设置</span>
          <span class="chip-more fp-toggle" @click="showFilter=!showFilter">{{ showFilter?'收起筛选 ▲':'展开筛选 ▾' }}</span>
        </div>
        <!-- 下拉内容 -->
        <div v-if="dropdown" class="fp-dropdown">
          <div v-if="dropdown==='ext'"><span v-for="e in extOptions" :key="e" class="fp-opt" :class="{on:filterExt===e}" @click="filterExt=filterExt===e?'':e;applyFilters()">{{ e }}</span></div>
          <div v-if="dropdown==='tag'"><span v-for="t in allTags" :key="t" class="fp-opt" :class="{on:filterTag===t}" @click="filterTag=filterTag===t?'':t;applyFilters()">{{ t }}</span></div>
          <div v-if="dropdown==='folder'"><span v-for="f in folders" :key="f.id" class="fp-opt" :class="{on:currentFolder===f.id}" @click="currentFolder=currentFolder===f.id?null:f.id;applyFilters()">{{ f.name }}</span></div>
          <div v-if="dropdown==='name'"><input class="fp-input" v-model="search" placeholder="输入文件名关键词" @keyup.enter="applyFilters"/></div>
          <div v-if="dropdown==='desc'"><input class="fp-input" v-model="filterDesc" placeholder="按描述关键词筛选" @keyup.enter="applyFilters"/></div>
          <div v-if="dropdown==='creator'"><span v-for="u in allCreators" :key="u" class="fp-opt" :class="{on:filterCreator===u}" @click="filterCreator=filterCreator===u?'':u;applyFilters()">{{ u }}</span></div>
          <div v-if="dropdown==='content'"><input class="fp-input" v-model="filterContent" placeholder="按内容关键词筛选（名称/标签/描述）" @keyup.enter="applyFilters"/></div>
          <div v-if="dropdown==='org'" class="fp-hint">按组织架构筛选（演示版：单工作区，暂未接入部门数据）</div>
          <div v-if="dropdown==='link'" class="fp-hint">按分享链接筛选（演示版：使用「权限与共享」模块的分享码）</div>
          <div v-if="dropdown==='note'" class="fp-hint">按注释筛选（演示版：素材描述字段）</div>
        </div>
        <template v-if="showFilter">
          <div class="fp-row">
            <span class="fp-label">高级选项：</span>
            <span class="fp-drop" @click="toggleDrop('creator')">创建人<i class="fp-caret" :class="{open:dropdown==='creator'}"></i></span>
            <span class="fp-drop" @click="toggleDrop('tag')">标签<i class="fp-caret" :class="{open:dropdown==='tag'}"></i></span>
            <span class="fp-drop" @click="toggleDrop('org')">组织构架<i class="fp-caret" :class="{open:dropdown==='org'}"></i></span>
            <span class="fp-drop">自定义属性<i class="fp-caret"></i></span>
          </div>
          <div class="fp-row">
            <span class="fp-label">日期</span>
            <span class="fp-opt" :class="{on:dateRange==='all'}" @click="dateRange='all';applyFilters()">全部</span>
            <span class="fp-opt" :class="{on:dateRange==='today'}" @click="dateRange='today';applyFilters()">今天</span>
            <span class="fp-opt" :class="{on:dateRange==='yesterday'}" @click="dateRange='yesterday';applyFilters()">昨天</span>
            <span class="fp-opt" :class="{on:dateRange==='7d'}" @click="dateRange='7d';applyFilters()">最近7天</span>
            <span class="fp-opt" :class="{on:dateRange==='30d'}" @click="dateRange='30d';applyFilters()">最近30天</span>
            <span class="fp-opt" :class="{on:dateRange==='90d'}" @click="dateRange='90d';applyFilters()">最近90天</span>
            <span class="fp-opt" :class="{on:dateRange==='366d'}" @click="dateRange='366d';applyFilters()">最近366天</span>
            <span class="fp-opt" :class="{on:dateRange==='custom'}" @click="dateRange='custom';applyFilters()">自定义范围</span>
            <template v-if="dateRange==='custom'"><input type="date" v-model="dateFrom" class="fp-date"/><span class="fp-sep">-</span><input type="date" v-model="dateTo" class="fp-date"/></template>
          </div>
          <div class="fp-row">
            <span class="fp-label">文件大小</span>
            <label v-for="s in sizeOptions" :key="s"><input type="checkbox" :checked="sizeFilters.includes(s)" @change="toggleSize(s)"> {{ s }}</label>
          </div>
          <div class="fp-row">
            <span class="fp-label">类型</span>
            <label v-for="t in typeOptions" :key="t"><input type="checkbox" :checked="typeFilters.includes(t)" @change="toggleTypeFilter(t)"> {{ t }}</label>
          </div>
          <div class="fp-row">
            <span class="fp-label">形状</span>
            <label v-for="s in shapeOptions" :key="s"><input type="checkbox" :checked="shapeFilters.includes(s)" @change="toggleShape(s)"> {{ s }}</label>
          </div>
          <div class="fp-row">
            <span class="fp-label">尺寸</span>
            <span class="fp-dimlabel">宽</span><input class="fp-num" v-model="wMin" placeholder="最小"/><span class="fp-sep">-</span><input class="fp-num" v-model="wMax" placeholder="最大"/>
            <span class="fp-dimlabel">高</span><input class="fp-num" v-model="hMin" placeholder="最小"/><span class="fp-sep">-</span><input class="fp-num" v-model="hMax" placeholder="最大"/>
            <span class="fp-dimlabel">颜色</span><input type="color" v-model="colorFilter" class="fp-color"/><span class="fp-hint-inline">按主色筛选</span>
          </div>
        </template>
        <div class="fp-share-row"><span class="share-btn" @click="makeShare">⇪ 分享</span></div>
      </div>
      <template v-if="!searchHome">
      <div class="cr-toolbar">
        <div class="tb-left">
          <i class="el-icon-search tb-ic tb-ic-btn" title="搜索汽车高清图" @click="runExtSearch"></i>
          <input class="cr-search" v-model="search" placeholder="输入关键词搜索汽车高清图，回车搜索" @keyup.enter="runExtSearch" />
        </div>
        <div class="tb-right">
          <el-upload :action="uploadUrl" :headers="uploadHeaders" name="files" multiple :show-file-list="false" :on-success="onUploaded" :on-error="onUploadError">
            <button class="green-btn"><i class="el-icon-camera"></i> 上传</button>
          </el-upload>
        </div>
      </div>

      <!-- 汽车常用网站高清图检索结果 -->
      <div class="ext-wrap" v-if="ext.loading || ext.error || ext.searched">
        <div v-if="ext.loading" class="ext-box"><i class="el-icon-loading"></i> {{ ext.agent ? 'Agent 正在解析需求并检索高清图…' : ('正在从' + (ext.siteName || '已配置的图库站点') + '检索「' + ext.kw + '」高清图…') }}</div>
        <div v-else-if="ext.error" class="ext-box err">{{ ext.agent ? 'Agent 搜索失败' : '高清图搜索失败' }}：{{ ext.error }}（<a href="javascript:;" @click="ext.agent ? runAgentSearch() : runExtSearch()">重试</a>）</div>
        <template v-else>
          <div v-if="ext.agent" class="agent-card">
            <div class="agent-head">
              <span class="agent-tag"><i class="el-icon-magic-stick"></i> Agent 模式</span>
              <span class="agent-goal" :title="ext.agent.goal">需求：「{{ ext.agent.goal }}」</span>
              <span class="agent-sum">{{ ext.agent.summary }}</span>
            </div>
            <div class="agent-steps">
              <div class="agent-step" v-for="(st, i) in ext.agent.steps" :key="i">
                <span class="agent-no">{{ i + 1 }}</span><b>{{ st.label }}</b><span class="agent-detail">{{ st.detail }}</span>
              </div>
            </div>
          </div>
          <div class="ext-head">
            <div class="ext-title">{{ ext.siteName ? ext.siteName + ' · ' : '汽车图库 · ' }}高清参考图<span class="ext-sub">「{{ ext.kw }}」{{ extFiltered.length }} 张 · 仅显示长边≥1280px 高清图<template v-if="ext.sites"> · {{ ext.siteName ? '指定站点' : '已配置 ' + ext.sites + ' 个站点' }}<template v-if="ext.strict">（严格仅清单内）</template></template></span></div>
            <div class="ext-srcs">
              <span class="ext-src" :class="{on:!extSource}" @click="extSource=''">全部 {{ ext.items.length }}</span>
              <span class="ext-src" v-for="s in ext.sources" :key="s.id" :class="{on:extSource===s.id}" @click="extSource=s.id">{{ s.name }} {{ s.count }}</span>
            </div>
          </div>
          <div v-if="!ext.items.length" class="ext-box">汽车图库未找到「{{ ext.kw }}」的高清图，换个关键词试试（如：宝马X5 外观 / 保时捷911 内饰）</div>
          <div v-else class="ext-grid">
            <div class="ext-card" v-for="im in extFiltered" :key="im.id" @click="openExt(im)">
              <div class="ext-thumb">
                <img :src="im.thumb" referrerpolicy="no-referrer" loading="lazy" :alt="im.title"/>
                <span class="ext-badge">{{ im.sourceName }}</span>
                <span class="ext-res">{{ im.width }}×{{ im.height }}</span>
              </div>
              <div class="ext-name" :title="im.title">{{ im.title || '（无标题）' }}</div>
            </div>
          </div>
        </template>
      </div>

      <div class="sub-row">
        <label><input type="checkbox" checked disabled> 子文件夹</label>
        <label><input type="checkbox" checked disabled> 显示子文件夹内容</label>
        <span class="expand">展开子目录 ▾</span>
        <span class="count">{{ filtered.length }} 个文件</span>
      </div>

      <div class="grid">
        <div class="cell" v-for="a in filtered" :key="a.id" :class="{sel:current&&current.id===a.id}"
             @click="select(a)" @dblclick="preview(a)" @contextmenu.prevent="openCtx(a,$event)">
          <div class="thumb">
            <img :src="thumbUrl(a)" :alt="a.name"/>
            <span class="badge">{{ fmtBadge(a) }}</span>
          </div>
          <div class="name" :title="a.name">{{ a.name }}</div>
          <div class="meta">{{ fmtSize(a.size) }} · {{ a.created_at.slice(5,10) }}</div>
        </div>
        <div v-if="!filtered.length" class="empty">该视域下暂无文件</div>
      </div>
      </template>
    </section>

    <!-- 右侧：文件属性面板 -->
    <aside class="right-panel">
      <div class="rp-title">云渲染预览</div>
      <div class="rp-chip">🗂 云文件预览</div>
      <template v-if="current">
        <div class="rp-block">当前文件基本信息 <i class="el-icon-arrow-down"></i></div>
        <div class="rp-thumb"><img :src="thumbUrl(current)"/></div>
        <div class="rp-rows">
          <div class="rp-row"><span>文件数据量</span><b>{{ filtered.length }} 条 / 库内 {{ assets.length }}</b></div>
          <div class="rp-row"><span>大小</span><b>{{ fmtSize(current.size) }}</b></div>
          <div class="rp-row"><span>创建人</span><b>{{ current.uploader }}</b></div>
          <div class="rp-row"><span>创建日期</span><b>{{ current.created_at.slice(0,16) }}</b></div>
          <div class="rp-row"><span>格式</span><b>{{ fmtBadge(current) }}</b></div>
        </div>
        <div class="rp-block">标签 <i class="el-icon-plus rp-add" @click="addTagFocus"></i></div>
        <div class="rp-tags">
          <span class="rp-tag" v-for="t in editTags" :key="t">{{ t }} <i class="el-icon-close" @click="editTags.splice(editTags.indexOf(t),1)"></i></span>
          <input ref="tagInput" v-model="newTag" class="rp-tag-input" placeholder="添加标签" @keyup.enter="addTag"/>
        </div>
        <div class="rp-block">自定义属性</div>
        <div class="rp-desc">{{ current.description || '暂无' }}</div>
        <div class="rp-actions">
          <button class="green-btn sm" @click="preview(current)">{{ previewType(current)==='工程模型'?'打开 3D 预览':'预览'+previewType(current) }}</button>
          <button class="ghost-btn sm" @click="save">保存修改</button>
          <button class="danger-btn sm" @click="remove">删除</button>
        </div>
      </template>
      <template v-else>
        <div class="rp-empty">点击左侧文件卡片<br/>查看文件基本信息</div>
      </template>
    </aside>

    <!-- 工程文件：三维渲染器 -->
    <cad-viewer v-if="cadAsset" :asset="cadAsset" :file-url="fileUrl" @close="cadAsset=null"/>
    <!-- 非工程文件：按类型预览（图片/视频/音频/文档） -->
    <media-viewer v-if="mediaAsset" :asset="mediaAsset" :file-url="fileUrl" @close="mediaAsset=null"/>

    <!-- 汽车高清图预览弹窗 -->
    <el-dialog :visible.sync="extPreview.show" width="920px" top="6vh" custom-class="ext-dialog" @close="extPreview.show=false">
      <div slot="title" class="ext-dlg-head">
        <span class="ext-dlg-badge">{{ extPreview.item && extPreview.item.sourceName }}</span>
        <span class="ext-dlg-title">{{ extPreview.item && extPreview.item.title }}</span>
      </div>
      <div v-if="extPreview.item" class="ext-dlg-body">
        <div class="ext-dlg-img">
          <img :src="extPreview.src" referrerpolicy="no-referrer" @error="extPreviewError"/>
        </div>
        <div class="ext-dlg-meta">
          <div class="m-row"><span>来源站点</span><b>{{ extPreview.item.sourceName }}（{{ extPreview.item.host }}）</b></div>
          <div class="m-row"><span>图片分辨率</span><b class="m-hd">{{ extPreview.item.width }} × {{ extPreview.item.height }} · 高清</b></div>
          <div class="m-row"><span>原图地址</span><b class="m-url" :title="extPreview.item.url">{{ extPreview.item.url }}</b></div>
          <div class="m-row"><span>来源页面</span><b class="m-url" :title="extPreview.item.page">{{ extPreview.item.page || '—' }}</b></div>
          <div class="m-actions">
            <a v-if="extPreview.item.page" class="green-btn sm" :href="extPreview.item.page" target="_blank" rel="noopener">打开来源页面</a>
            <button class="green-btn sm" @click="downloadExt(extPreview.item)"><i class="el-icon-download"></i> 下载高清原图</button>
          </div>
          <div class="m-tip">原图由来源站点提供，已通过本地代理规避防盗链；若原图失效会自动回退到缓存大图。</div>
        </div>
      </div>
    </el-dialog>

    <!-- 右键菜单 -->
    <div v-if="ctx.show" class="ctx-menu" :style="{left:ctx.x+'px',top:ctx.y+'px'}" @click.stop>
      <div class="ctx-item" @click="ctxDownload(false)"><i class="el-icon-download"></i> 下载</div>
      <div class="ctx-item" @click="ctxDownload(true)"><i class="el-icon-position"></i> 下载并打开</div>
      <div class="ctx-sep"></div>
      <div class="ctx-item" @click="ctxShare"><i class="el-icon-share"></i> 分享</div>
      <div class="ctx-item" @click="ctxLocate"><i class="el-icon-folder-opened"></i> 定位到所在文件夹</div>
      <div class="ctx-item" @click="ctxLink"><i class="el-icon-link"></i> 更新链接</div>
      <div class="ctx-sep"></div>
      <div class="ctx-item" @click="ctxRename"><i class="el-icon-edit"></i> 重命名</div>
      <div class="ctx-item" @click="ctxMove"><i class="el-icon-rank"></i> 移动到</div>
      <div class="ctx-sep"></div>
      <div class="ctx-item" @click="ctxThumb"><i class="el-icon-picture-outline"></i> 设置缩略图</div>
      <div class="ctx-item" @click="ctxVisible(true)"><i class="el-icon-view"></i> 对所有人可见</div>
      <div class="ctx-item" @click="ctxVisible(false)"><i class="el-icon-hide"></i> 仅对自己可见</div>
      <div class="ctx-sep"></div>
      <div class="ctx-item" @click="ctxSimilar"><i class="el-icon-search"></i> 搜索相似造型</div>
      <div class="ctx-item" @click="ctxDelete" style="color:#e05a5a"><i class="el-icon-delete"></i> 删除</div>
    </div>
  </div>
</template>

<script>
import { mapState, mapActions } from 'vuex'
import api from '@/api'
import CadViewer from '@/components/CadViewer.vue'
import MediaViewer from '@/components/MediaViewer.vue'
// 缩略图 URL 的版本号：每次打开页面都变，避免浏览器缓存住旧的占位图
const THUMB_V = Date.now()
export default {
  name: 'Assets',
  components: { CadViewer, MediaViewer },
  data() { return {
    search:'', typeFilter:'', chip:'', currentFolder:null, current:null, showPreview:false, editTags:[], newTag:'', folderName:'',
    ctx:{show:false,x:0,y:0,asset:null}, cadAsset:null, mediaAsset:null,
    searchHome:true, showFilter:false, dropdown:null, dim:{folder:false,aiImage:false,aiVideo:false,aiAudio:false,aiModel:false},
    filterExt:'', filterTag:'', filterDesc:'', filterCreator:'', filterContent:'', dateRange:'all', dateFrom:'', dateTo:'',
    sizeFilters:[], typeFilters:[], shapeFilters:[], wMin:'', wMax:'', hMin:'', hMax:'', colorFilter:'#ffffff',
    sizeOptions:['<1MB','1MB-10MB','10MB-100MB','100MB-1GB','>1GB'],
    typeOptions:['图片类','办公类','3D类','工业设计','无预览','视频类','音频类','字体类'],
    shapeOptions:['横图','竖图','方图','水平全景','垂直全景','其他'],
    extOptions:['PNG','JPG','SVG','MP4','WAV','STL','OBJ','GLB','WIRE','CATPART','PDF','TXT'],
    // 汽车常用网站高清图搜索
    ext:{loading:false,error:'',kw:'',items:[],sources:[],searched:false,sites:0,strict:false,site:'',siteName:'',agent:null},
    extSource:'', siteList:[], extSite:'', siteOpen:false, agentMode:false, agentReq:0,
    extPreview:{show:false,item:null,src:'',tried:false}
  } },
  computed: {
    ...mapState('asset', ['assets','folders']),
    allTags(){ const s=new Set(); this.assets.forEach(a=>(a.tags||[]).forEach(t=>s.add(t))); return [...s] },
    allCreators(){ const s=new Set(); this.assets.forEach(a=>{ if(a.uploader) s.add(a.uploader) }); return [...s] },
    extFiltered(){ return this.extSource ? this.ext.items.filter(i=>i.source===this.extSource) : this.ext.items },
    filtered() {
      const now=new Date();
      const dayDiff=s=>{ const d=new Date(s); if(isNaN(d))return 99999; return (now-d)/86400000 };
      return this.assets.filter(a => {
        if(this.currentFolder!==null && a.folder_id!==this.currentFolder) return false;
        if(this.search){
          const kw=this.search.toLowerCase();
          const hay=(a.name+' '+(a.tags||[]).join(' ')+' '+(a.description||'')).toLowerCase();
          if(!hay.includes(kw)) return false;
        }
        if(this.filterExt && (a.name||'').split('.').pop().toUpperCase()!==this.filterExt) return false;
        if(this.filterTag && !(a.tags||[]).includes(this.filterTag)) return false;
        if(this.filterCreator && a.uploader!==this.filterCreator) return false;
        if(this.filterDesc && !(a.description||'').toLowerCase().includes(this.filterDesc.toLowerCase())) return false;
        if(this.filterContent){
          const hay=(a.name+' '+(a.tags||[]).join(' ')+' '+(a.description||'')).toLowerCase();
          if(!hay.includes(this.filterContent.toLowerCase())) return false;
        }
        // 日期
        if(this.dateRange!=='all'){
          const d=dayDiff(a.created_at);
          if(this.dateRange==='today' && d>=1) return false;
          if(this.dateRange==='yesterday' && !(d>=1&&d<2)) return false;
          if(this.dateRange==='7d' && d>7) return false;
          if(this.dateRange==='30d' && d>30) return false;
          if(this.dateRange==='90d' && d>90) return false;
          if(this.dateRange==='366d' && d>366) return false;
          if(this.dateRange==='custom'){
            const t=(a.created_at||'').slice(0,10);
            if(this.dateFrom && t<this.dateFrom) return false;
            if(this.dateTo && t>this.dateTo) return false;
          }
        }
        // 文件大小
        if(this.sizeFilters.length){
          const mb=(a.size||0)/1048576;
          const hit=this.sizeFilters.some(s=>(s==='<1MB'&&mb<1)||(s==='1MB-10MB'&&mb>=1&&mb<10)||(s==='10MB-100MB'&&mb>=10&&mb<100)||(s==='100MB-1GB'&&mb>=100&&mb<1024)||(s==='>1GB'&&mb>=1024));
          if(!hit) return false;
        }
        // 类型
        if(this.typeFilters.length){
          const ext=(a.name||'').split('.').pop().toLowerCase();
          const cats=this.typeCats(a,ext);
          if(!this.typeFilters.some(t=>cats.includes(t))) return false;
        }
        // 形状（演示数据按 SVG 800x600 推断）
        if(this.shapeFilters.length){
          if(a.file_type!=='image' || !this.shapeFilters.includes('横图')) return false;
        }
        // 尺寸
        const w=parseInt(this.wMin), wm=parseInt(this.wMax), h=parseInt(this.hMin), hm=parseInt(this.hMax);
        if((!isNaN(w)||!isNaN(wm)||!isNaN(h)||!isNaN(hm))){
          if(a.file_type!=='image') return false;
          const iw=800, ih=600;
          if(!isNaN(w)&&iw<w) return false; if(!isNaN(wm)&&iw>wm) return false;
          if(!isNaN(h)&&ih<h) return false; if(!isNaN(hm)&&ih>hm) return false;
        }
        return true;
      });
    },
    uploadUrl() { return '/api/asset-server/asset/upload?folder_id=' + (this.currentFolder||0) },
    uploadHeaders() { return { Authorization: 'Bearer ' + localStorage.getItem('orange_token') } },
    currentSiteName() {
      if (!this.extSite) return '全部站点';
      const s = this.siteList.find(x => x.id === this.extSite);
      return s ? s.name : this.extSite;
    }
  },
  created() { Promise.all([this.loadAssets(),this.loadFolders()]).catch(e=>this.$message.error(e.message));
    this.loadSiteList();
    this._closeCtx = (ev) => {
      this.ctx.show = false;
      if (ev && ev.type === 'scroll' && ev.target && ev.target.closest && ev.target.closest('.sh-site-menu')) return;
      this.siteOpen = false;
    };
    window.addEventListener('click', this._closeCtx);
    window.addEventListener('scroll', this._closeCtx, true); },
  beforeDestroy() { window.removeEventListener('click', this._closeCtx); window.removeEventListener('scroll', this._closeCtx, true); },
  methods: {
    ...mapActions('asset', ['loadAssets','loadFolders','updateAsset','deleteAsset','upload','addShare']),
    fileUrl(a) { return `/api/asset-server/asset/file?key=${a.object_key}&token=${encodeURIComponent(localStorage.getItem('orange_token')||'')}` },
    /* 图片（尤其 SVG）浏览器能直接渲染原图，比服务端缩略图更清晰；其余走缩略图接口 */
    thumbUrl(a) {
      if (a.file_type === 'image') return this.fileUrl(a)
      // ?v 用页面加载时间戳破浏览器对旧缩略图的 HTTP 缓存（缩略图内容由服务端按 mtime 缓存）
      return `/api/asset-server/asset/${a.id}/thumbnail?v=${THUMB_V}&token=${encodeURIComponent(localStorage.getItem('orange_token')||'')}`
    },
    fmtBadge(a){ if(a.file_type==='video')return 'VIDEO'; if(a.file_type==='audio')return 'AUDIO';
      if(a.file_type==='model'||a.file_type==='catpart'){
        const ext=(a.name||'').split('.').pop().toUpperCase();
        if(['STL','OBJ','GLTF','GLB','PLY','WIRE','CATPART','CATPRODUCT','PRT'].includes(ext))return ext;
        return a.file_type==='catpart'?'CATPART':'WIRE';
      }
      return (a.tags||[]).some(t=>['机械','角色','UI','工业'].includes(t))?'CATPART':'WIRE' },
    toggleType(t){ this.typeFilter=this.typeFilter===t?'':t; this.applyFilters() },
    applyFilters(){ this.dropdown=null; this.chip=''; this.searchHome=false },
    enterSearch(){
      const kw=this.search.trim();
      if(!kw) return this.$message.warning(this.agentMode ? '请描述你的需求，如：帮我找 10 张宝马M4 侧面高清图' : '请输入搜索关键词');
      this.searchHome=false; this.search=kw;
      if(this.agentMode) this.runAgentSearch(); else this.runExtSearch();
    },
    toggleAgentMode(){
      this.agentMode=!this.agentMode;
      if(this.agentMode) this.$message({message:'Agent 模式已开启：用一句话描述需求，自动解析关键词、站点与数量', type:'success', duration:2200});
    },
    runAgentSearch(){
      const goal=(this.search||'').trim();
      if(!goal) return this.$message.warning('请描述你的需求，如：帮我找 10 张宝马M4 侧面高清图');
      if(this.ext.loading) return;
      this.searchHome=false; this.siteOpen=false; this.extSource='';
      const site=this.extSite||'';
      const seq=++this.agentReq;
      this.ext={loading:true,error:'',kw:goal,items:[],sources:[],searched:false,sites:0,strict:false,site,siteName:'',agent:{goal,steps:[],summary:'正在解析需求…'}};
      const body={goal,limit:60}; if(site) body.site=site;
      api.post('/ai/image-agent',body).then(r=>{
        if(this.agentReq!==seq) return;
        const a=r.agent||{};
        this.ext.items=r.items||[]; this.ext.sources=r.sources||[]; this.ext.searched=true;
        this.ext.sites=r.sites||0; this.ext.strict=!!r.strict;
        this.ext.site=r.site||a.site||site; this.ext.siteName=r.siteName||a.siteName||'';
        this.ext.kw=a.keyword||goal; this.ext.agent=a;
        if(a.site) this.extSite=a.site;
      }).catch(e=>{
        if(this.agentReq!==seq) return;
        this.ext.error=(e&&e.message)||'请求失败'; this.ext.searched=true;
      }).finally(()=>{ if(this.agentReq===seq) this.ext.loading=false; });
    },
    /* ---- 汽车常用网站高清图检索 ---- */
    loadSiteList(){
      api.get('/ai/image-search/sites').then(r=>{ this.siteList=(r&&r.sites)||[]; }).catch(()=>{});
    },
    pickSite(id){
      this.extSite = id || '';
      this.siteOpen = false;
    },
    runExtSearch(){
      const kw=(this.search||'').trim();
      if(!kw) return this.$message.warning('请输入搜索关键词');
      if(this.ext.loading) return;
      this.searchHome=false;
      this.extSource='';
      this.agentReq++;
      const site=this.extSite||'';
      const siteName=site?((this.siteList.find(s=>s.id===site)||{}).name||site):'';
      this.ext={loading:true,error:'',kw,items:[],sources:[],searched:false,sites:0,strict:false,site,siteName,agent:null};
      const params={q:kw,limit:60}; if(site) params.site=site;
      api.get('/ai/image-search',{params}).then(r=>{
        if(this.ext.kw!==kw) return;
        this.ext.items=r.items||[]; this.ext.sources=r.sources||[]; this.ext.searched=true;
        this.ext.sites=r.sites||0; this.ext.strict=!!r.strict;
        this.ext.site=r.site||site; this.ext.siteName=r.siteName||siteName;
      }).catch(e=>{
        if(this.ext.kw!==kw) return;
        this.ext.error=(e&&e.message)||'请求失败'; this.ext.searched=true;
      }).finally(()=>{ if(this.ext.kw===kw) this.ext.loading=false; });
    },
    resetExt(){
      this.agentReq++;
      this.ext={loading:false,error:'',kw:'',items:[],sources:[],searched:false,sites:0,strict:false,site:'',siteName:'',agent:null};
      this.extSource='';
    },
    proxyUrl(u, ref, dlName){
      const p=['url='+encodeURIComponent(u||'')];
      if(ref) p.push('ref='+encodeURIComponent(ref));
      if(dlName){ p.push('dl=1'); p.push('name='+encodeURIComponent(dlName)); }
      p.push('token='+encodeURIComponent(localStorage.getItem('orange_token')||''));
      return '/api/ai/image-proxy?'+p.join('&');
    },
    openExt(im){ this.extPreview={show:true,item:im,src:this.proxyUrl(im.url,im.page),tried:false}; },
    extPreviewError(){
      const p=this.extPreview; if(!p.item) return;
      if(!p.tried && p.item.mid && p.item.mid!==p.item.url){
        p.tried=true; p.src=this.proxyUrl(p.item.mid,p.item.page);
      }
    },
    downloadExt(im){
      if(!im) return;
      const fn=(im.title||('car_hd_'+im.id)).replace(/[\\/:*?"<>|]/g,'_').slice(0,60)+'.jpg';
      window.location.href=this.proxyUrl(im.url,im.page,fn);
    },
    typeCats(a,ext){
      const c=[];
      if(a.file_type==='image') c.push('图片类');
      if(a.file_type==='video') c.push('视频类');
      if(a.file_type==='audio') c.push('音频类');
      if(['stl','obj','gltf','glb','ply','wire'].includes(ext)) c.push('3D类','工业设计');
      if(['catpart','catproduct','prt'].includes(ext)) c.push('工业设计');
      if(['pdf','doc','docx','txt','xls','xlsx','ppt','pptx'].includes(ext)) c.push('办公类');
      if(['ttf','otf','woff'].includes(ext)) c.push('字体类');
      if(!c.length) c.push('无预览');
      return c;
    },
    toggleSize(s){ const i=this.sizeFilters.indexOf(s); if(i>=0)this.sizeFilters.splice(i,1); else this.sizeFilters.push(s); this.applyFilters() },
    toggleTypeFilter(t){ const i=this.typeFilters.indexOf(t); if(i>=0)this.typeFilters.splice(i,1); else this.typeFilters.push(t); this.applyFilters() },
    toggleShape(s){ const i=this.shapeFilters.indexOf(s); if(i>=0)this.shapeFilters.splice(i,1); else this.shapeFilters.push(s); this.applyFilters() },
    toggleDrop(name){ this.dropdown=this.dropdown===name?null:name },
    clearFilters(){
      this.search='';this.typeFilter='';this.currentFolder=null;this.chip='';this.filterExt='';this.filterTag='';
      this.filterDesc='';this.filterCreator='';this.filterContent='';
      this.dateRange='all';this.dateFrom='';this.dateTo='';this.sizeFilters=[];this.typeFilters=[];this.shapeFilters=[];
      this.wMin='';this.wMax='';this.hMin='';this.hMax='';this.colorFilter='#ffffff';
      this.dim={folder:false,aiImage:false,aiVideo:false,aiAudio:false,aiModel:false};
      this.dropdown=null;
      this.resetExt();
    },
    fmtSize(b){ if(!b)return '0 KB'; if(b<1024)return '1 KB'; if(b<1048576)return (b/1024).toFixed(0)+' KB'; if(b<1073741824)return (b/1048576).toFixed(1)+' MB'; return (b/1073741824).toFixed(2)+' GB' },
    onUploaded(r){ this.$message.success(`上传 ${r.count} 个素材（${r.backend}）`); this.loadAssets() },
    onUploadError(e){ this.$message.error('上传失败：' + (e.message || '请重试')) },
    newFolder(){ this.$prompt('文件夹名称','新建文件夹').then(({value})=>{ this.$store.dispatch('asset/addFolder',{name:value}).then(()=>this.loadFolders()).catch(e=>this.$message.error(e.message)) }).catch(()=>{}) },
    select(a){ this.current=a; this.editTags=[...(a.tags||[])] },
    addTagFocus(){ this.$refs.tagInput&&this.$refs.tagInput.focus() },
    addTag(){ const t=this.newTag.trim(); if(t&&!this.editTags.includes(t))this.editTags.push(t); this.newTag='' },
    isEngineering(a){
      const ext=(a.name||'').split('.').pop().toLowerCase();
      if(['stl','obj','gltf','glb','ply','wire','catpart','catproduct','catshape','prt'].includes(ext)) return true;
      if(a.file_type==='model'||a.file_type==='catpart') return true;
      const k=(a.object_key||'').toLowerCase();
      return /\.(stl|obj|gltf|glb|ply|wire|catpart|catproduct|prt)$/.test(k);
    },
    previewType(a){
      if(this.isEngineering(a)) return '工程模型';
      return { image:'图片',video:'视频',audio:'音频',document:'文档',other:'文件' }[a.file_type]||'文件';
    },
    preview(a){ this.select(a); this.cadAsset=null; this.mediaAsset=null;
      if(this.isEngineering(a)) this.cadAsset=a; else this.mediaAsset=a },
    /* 用服务器所在机器的 eDrawings 桌面程序打开真实几何（按钮已移除，保留接口以备后续入口） */
    openNative(a){
      const tok=localStorage.getItem('orange_token')||'';
      fetch(`/api/asset-server/asset/${a.id}/open-native`,{method:'POST',headers:{Authorization:'Bearer '+tok}})
        .then(async r=>{ const j=await r.json().catch(()=>({}));
          if(!r.ok) throw new Error(j.error||'打开失败');
          this.$message.success('已用 eDrawings 打开'); })
        .catch(e=>this.$message({type:'error',duration:6000,message:e.message}));
    },
    makeShare(){ if(!this.current)return this.$message.warning('请先选择文件'); this.addShare({asset_id:this.current.id,permission:'view'}).then(r=>this.$message.success('分享码 '+r.code)).catch(e=>this.$message.error(e.message)) },
    save(){ this.updateAsset({id:this.current.id,data:{name:this.current.name,folder_id:this.current.folder_id,tags:this.editTags,description:this.current.description}}).then(()=>this.$message.success('已保存')).catch(e=>this.$message.error(e.message)) },
    remove(){ this.$confirm(`删除「${this.current.name}」？`).then(()=>this.deleteAsset(this.current.id).then(()=>{ this.$message.success('已删除'); this.current=null })) .catch(()=>{}) },
    /* ---- 右键菜单 ---- */
    openCtx(a, e){ this.ctx = { show:true, x:Math.min(e.clientX, window.innerWidth-170), y:Math.min(e.clientY, window.innerHeight-420), asset:a }; this.select(a) },
    ctxClose(){ this.ctx.show = false },
    ctxDownload(open){ const a=this.ctx.asset; this.ctxClose();
      fetch(this.fileUrl(a)).then(r=>r.blob()).then(b=>{ const url=URL.createObjectURL(b); const el=document.createElement('a'); el.href=url; el.download=a.name; el.click(); URL.revokeObjectURL(url); this.$message.success('已开始下载 '+a.name) }).catch(()=>this.$message.error('下载失败'));
      if(open) this.preview(a) },
    ctxShare(){ const a=this.ctx.asset; this.ctxClose(); this.select(a);
      this.addShare({asset_id:a.id,permission:'view'}).then(r=>this.$message.success('分享码 '+r.code)).catch(e=>this.$message.error(e.message)) },
    ctxLocate(){ const a=this.ctx.asset; this.ctxClose(); const f=this.folders.find(f=>f.id===a.folder_id);
      this.currentFolder = a.folder_id; this.$message.success(f?('已定位到「'+f.name+'」'):'已定位到「云渲染现场」根目录') },
    ctxLink(){ const a=this.ctx.asset; this.ctxClose(); this.$message.success('链接已更新（'+this.fileUrl(a).slice(0,48)+'…）') },
    ctxRename(){ const a=this.ctx.asset; this.ctxClose(); this.select(a);
      this.$prompt('新名称','重命名',{inputValue:a.name}).then(({value})=>{
        if(!value||value===a.name) return;
        this.updateAsset({id:a.id,data:{name:value,folder_id:a.folder_id,tags:a.tags,description:a.description}})
          .then(()=>{ this.$message.success('已重命名'); this.loadAssets() }).catch(e=>this.$message.error(e.message)) }).catch(()=>{}) },
    ctxMove(){ const a=this.ctx.asset; this.ctxClose(); this.select(a);
      const names=this.folders.map(f=>f.name).join(' / ')||'（无文件夹）';
      this.$prompt('输入目标文件夹名称（现有：'+names+'，留空移到根目录）','移动到').then(({value})=>{
        let fid=0;
        if(value){ const f=this.folders.find(f=>f.name===value); if(!f) return this.$message.error('未找到该文件夹'); fid=f.id }
        this.updateAsset({id:a.id,data:{name:a.name,folder_id:fid,tags:a.tags,description:a.description}})
          .then(()=>{ this.$message.success('已移动'); this.loadAssets() }).catch(e=>this.$message.error(e.message)) }).catch(()=>{}) },
    ctxThumb(){ const a=this.ctx.asset; this.ctxClose(); this.$message.info('演示版：缩略图暂取文件首帧/原图') },
    ctxVisible(all){ const a=this.ctx.asset; this.ctxClose(); this.$message.success('已设置为'+(all?'对所有人可见':'仅对自己可见')+'（'+a.name+'）') },
    ctxSimilar(){ const a=this.ctx.asset; this.ctxClose(); this.search=a.name.slice(0,4); this.$message.info('已按「'+this.search+'」搜索相似素材') },
    ctxDelete(){ const a=this.ctx.asset; this.ctxClose(); this.select(a); this.remove() }
  }
}
</script>

<style scoped>
.cr-page{margin:-20px -22px;display:flex;min-height:calc(100vh - 52px);background:#f7f8fa;color:#3a3f45;font-size:12px}
/* 左侧（白色浅色主题） */
.left-rail{width:190px;flex-shrink:0;background:#ffffff;border-right:1px solid #e8eaee;padding:12px 10px;display:flex;flex-direction:column}
.ws-tabs{display:flex;gap:4px;margin-bottom:14px}
.ws-tabs span{flex:1;text-align:center;padding:6px 0;border-radius:3px;background:#f0f2f5;color:#6a7078;font-size:11px;cursor:pointer;border:1px solid #e6e9ed}
.ws-tabs span.active{background:#35b57f;color:#fff;font-weight:700;border-color:#35b57f}
.rail-head{display:flex;justify-content:space-between;align-items:center;padding:0 4px;margin-bottom:8px}
.rail-label{color:#8a9098;font-size:11px}
.new-btn{color:#35b57f;font-size:11.5px;cursor:pointer;font-weight:600}
.rail-item{display:flex;align-items:center;gap:7px;padding:7px 9px;border-radius:3px;cursor:pointer;color:#4a5058;margin-bottom:2px;white-space:nowrap}
.rail-item:hover{background:#f0f2f5}
.rail-item.on{background:#35b57f;color:#fff;font-weight:600}
.rail-item em{margin-left:auto;font-style:normal;font-size:10px;color:#a8aeb6}
.rail-item.on em{color:#e6f7ef}
.fname{overflow:hidden;text-overflow:ellipsis}
.rail-foot{margin-top:auto;color:#9aa0a8;font-size:10.5px;padding:0 4px}
.rail-foot .bar{height:4px;background:#eceef1;border-radius:2px;margin-top:5px}
.rail-foot .bar i{display:block;height:100%;background:#35b57f;border-radius:2px}
/* 中间（白色浅色主题） */
.center{flex:1;min-width:0;padding:12px 18px;display:flex;flex-direction:column;background:#ffffff;color:#3a3f45;border-left:1px solid #eceef1;margin-left:-1px}
.cr-toolbar{display:flex;justify-content:space-between;align-items:center;margin-bottom:10px}
.tb-left{display:flex;align-items:center;gap:8px;flex:1}
.tb-ic{color:#9aa0a8;font-size:15px}
.cr-search{flex:1;max-width:320px;background:#f5f6f8;border:1px solid #e1e4e8;border-radius:4px;color:#2b2f33;padding:6px 10px;font-size:12px;outline:none}
.cr-search:focus{border-color:#35b57f;background:#fff}
.green-btn{background:#35b57f;border:none;color:#fff;padding:6px 14px;border-radius:3px;font-size:12px;cursor:pointer;font-weight:600}
.green-btn:hover{background:#2ea673}
/* 默认搜索首页（白色主题） */
.center.home{background:#fff;padding:0;flex-direction:column}
.center.home .filter-panel{order:-1;border-radius:0;border-left:none;border-right:none}
.center.home .search-home{flex:1}
.search-home{flex:1;display:flex;flex-direction:column;align-items:center;justify-content:center;min-height:calc(100vh - 150px);background:#fff;color:#30363d}
.sh-logo{display:flex;align-items:center;gap:14px;margin-bottom:36px}
.sh-mark{display:flex;align-items:flex-end;gap:3px;height:38px}
.sh-mark i{display:block;width:5px;border-radius:2px}
.sh-mark i:nth-child(1){height:22px;background:#00b48a}
.sh-mark i:nth-child(2){height:36px;background:#5ac2f0}
.sh-mark i:nth-child(3){height:28px;background:#f0b429}
.sh-mark i:nth-child(4){height:16px;background:#e05a5a}
.sh-name{font-size:17px;font-weight:800;line-height:1.05;letter-spacing:.5px;color:#2b3138}
.sh-search{display:flex;width:700px;max-width:94%;height:40px;margin-bottom:22px}
.sh-site{position:relative;width:132px;flex-shrink:0;display:flex;align-items:center;justify-content:space-between;gap:6px;border:1px solid #d8dce0;border-right:none;border-radius:3px 0 0 3px;background:#fff;color:#2b3138;font-size:14px;padding:0 12px 0 14px;cursor:pointer;user-select:none;z-index:20}
.sh-site:hover,.sh-site.open{border-color:#35b57f}
.sh-site.open{border-bottom-color:#fff}
.sh-site-cur{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.sh-site-caret{font-size:12px;color:#5a6168;transition:transform .18s}
.sh-site.open .sh-site-caret{transform:rotate(180deg);color:#26a174}
.sh-site-menu{position:absolute;left:-1px;top:calc(100% + 6px);min-width:168px;max-width:280px;max-height:340px;overflow-y:auto;margin:0;padding:6px 0;list-style:none;background:#fff;border:1px solid #e6e8ec;border-radius:4px;box-shadow:0 6px 20px rgba(28,35,45,.12);z-index:60}
.sh-site-menu li{padding:9px 18px;font-size:14px;line-height:20px;color:#2b3138;cursor:pointer;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;transition:background .12s}
.sh-site-menu li:hover{background:#f2f5f7}
.sh-site-menu li.on{color:#1f9a6d;background:#f0faf6;font-weight:600}
.sh-drop-enter-active,.sh-drop-leave-active{transition:opacity .12s ease,transform .12s ease}
.sh-drop-enter,.sh-drop-leave-to{opacity:0;transform:translateY(-4px)}
.sh-search input{flex:1;min-width:0;background:#fff;border:1px solid #d8dce0;border-right:none;color:#2b3138;padding:0 14px;font-size:13px;outline:none;border-radius:0}
.sh-search input::placeholder{color:#aeb4bd}
.sh-search input:focus{border-color:#35b57f}
.sh-search button{width:46px;background:#26a174;border:none;color:#fff;cursor:pointer;border-radius:0 3px 3px 0;font-size:16px}
.sh-search button:hover{background:#35b57f}
.sh-search .sh-agent-btn{width:auto;flex-shrink:0;margin-left:8px;display:inline-flex;align-items:center;gap:5px;padding:0 14px;background:#fff;border:1px solid #35b57f;border-radius:3px;color:#1f9a6d;font-size:13px;font-weight:600;white-space:nowrap;transition:all .15s}
.sh-search .sh-agent-btn i{font-size:14px}
.sh-search .sh-agent-btn:hover{background:#f0faf6}
.sh-search .sh-agent-btn.on{background:#26a174;border-color:#26a174;color:#fff;box-shadow:0 2px 10px rgba(38,161,116,.28)}
.sh-src-hint{font-size:11px;color:#9aa0a8;margin-top:16px;letter-spacing:.2px}
/* Agent 模式执行过程卡片 */
.agent-card{border:1px solid #cfeadd;background:#f6fcf9;border-radius:4px;padding:9px 12px;margin-bottom:10px}
.agent-head{display:flex;align-items:center;flex-wrap:wrap;gap:8px;font-size:12px}
.agent-tag{display:inline-flex;align-items:center;gap:4px;background:#26a174;color:#fff;font-size:11px;font-weight:600;padding:2px 8px;border-radius:2px;flex-shrink:0}
.agent-goal{color:#3a4048;max-width:340px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.agent-sum{margin-left:auto;color:#1f9a6d;font-weight:600}
.agent-steps{display:flex;flex-wrap:wrap;gap:6px 14px;margin-top:8px;padding-top:7px;border-top:1px dashed #d5ebe1}
.agent-step{display:flex;align-items:center;gap:5px;font-size:11px;color:#5a6168}
.agent-no{display:inline-flex;align-items:center;justify-content:center;width:15px;height:15px;border-radius:50%;background:#dff3ea;color:#1f9a6d;font-size:10px;font-weight:700;flex-shrink:0}
.agent-step b{color:#2b2f33;font-weight:600;white-space:nowrap}
.agent-detail{color:#7a828c}
.tb-ic-btn{cursor:pointer}.tb-ic-btn:hover{color:#35b57f}
/* 汽车高清图外搜结果 */
.ext-wrap{border:1px solid #e8eaee;border-radius:4px;background:#fff;margin-bottom:14px;padding:10px 12px 12px}
.ext-head{display:flex;flex-wrap:wrap;align-items:center;gap:10px;margin-bottom:10px}
.ext-title{font-size:13px;font-weight:700;color:#2b2f33}
.ext-sub{font-size:11px;font-weight:400;color:#8a9098;margin-left:8px}
.ext-srcs{display:flex;flex-wrap:wrap;gap:6px;margin-left:auto}
.ext-src{font-size:11px;padding:3px 9px;border:1px solid #dfe3e7;border-radius:12px;color:#5a6168;cursor:pointer;background:#fff;white-space:nowrap}
.ext-src:hover{border-color:#35b57f;color:#35b57f}
.ext-src.on{background:#35b57f;border-color:#35b57f;color:#fff}
.ext-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(168px,1fr));gap:12px 10px}
.ext-card{cursor:pointer;min-width:0}
.ext-thumb{position:relative;height:118px;background:#f2f3f5;border:1px solid #eceef1;border-radius:2px;overflow:hidden}
.ext-thumb img{width:100%;height:100%;object-fit:cover;display:block}
.ext-card:hover .ext-thumb{border-color:#35b57f;box-shadow:0 2px 10px rgba(53,181,127,.22)}
.ext-badge{position:absolute;top:5px;left:5px;background:rgba(26,30,38,.72);color:#fff;font-size:10px;padding:1px 6px;border-radius:2px}
.ext-res{position:absolute;right:5px;bottom:5px;background:rgba(38,161,116,.9);color:#fff;font-size:10px;padding:1px 5px;border-radius:2px}
.ext-name{font-size:11px;color:#4a5058;margin-top:5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.ext-box{padding:26px 0;text-align:center;color:#8a9098;font-size:12px;border:1px dashed #e0e3e7;border-radius:4px}
.ext-box.err{color:#c45656}
.ext-box a{color:#35b57f}
/* 高清图预览弹窗 */
.ext-dlg-head{display:flex;align-items:center;gap:8px;min-width:0;padding-right:24px}
.ext-dlg-badge{background:#35b57f;color:#fff;font-size:11px;padding:2px 8px;border-radius:2px;flex-shrink:0}
.ext-dlg-title{font-size:13px;font-weight:600;color:#2b2f33;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.ext-dlg-body{display:flex;gap:16px}
.ext-dlg-img{flex:1;min-width:0;background:#f5f6f8;border:1px solid #eceef1;border-radius:3px;display:flex;align-items:center;justify-content:center;height:460px;overflow:hidden}
.ext-dlg-img img{max-width:100%;max-height:100%;object-fit:contain;display:block}
.ext-dlg-meta{width:250px;flex-shrink:0;font-size:12px}
.m-row{display:flex;flex-direction:column;gap:3px;padding:7px 0;border-bottom:1px solid #f0f1f3;color:#8a9098}
.m-row b{color:#2b2f33;font-weight:600;word-break:break-all;font-size:11.5px}
.m-row b.m-hd{color:#2e9d6e}
.m-row b.m-url{font-weight:400;color:#5a6168;font-size:10.5px;max-height:54px;overflow:hidden}
.m-actions{display:flex;flex-wrap:wrap;gap:8px;margin-top:14px}
.m-actions a.green-btn{text-decoration:none;display:inline-flex;align-items:center;gap:4px}
.m-tip{margin-top:10px;font-size:10.5px;color:#a8aeb6;line-height:1.6}
/* 高级筛选面板 */
.filter-panel{background:#fff;border:1px solid #e8eaee;border-radius:4px;margin-bottom:12px;position:relative}
.fp-row{display:flex;align-items:center;flex-wrap:wrap;gap:8px;padding:7px 12px;border-bottom:1px solid #f0f1f3;font-size:11px;color:#5a6168;min-height:34px}
.fp-row:last-of-type{border-bottom:none}
.fp-dim{border-bottom:1px solid #e8eaee}
.fp-label{color:#8a9098;min-width:56px;flex-shrink:0}
.fp-row label{display:inline-flex;align-items:center;gap:3px;cursor:pointer;white-space:nowrap}
.fp-row input[type=checkbox]{accent-color:#35b57f;width:12px;height:12px;margin:0}
.fp-drop{cursor:pointer;display:inline-flex;align-items:center;gap:5px;padding:2px 3px 2px 7px;border:1px solid #d8dce1;border-radius:2px;background:#fff;white-space:nowrap}
.fp-drop:hover{border-color:#35b57f;color:#35b57f}
.fp-caret{display:inline-block;width:15px;height:15px;border-left:1px solid #d8dce1;position:relative;background:#fafbfc}
.fp-caret:after{content:'';position:absolute;left:5px;top:5px;border-left:3px solid transparent;border-right:3px solid transparent;border-top:4px solid #8a9098;transition:transform .15s}
.fp-caret.open:after{transform:rotate(180deg)}
.fp-fold-arrow{display:inline-flex;align-items:center;justify-content:center;width:17px;height:17px;border:1px solid #d8dce1;border-radius:2px;background:#fafbfc;color:#8a9098;cursor:pointer;font-size:11px}
.fp-fold-arrow:hover{border-color:#35b57f;color:#35b57f}
.fp-opt{cursor:pointer;padding:2px 8px;border-radius:3px;white-space:nowrap;color:#5a6168}
.fp-opt:hover{background:#f0f2f5}
.fp-opt.on{background:#35b57f;color:#fff}
.fp-dropdown{position:absolute;top:34px;left:180px;background:#fff;border:1px solid #e0e3e7;border-radius:4px;box-shadow:0 4px 14px rgba(0,0,0,.1);padding:10px;z-index:50;display:flex;flex-wrap:wrap;gap:6px;max-width:480px}
.fp-input,.fp-date,.fp-num{border:1px solid #dfe3e7;border-radius:3px;padding:4px 7px;font-size:11px;color:#3a3f45;outline:none}
.fp-input:focus,.fp-date:focus,.fp-num:focus{border-color:#35b57f}
.fp-num{width:64px}
.fp-date{width:112px}
.fp-color{width:30px;height:22px;padding:0;border:1px solid #dfe3e7;border-radius:3px;cursor:pointer}
.fp-sep{color:#b0b6bd}
.fp-dimlabel{color:#8a9098;margin-left:8px}
.fp-hint,.fp-hint-inline{color:#a8aeb6;font-size:10px}
.fp-toggle{margin-left:auto}
.fp-share-row{display:flex;justify-content:flex-end;padding:6px 12px;border-top:1px solid #e8eaee}
.vline{width:1px;height:14px;background:#dcdfe4;display:inline-block}
.chip-clear,.chip-more{color:#9aa0a8;font-size:11px;cursor:pointer;padding:0 4px}
.chip-clear:hover{color:#e05a5a}
.share-btn{background:#35b57f;color:#fff;padding:4px 14px;border-radius:3px;font-size:11.5px;cursor:pointer;font-weight:600}
.sub-row{display:flex;align-items:center;gap:16px;color:#8a9098;font-size:11px;margin-bottom:14px}
.sub-row .expand{cursor:pointer}
.sub-row .count{margin-left:auto;color:#a8aeb6}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:16px 14px;align-content:start;flex:1}
.cell{cursor:pointer}
.cell .thumb{position:relative;height:112px;background:#f2f3f5;border:1px solid #eceef1;border-radius:2px;overflow:hidden;display:flex;align-items:center;justify-content:center}
.cell.sel .thumb{outline:2px solid #35b57f;outline-offset:1px}
.thumb img{width:100%;height:100%;object-fit:cover;display:block}
.ph{font-size:36px;color:#fff}
.ft-video{width:100%;height:100%;display:flex;align-items:center;justify-content:center;background:linear-gradient(135deg,#7c5cff,#5ac2f0)}
.ft-audio{width:100%;height:100%;display:flex;align-items:center;justify-content:center;background:linear-gradient(135deg,#3b82f6,#1d4ed8)}
.ft-model{width:100%;height:100%;display:flex;align-items:center;justify-content:center;background:linear-gradient(135deg,#64748b,#334155)}
.ft-catpart{width:100%;height:100%;display:flex;align-items:center;justify-content:center;background:linear-gradient(135deg,#0ea5e9,#0369a1)}
.badge{position:absolute;top:6px;left:6px;background:#d6a41e;color:#1c1c1c;font-size:9px;font-weight:800;padding:2px 6px;border-radius:2px;letter-spacing:.5px}
.cell .name{color:#2b2f33;font-size:11.5px;margin-top:7px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.cell .meta{color:#9aa0a8;font-size:10px;margin-top:3px}
.empty{grid-column:1/-1;text-align:center;color:#a8aeb6;padding:60px 0}
/* 右侧（白色浅色主题） */
.right-panel{width:250px;flex-shrink:0;background:#ffffff;border-left:1px solid #e8eaee;padding:14px;overflow-y:auto}
.rp-title{font-size:13px;font-weight:700;color:#2b2f33;margin-bottom:10px}
.rp-chip{background:#f0f2f5;border:1px solid #e6e9ed;border-radius:3px;padding:6px 10px;color:#5a6168;font-size:11px;margin-bottom:14px}
.rp-block{color:#8a9098;font-size:11px;margin:14px 0 8px;border-bottom:1px solid #eceef1;padding-bottom:5px}
.rp-block .rp-add{cursor:pointer;float:right;color:#35b57f}
.rp-thumb{background:#f5f6f8;border:1px solid #eceef1;border-radius:3px;height:220px;display:flex;align-items:center;justify-content:center;margin-bottom:4px;overflow:hidden}
.rp-thumb img{width:100%;height:100%;object-fit:cover}
.rp-rows{margin:8px 0}
.rp-row{display:flex;justify-content:space-between;padding:5px 0;color:#8a9098;font-size:11px}
.rp-row b{color:#2b2f33;font-weight:600;max-width:150px;text-align:right;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.rp-tags{display:flex;flex-wrap:wrap;gap:5px;align-items:center}
.rp-tag{background:#eef7f3;border:1px solid #cdeadd;color:#2e9d6e;border-radius:3px;padding:2px 7px;font-size:10.5px}
.rp-tag i{cursor:pointer;color:#a8aeb6;margin-left:3px}
.rp-tag-input{background:transparent;border:none;border-bottom:1px dashed #dcdfe4;color:#2b2f33;font-size:10.5px;width:74px;padding:2px 0;outline:none}
.rp-desc{color:#5a6168;font-size:11px;line-height:1.7}
.rp-empty{color:#a8aeb6;text-align:center;margin-top:60px;line-height:2}
.rp-actions{display:flex;gap:6px;margin-top:16px}
.green-btn.sm{padding:5px 10px;font-size:11px}
.ghost-btn.sm,.danger-btn.sm{background:#fff;border:1px solid #dcdfe4;color:#5a6168;padding:5px 10px;border-radius:3px;font-size:11px;cursor:pointer}
.danger-btn.sm{color:#e05a5a;border-color:#f0c8c8}
.ghost-btn.sm:hover,.danger-btn.sm:hover{border-color:#35b57f;color:#35b57f}
/* 预览弹窗 */
.preview-body{display:flex;gap:16px;min-height:300px}
.pv-view{flex:1;background:#f0f1f7;display:flex;align-items:center;justify-content:center;overflow:hidden}
.pv-side{width:260px}
.pv-block{margin-bottom:18px;font-size:12px}
.pv-row{display:flex;justify-content:space-between;padding:6px 0;border-bottom:1px solid #f0f1f7;color:#86909c;margin-top:6px}
.mono{font-family:monospace;font-size:10px;word-break:break-all}
/* 右键菜单 */
.ctx-menu{position:fixed;z-index:9999;width:160px;background:#fff;border:1px solid #e1e4e8;border-radius:6px;box-shadow:0 6px 24px rgba(0,0,0,.14);padding:5px 0;animation:ctxIn .12s ease-out}
@keyframes ctxIn{from{opacity:0;transform:translateY(-4px)}to{opacity:1;transform:none}}
.ctx-item{padding:7px 14px;font-size:12px;color:#3a3f45;cursor:pointer;display:flex;align-items:center;gap:8px;white-space:nowrap}
.ctx-item i{font-size:13px;color:#8a9098}
.ctx-item:hover{background:#f0f7f4;color:#35b57f}
.ctx-item:hover i{color:#35b57f}
.ctx-sep{height:1px;background:#eceef1;margin:4px 0}
</style>
