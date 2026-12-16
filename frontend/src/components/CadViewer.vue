<template>
  <div class="cad-viewer" v-if="asset">
    <!-- 顶栏 -->
    <div class="cv-top">
      <div class="cv-title"><i class="el-icon-back" @click="$emit('close')"></i> {{ asset.name }}</div>
      <div class="cv-top-actions">
        <button class="cv-cloud-btn"><i class="el-icon-upload2"></i> 点云打开</button>
        <button class="cv-dl-btn" @click="download"><i class="el-icon-download"></i> 下载</button>
      </div>
    </div>
    <!-- 菜单行 -->
    <div class="cv-menus">
      <span class="cv-menu">视图 <em>Alt+V</em></span>
      <span class="cv-menu" :class="{on:selectMenuOn||selectMode!=='all'}" @click="toggleSelectMenu">选择<span class="cv-mode-tag" v-if="selectMode!=='all'">{{ selModeName }}</span> <em>Alt+S</em></span>
      <span class="cv-menu" :class="{on:measureMode}" @click="toggleMeasure">测量 <em>Alt+M</em></span>
      <span class="cv-menu" :class="{on:analysisMode}" @click="toggleAnalysis">分析 <em>Alt+A</em></span>
      <span class="cv-menu" :class="{on:meshState==='ready'||meshState==='converting'}" @click="loadRealMesh(true)">真实网格 <em>Alt+G</em></span>
      <span class="cv-menu" :class="{on:!!realSnap||snapLoading}" @click="loadRealSnap(false)">真实快照 <em>Alt+R</em></span>
      <!-- 选择模式下拉 -->
      <div class="cv-select-pop" v-show="selectMenuOn">
        <div class="sp-row">
          <button class="sp-item" :class="{on:selectMode==='all'}" @click="setSelectMode('all')"><i class="el-icon-box"></i><div>全部</div><em>A</em></button>
          <button class="sp-item" :class="{on:selectMode==='face'}" @click="setSelectMode('face')"><i class="el-icon-coin"></i><div>面</div><em>Shift+F</em></button>
          <button class="sp-item" :class="{on:selectMode==='edge'}" @click="setSelectMode('edge')"><i class="el-icon-minus"></i><div>边</div><em>E</em></button>
          <button class="sp-item" :class="{on:selectMode==='point'}" @click="setSelectMode('point')"><i class="el-icon-aim"></i><div>点</div><em>V</em></button>
        </div>
        <div class="sp-foot">选择模式</div>
      </div>
    </div>
    <!-- 工具行 -->
    <div class="cv-tools">
      <button class="cv-tool active-green" @click="cycleShade"><i class="el-icon-eleme"></i><div>{{ shadeLabel }}<em class="caret">▾</em></div><span class="hint">显示模式</span></button>
      <button class="cv-tool" :class="{on:sceneLightOpen}" @click="sceneLightOpen=!sceneLightOpen"><i class="el-icon-sunny"></i><div>场景光照</div></button>
      <button class="cv-tool" @click="fit"><i class="el-icon-full-screen"></i><div>适应窗口</div><span class="hint">F</span></button>
      <button class="cv-tool" :class="{on:partsMode}" @click="toggleParts"><i class="el-icon-s-grid"></i><div>零件 / 图层</div><span class="hint">{{ parts.length ? partsVisibleCount+' / '+parts.length+' 件' : '分件着色' }}</span></button>
      <button class="cv-tool" @click="resetView"><i class="el-icon-refresh"></i><div>重置视图</div><span class="hint">Home</span></button>
      <button class="cv-tool" :class="{on:viewCubeOn}" @click="viewCubeOn=!viewCubeOn"><i class="el-icon-cube"></i><div>ViewCube</div><span class="hint">视图操作</span></button>
      <button class="cv-tool" :class="{on:gridOn}" @click="toggleGrid"><i class="el-icon-menu"></i><div>栅格地板</div></button>
      <button class="cv-tool" :class="{on:sectionOn}" @click="toggleSectionPanel"><i class="el-icon-scissors"></i><div>动态断面</div></button>
      <button class="cv-tool" :class="{on:zebraOn}" @click="toggleZebra"><i class="el-icon-sort"></i><div>斑马纹</div></button>
      <button class="cv-tool" :class="{on:quadOn}" @click="toggleQuad"><i class="el-icon-s-grid"></i><div>曲面网格</div><span class="hint">方形</span></button>
      <button class="cv-tool" @click="isoView"><i class="el-icon-picture-outline"></i><div>设置轴测图</div></button>
      <div class="cv-wb-wrap">
        <button class="cv-tool" :class="{on:workbenchLayout!=='single'}" @click="workbenchMenu=!workbenchMenu"><i class="el-icon-menu"></i><div>工作窗视图<em class="caret">▾</em></div><span class="hint">{{ workbenchLabel }}</span></button>
        <div class="cv-wb-menu" v-show="workbenchMenu">
          <button v-for="l in workbenchLayouts" :key="l.v" :class="{on:workbenchLayout===l.v}" @click="setWorkbenchLayout(l.v)">
            <i :class="l.icon"></i><span>{{ l.label }}</span>
          </button>
        </div>
      </div>
    </div>
    <!-- 3D 视口 -->
    <div class="cv-viewport" ref="vp">
      <!-- 工作窗视图：每个子窗的视角标签 + 激活边框 -->
      <template v-if="workbenchLayout!=='single'">
        <div v-for="w in workbenchViews" :key="'wb'+w.id"
             v-show="wbenchMax<0 || wbenchMax===w.id"
             class="cv-wb-pane" :class="{active:workbenchActive===w.id, max:wbenchMax===w.id}"
             :style="wbPaneStyle(w.id)" @mousedown="setActiveView(w.id)" @dblclick="toggleMaxView(w.id)">
          <div class="cv-wb-tag" @mousedown.stop="cycleViewAngle(w.id)">{{ w.angle }} ▾</div>
        </div>
      </template>
      <div class="cv-hints">
        <div><b>旋转:</b> 鼠标左键</div>
        <div><b>平移:</b> Shift+鼠标左键</div>
        <div><b>缩放:</b> 鼠标滚轮</div>
      </div>
      <!-- 断面 / 剖切控制台（动态断面 + 视觉剖切 + 持久断面） -->
      <div v-if="sectionPanelOn" class="cv-analysis-panel cv-section-panel" :style="panelStyle('sec')">
        <div class="an-head" @mousedown="startPanelDrag($event,'sec')"><b>断面 / 剖切</b><i class="el-icon-close" @click="closeSectionPanel"></i></div>
        <div class="an-body">
          <div class="sec-row"><span>剖切轴</span>
            <div class="sec-axes">
              <button v-for="ax in ['X','Y','Z']" :key="ax" :class="{on:sectionAxis===ax}" @click="setSectionAxis(ax)">{{ ax }}</button>
            </div>
          </div>
          <div class="sec-row"><span>位置</span><b class="sec-val">{{ sectionPos.toFixed(1) }} mm</b></div>
          <input class="sec-range" type="range" :min="sectionMin" :max="sectionMax" step="0.5"
                 v-model.number="sectionPos" @input="onSectionDrag" @change="onSectionSettle"/>
          <div class="sec-row sec-actions">
            <button @click="flipSection"><i class="el-icon-sort"></i> 翻转</button>
            <button @click="resetSection"><i class="el-icon-refresh"></i> 复位</button>
          </div>
          <div class="sec-row"><span>显示</span>
            <div class="sec-chips">
              <button :class="{on:sectionShowLine}" @click="toggleSecShow('line')">线</button>
              <button :class="{on:sectionShowFace}" @click="toggleSecShow('face')">面</button>
              <button :class="{on:sectionShowFrame}" @click="toggleSecShow('frame')">平面框</button>
            </div>
          </div>
          <div class="sec-row"><span>模式</span>
            <div class="sec-chips">
              <button :class="{on:sectionClipOn}" @click="toggleSectionClip">视觉剖切</button>
              <button :class="{on:sectionPersist}" @click="togglePersist">持久断面</button>
            </div>
          </div>
          <p class="sec-tip">{{ sectionOutlineTris>0 ? ('截面轮廓 '+sectionOutlineTris+' 段') : '拖动滑块实时剖切；关掉「视觉剖切」只留截面线/面，模型不被切掉。' }}</p>
        </div>
      </div>
      <!-- 持久断面：面板收起后断面仍在，给个可见的"保持中"指示和一键还原入口 -->
      <div v-if="sectionOn && !sectionPanelOn && sectionPersist" class="cv-sec-badge"
           title="断面保持中：点文字重新打开面板，点 × 还原模型">
        <span @click="toggleSectionPanel"><i class="el-icon-scissors"></i> 断面保持中 · 调整</span>
        <i class="el-icon-close" @click="disableSection"></i>
      </div>
      <!-- 斑马纹控制台（横向 / 纵向 / 三向） -->
      <div v-if="zebraOn" class="cv-analysis-panel cv-zebra-panel" :style="panelStyle('zebra')">
        <div class="an-head" @mousedown="startPanelDrag($event,'zebra')"><b>斑马纹</b><i class="el-icon-close" @click="toggleZebra"></i></div>
        <div class="an-body">
          <div class="sec-row"><span>方向</span>
            <div class="sec-chips">
              <button :class="{on:zebraDir==='u'}" @click="setZebraDir('u')">横向 U</button>
              <button :class="{on:zebraDir==='v'}" @click="setZebraDir('v')">纵向 V</button>
              <button :class="{on:zebraDir==='tri'}" @click="setZebraDir('tri')">三向</button>
            </div>
          </div>
          <div class="sec-row"><span>密度</span><b class="sec-val">{{ zebraFreq }}</b></div>
          <input class="sec-range" type="range" min="6" max="48" step="1"
                 v-model.number="zebraFreq" @input="updateZebra"/>
          <div class="sec-row"><span>粗细</span><b class="sec-val">{{ zebraWidth }}%</b></div>
          <input class="sec-range" type="range" min="5" max="95" step="1"
                 v-model.number="zebraWidth" @input="updateZebra"/>
          <p class="sec-tip">条纹在接缝处断开=曲面不连续，转折=曲率突变。三向同时给横向、纵向与斜向三组条纹；粗细调亮带占比。</p>
        </div>
      </div>
      <div v-if="sceneLightOpen" class="cv-analysis-panel cv-scene-light-panel" :style="panelStyle('light')">
        <div class="an-head" @mousedown="startPanelDrag($event,'light')"><b>场景光照</b><div class="sl-head-actions" @mousedown.stop>
          <button @click="undoSceneLight">撤销</button><button @click="resetSceneLightType">恢复</button>
          <button @click="resetSceneLights">恢复默认</button><i class="el-icon-close" @click="sceneLightOpen=false"></i>
        </div></div>
        <div class="an-body sl-body">
          <div class="sl-types">
            <button v-for="t in sceneLightTypes" :key="t.id" :class="{on:sceneLightType===t.id}" @click="sceneLightType=t.id">
              <i :class="sceneLights[t.id].enabled?'el-icon-success':'el-icon-remove-outline'"></i>{{ t.label }}
            </button>
          </div>
          <div class="sl-row"><span>开启</span><input type="checkbox" v-model="activeSceneLight.enabled" @pointerdown="captureSceneLightUndo" @change="applySceneLights"/></div>
          <div class="sl-row"><span>强度</span><input class="sl-range" type="range" min="0" max="20" step="0.05" v-model.number="activeSceneLight.intensity" @pointerdown="captureSceneLightUndo" @input="applySceneLights"/><b>{{ activeSceneLight.intensity.toFixed(2) }}</b></div>
          <div class="sl-row"><span>颜色</span><input class="sl-color" type="color" v-model="activeSceneLight.color" @pointerdown="captureSceneLightUndo" @input="applySceneLights"/></div>
          <div class="sl-row"><span>方位角</span><input class="sl-range" type="range" min="-180" max="180" step="1" v-model.number="activeSceneLight.azimuth" @pointerdown="captureSceneLightUndo" @input="applySceneLights"/><b>{{ activeSceneLight.azimuth }}</b></div>
          <div class="sl-row"><span>俯仰</span><input class="sl-range" type="range" min="-85" max="85" step="1" v-model.number="activeSceneLight.elevation" @pointerdown="captureSceneLightUndo" @input="applySceneLights"/><b>{{ activeSceneLight.elevation }}</b></div>
        </div>
      </div>
      <div v-if="quadOn" class="cv-quad-tip">
        <span>方形网格 · NURBS 等参线近似</span>
        <em>按曲面片拟合，非原始控制网</em>
      </div>
      <div class="cv-format" v-if="formatTag">{{ formatTag }}</div>
      <div class="cv-sel-tip" v-if="selectInfo"><i class="el-icon-aim"></i> {{ selectInfo }}</div>
      <!-- 专有 CAD 解析等待态：只显示进度，不再画占位零件 -->
      <div class="cv-mesh-banner" key="cv-pending" v-if="pending">
        <div class="mb-row"><i class="el-icon-loading"></i><b>正在解析并渲染 3D 模型…</b><em>已用时 {{ meshSec }}s</em></div>
        <div class="mb-prog"><b></b></div>
        <div class="mb-sub">{{ engineLabel }} 正在把 {{ extLabel }} 转换为可交互网格 · 大文件首次打开约 1–3 分钟，完成后自动切换为可实时旋转 / 缩放 / 测量 / 分析的 3D 模型</div>
      </div>
      <div class="cv-mesh-banner err" key="cv-mesh-fail" v-else-if="meshState==='failed' && !meshTri">
        <div class="mb-row"><i class="el-icon-warning-outline"></i><b>{{ ext()==='wire'?'Alias 曲面网格未能生成':'真实几何转换未成功' }}</b></div>
        <div class="mb-sub">{{ ext()==='wire'?'Alias 原生细分未能生成可显示网格；已完成渲染尝试后才显示此错误。':'该文件可能不含可导出几何，或本机 '+engineLabel+' 未就绪' }}</div>
        <div class="mb-acts">
          <button class="mb-btn primary" @click="retryMesh">重试转换</button>
          <button class="mb-btn" v-if="ext()!=='wire'" @click="loadRealSnap(false)">查看 eDrawings 快照</button>
        </div>
      </div>
      <!-- ViewCube -->
      <div class="cv-cube-wrap" key="cv-cube-wrap" v-show="viewCubeOn">
        <div class="cv-cube" ref="cube" :style="cubeT ? {transform:cubeT} : null">
          <div class="cf top" @click="snap('top')">TOP</div>
          <div class="cf bottom" @click="snap('bottom')">BOTTOM</div>
          <div class="cf front" @click="snap('front')">FRONT</div>
          <div class="cf back" @click="snap('back')">BACK</div>
          <div class="cf left" @click="snap('left')">LEFT</div>
          <div class="cf right" @click="snap('right')">RIGHT</div>
          <!-- 12 条棱（两面交界面）每条都有蓝色旋转柄，每条棱由两块互相垂直的柄板组成
               （各贴在一个相邻面的平面上），这样从任何一面正看过去，该面四条边都有柄；
               单击 → 切到该两面的 45° 平分视角；拖动 → 旋转（竖棱/深棱绕竖轴，横棱绕横轴） -->
          <div v-for="b in cubeBars" :key="b.key" :class="['cbar','bar-'+b.axis]"
               :style="{transform:b.tf}"
               :title="'两面视角：' + b.label + ' · 拖动旋转'"
               @mousedown.prevent="startEdgeDrag($event, b)"></div>
        </div>
        <div class="cv-axis"><i class="ax-z"></i><i class="ax-x"></i><i class="ax-y"></i></div>
      </div>
      <!-- 测量标注层：全部用 SVG 在屏幕空间绘制（尺寸界线 + 箭头 + 数值）
           —— 端点不再画 3D 实体球/方块，改为工程图式的小刻度线 -->
      <div v-if="measureMode" class="cv-measure-layer">
        <svg class="cv-anno">
          <!-- 已完成的测量 -->
          <g v-for="(m,i) in measures" :key="'anno'+i" v-show="!m.hidden">
            <template v-if="m.sp && m.sp.length">
              <polyline v-if="m.sp.length>1" :points="ptsStr(m.sp)"
                        fill="none" stroke="#1fae59" stroke-width="1.4" stroke-linejoin="round"/>
              <!-- 距离：两端箭头 -->
              <polygon v-for="(a,j) in (m.ar||[])" :key="'ar'+j" :points="a" fill="#1fae59"/>
              <!-- 端点刻度线 / 十字 -->
              <line v-for="(t,j) in (m.xt||[])" :key="'xt'+j"
                    :x1="t[0]" :y1="t[1]" :x2="t[2]" :y2="t[3]"
                    stroke="#1fae59" stroke-width="1.4" stroke-linecap="round"/>
            </template>
          </g>
          <!-- 草稿：已选点连线 -->
          <polyline v-if="draftSp.length>1" :points="ptsStr(draftSp)"
                    fill="none" stroke="#1fae59" stroke-width="1.2" stroke-dasharray="5 4"/>
          <!-- 预览：起点 → 当前捕捉点 -->
          <polyline v-if="previewSp" :points="ptsStr(previewSp)"
                    fill="none" stroke="#1fae59" stroke-width="1.2" stroke-dasharray="5 4"/>
          <!-- 悬停捕捉：命中的棱边整条高亮（蓝色），让人看清选中的是哪条线 -->
          <line v-if="hoverEdgeSp" :x1="hoverEdgeSp[0].x" :y1="hoverEdgeSp[0].y"
                :x2="hoverEdgeSp[1].x" :y2="hoverEdgeSp[1].y"
                stroke="#2f6cf0" stroke-width="1.8" stroke-opacity=".92"/>
          <!-- 悬停捕捉点：蓝色小十字 + 类型提示 -->
          <g v-if="hoverSp">
            <line :x1="hoverSp.x-5.5" :y1="hoverSp.y" :x2="hoverSp.x+5.5" :y2="hoverSp.y"
                  stroke="#2f6cf0" stroke-width="1.4"/>
            <line :x1="hoverSp.x" :y1="hoverSp.y-5.5" :x2="hoverSp.x" :y2="hoverSp.y+5.5"
                  stroke="#2f6cf0" stroke-width="1.4"/>
            <text :x="hoverSp.x+9" :y="hoverSp.y-8" class="hv-kind">{{ hoverKindLabel }}</text>
          </g>
        </svg>
        <div v-for="(m,i) in measures" :key="'label'+i" v-show="!m.hidden && m.sp && m.sp.length && m.sx!=null"
             class="cv-measure-label" :style="{left:m.sx+'px',top:m.sy+'px'}">{{ m.text }}</div>
        <div v-if="previewText && previewPx" class="cv-measure-label preview"
             :style="{left:previewPx.x+'px',top:previewPx.y+'px'}">{{ previewText }}</div>
      </div>
      <!-- 测量面板：对齐 CATIA「测量间距」对话框（选择模式1/2 + 计算模式 + 结果 + 保持测量） -->
      <div v-if="measureMode" class="cv-analysis-panel cv-measure-panel" :style="panelStyle('meas')">
        <div class="an-head" @mousedown="startPanelDrag($event,'meas')"><b>测量间距</b><i class="el-icon-close" @click="toggleMeasure"></i></div>
        <div class="an-body mp-body">
          <div class="mp-field"><label>选择模式 1</label>
            <select v-model="selMode1"><option v-for="m in selModes" :key="m.v" :value="m.v">{{ m.label }}</option></select>
          </div>
          <div class="mp-field"><label>选择模式 2</label>
            <select v-model="selMode2"><option v-for="m in selModes" :key="m.v" :value="m.v">{{ m.label }}</option></select>
          </div>
          <div class="mp-field"><label>计算模式</label>
            <select v-model="calcMode" @change="onCalcModeChange"><option v-for="c in calcModes" :key="c.v" :value="c.v">{{ c.label }}</option></select>
          </div>
          <div class="mp-sep">结果</div>
          <div class="mp-res">
            <div><span>选择 1</span><b>{{ resSel1 || '—' }}</b></div>
            <div><span>选择 2</span><b>{{ resSel2 || '—' }}</b></div>
            <div><span>最小距离</span><b :class="{hi:!!resDist}">{{ resDist || '—' }}</b></div>
            <div><span>角度</span><b>{{ resAngle || '—' }}</b></div>
          </div>
          <label class="mp-chk">
            <span class="mp-box"><input type="checkbox" v-model="measKeep"/><i class="el-icon-check"></i></span>
            保持测量
          </label>
          <label class="mp-chk">
            <span class="mp-box"><input type="checkbox" v-model="measOnlyShow"/><i class="el-icon-check"></i></span>
            只测量显示
          </label>
        </div>
        <p class="sec-tip">{{ measureHint || defaultMeasureHint }}</p>
        <div class="mp-actions">
          <button class="mp-btn" @click="measureCancel">取消</button>
          <button class="mp-btn ok" @click="measureConfirm">确定</button>
        </div>
        <div class="mp-mini" v-if="measures.length">
          <span v-for="(m,i) in measures" :key="i" class="mp-mini-item"
                :class="{act:i===measures.length-1}" :title="m.detail||m.text">{{ m.text }}</span>
        </div>
      </div>
      <!-- 分析面板 -->
      <div v-if="analysisMode" class="cv-analysis-panel" :style="panelStyle('ana')">
        <div class="cmp-head" @mousedown="startPanelDrag($event,'ana')"><b>模型分析</b><span class="cmp-close" @click="toggleAnalysis">退出 ×</span></div>
        <div v-if="analysis" class="an-body">
          <div class="an-group"><div class="an-gt">几何统计</div>
            <div class="an-row"><span>顶点数</span><b>{{ analysis.verts.toLocaleString() }}</b></div>
            <div class="an-row"><span>三角面数</span><b>{{ analysis.tris.toLocaleString() }}</b></div>
            <div class="an-row"><span>网格对象</span><b>{{ analysis.meshes }}</b></div>
          </div>
          <div class="an-group"><div class="an-gt">包围盒尺寸</div>
            <div class="an-row"><span>长 X</span><b>{{ fmt(analysis.size.x) }} mm</b></div>
            <div class="an-row"><span>宽 Y</span><b>{{ fmt(analysis.size.y) }} mm</b></div>
            <div class="an-row"><span>高 Z</span><b>{{ fmt(analysis.size.z) }} mm</b></div>
          </div>
          <div class="an-group"><div class="an-gt">物理属性</div>
            <div class="an-row"><span>表面积</span><b>{{ fmt(analysis.area) }} mm²</b></div>
            <div class="an-row"><span>体积</span><b>{{ fmt(analysis.volume) }} mm³</b></div>
            <div class="an-row"><span>质心</span><b class="an-mono">{{ fmt(analysis.center.x) }}, {{ fmt(analysis.center.y) }}, {{ fmt(analysis.center.z) }}</b></div>
          </div>
          <div class="an-note"><i class="el-icon-info"></i> {{ isProxy ? '代理几何数据，仅供演示' : (analysis.zUp ? '按原始 CAD 坐标（Z 向上）计算，单位 mm' : '基于模型三角网格计算，单位 mm') }}</div>
          <button class="an-export" @click="exportReport"><i class="el-icon-download"></i> 导出分析报告</button>
        </div>
        <div v-else class="cmp-empty">模型解析中…</div>
      </div>
      <!-- 零件 / 图层面板：连通块分件树 + 逐件着色/隐藏 + 材质外观 -->
      <div v-if="partsMode" class="cv-parts-panel" :style="panelStyle('parts')">
        <div class="cmp-head" @mousedown="startPanelDrag($event,'parts')"><b>零件 / 图层</b><span class="cmp-close" @click="toggleParts">收起 ×</span></div>

        <div class="pp-look">
          <div class="pp-row"><span class="pp-lb">材质</span>
            <div class="pp-chips">
              <button v-for="(m,k) in matPresets" :key="k" :class="{on:matPreset===k}" @click="setPreset(k)">
                <i :style="{background:hx(m.color)}"></i>{{ m.label }}
              </button>
            </div>
          </div>
          <div class="pp-row"><span class="pp-lb">配色</span>
            <div class="pp-chips">
              <button :class="{on:partColorMode==='auto'}" @click="setColorMode('auto')">自动分件色</button>
              <button :class="{on:partColorMode==='single'}" @click="setColorMode('single')">统一颜色</button>
            </div>
          </div>
        </div>

        <div class="pp-bar">
          <span class="pp-state">{{ partsStateLabel }}</span>
          <span class="pp-auto" v-if="naming" :title="namingTip">自动识别</span>
          <span class="cmp-link" @click="showAllParts">全部显示</span>
          <span class="cmp-link" @click="hideAllParts">全部隐藏</span>
        </div>

        <div class="pp-search">
          <input v-model="partSearch" placeholder="搜索名称 / 编号 / 面数（如 轮胎、12）"/>
          <span class="cmp-link" v-if="partSearch" @click="partSearch=''">清除</span>
        </div>

        <div class="pp-list">
          <div v-for="r in partRows" :key="r.key" class="pp-item"
               :class="{off:r.hidden, sel:partSel===r.key}">
            <i class="pp-eye el-icon-view" :title="r.hidden?'显示':'隐藏'" @click.stop="togglePartRow(r)"></i>
            <input class="pp-color" type="color" :value="r.colorHex"
                   :title="'单独上色：'+r.name" @input="setPartColor(r,$event.target.value)"/>
            <input v-if="renameKey===r.key" class="pp-rename" ref="renameInput" v-model="renameDraft"
                   maxlength="60" @keydown.enter.prevent="commitRename(r)" @keydown.esc.stop.prevent="cancelRename()"
                   @blur="commitRename(r)" @click.stop/>
            <span v-else class="pp-name" :title="r.name+' · 单击隔离 / 双击聚焦 / 铅笔改名'"
                  @click="selectPartRow(r)" @dblclick="focusPartRow(r)">{{ r.name }}</span>
            <i v-if="r.kind==='part'" class="pp-edit el-icon-edit-outline"
               :title="'重命名（F2）'" @click.stop="startRename(r)"></i>
            <span class="pp-meta">{{ r.count.toLocaleString() }} 面</span>
          </div>
          <div class="pp-empty" v-if="!partRows.length">
            {{ partsState==='loading' ? '正在读取分件数据…' : (partsState==='failed' ? partsError||'分件失败' : '暂无分件数据') }}
          </div>
        </div>

        <div class="pp-prog" v-if="partsBuild">
          <b :style="{width:(partsBuild.done/Math.max(1,partsBuild.total)*100)+'%'}"></b>
          <em>正在构件 {{ partsBuild.done }} / {{ partsBuild.total }}</em>
        </div>
        <div class="pp-foot">
          <span class="pf-tip">单击=隔离 · 双击=聚焦 · 铅笔/F2=改名</span>
          <span class="cmp-link" @click="clearPartColors">清除单件色</span>
          <span class="cmp-link" v-if="renamedCount" @click="resetPartNames">重置名称</span>
          <span class="cmp-link" @click="loadParts(true)" v-if="partsState!=='loading'">重新拆分</span>
        </div>
      </div>
      <div class="cv-loading" v-if="loading">模型解析中…</div>
      <div class="cv-snap" v-if="realSnap || snapLoading">
        <div class="cv-snap-bar">
          <b>{{ engineLabel }} 真实渲染</b><span class="cv-snap-sub" v-if="realSnap">· 本机 {{ engineLabel }} 生成，非代理几何</span>
          <span class="cv-snap-acts">
            <i class="el-icon-refresh" title="重新渲染" @click="loadRealSnap(true)"></i>
            <i class="el-icon-close" title="关闭" @click="realSnap=null"></i>
          </span>
        </div>
        <img v-if="realSnap" :src="realSnap"/>
        <div v-else class="cv-snap-load">{{ engineLabel }} 渲染中…{{ ext()==='wire' ? '（Alias 几何解析，大文件可能需要 1–3 分钟）' : '（大装配体可能需要 1–3 分钟）' }}</div>
      </div>
    </div>
  </div>
</template>

<script>
import * as THREE from 'three'
import { mergeVertices, mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js'
import { STLLoader } from 'three/examples/jsm/loaders/STLLoader.js'
import { OBJLoader } from 'three/examples/jsm/loaders/OBJLoader.js'
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js'
import { PLYLoader } from 'three/examples/jsm/loaders/PLYLoader.js'
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js'

const CAT_EXT = ['catpart','catproduct','catshape','prt']
const PROPRIETARY_EXT = CAT_EXT.concat(['wire'])
const MODEL_EXT = ['stl','obj','gltf','glb','ply']
/* 逐条显示的零件上限：超过则其余小件合并成「碎片」一行，保证列表与 draw call 都可控 */
const MAX_INDIV = 300
const FORMAT_LABEL = { stl:'STL 实体网格', obj:'OBJ 网格', gltf:'glTF 场景', glb:'glTF 二进制', ply:'PLY 点云/网格',
  wire:'WIRE 线框(Alias 专有)', catpart:'CATPart 专有格式' }
const DEFAULT_SCENE_LIGHTS = {
  key:{enabled:true,intensity:3,color:'#fff3df',azimuth:-45,elevation:58},
  fill:{enabled:true,intensity:.9,color:'#c9d8ff',azimuth:135,elevation:22},
  rim:{enabled:true,intensity:1.15,color:'#fff7e8',azimuth:155,elevation:38},
  head:{enabled:true,intensity:.45,color:'#ffffff',azimuth:0,elevation:0},
  ambient:{enabled:true,intensity:.85,color:'#e9edf5',azimuth:0,elevation:90}
}

export default {
  name: 'CadViewer',
  props: { asset: Object, fileUrl: Function },
  data(){ return { shadeMode:1, quadOn:false, quadStride:12, quadStrides:[32,12,4], viewCubeOn:true, gridOn:true, loading:true, isProxy:false,
    /* 工作窗视图：把视口分成多个独立子窗口，每个有自己的相机/视角。
       layout='single'|'h2'|'v2'|'quad'|'three'；active=当前活动子窗索引 */
    workbenchLayout:'single', workbenchActive:0, workbenchMenu:false, wbenchMax:-1, workbenchAngles:[],
    workbenchLayouts:[
      {v:'single',label:'单窗口',icon:'el-icon-document'},
      {v:'h2',label:'水平分割',icon:'el-icon-bottom'},
      {v:'v2',label:'垂直分割',icon:'el-icon-right'},
      {v:'quad',label:'四工作窗',icon:'el-icon-grid'},
      {v:'three',label:'三工作窗',icon:'el-icon-menu'}],
    shadeLabels:['线框','着色+线框','着色','半透明'], formatTag:'', measureMode:false, measures:[], analysisMode:false, analysis:null,
    /* 断面 / 剖切：裁剪平面 X/Y/Z + 位置(mm) + 方向
       showLine=真实截面轮廓线（网格∩平面），showFace=stencil 填充的断面实体，
       showFrame=平面边框参考，clipOn=视觉剖切（把一半模型裁掉），persist=退出后保留 */
    sectionPanelOn:false, sectionOn:false, sectionAxis:'X', sectionPos:0,
    sectionMin:-1000, sectionMax:1000, sectionFlip:false,
    sectionShowLine:true, sectionShowFace:true, sectionShowFrame:false,
    sectionClipOn:true, sectionPersist:true, sectionOutlineTris:0,
    /* 斑马纹：按法线生成明暗条带，检查曲面连续性；支持横向/纵向/三向 + 粗细 */
    zebraOn:false, zebraDir:'u', zebraFreq:12, zebraWidth:50,
    sceneLightOpen:false, sceneLightType:'key', sceneLightUndo:null,
    sceneLightTypes:[{id:'key',label:'主光'},{id:'fill',label:'辅光'},{id:'rim',label:'轮廓光'},{id:'head',label:'头灯'},{id:'ambient',label:'环境光'}],
    sceneLights:JSON.parse(JSON.stringify(DEFAULT_SCENE_LIGHTS)),
    meshTol:0,
    /* 零件 / 图层：parts 只放 UI 需要的数据（不含 three 对象，避免深层响应式代理 Object3D） */
    partsMode:false, parts:[], partsState:'idle', partsError:'', partsCost:0, partSearch:'', partSel:'',
    partsBuild:null, matPreset:'white', partColorMode:'auto',
    /* 服务端返回的自动识别结果摘要 {mode, named, semantic} */ naming:null,
    /* 零件改名：renameKey=正在编辑的行 key，partNameMap=已保存的自定义名（id → 名字） */
    renameKey:'', renameDraft:'', partNameMap:{},
    fragCount:0, fragFaces:0, fragHidden:false, fragColor:null,
    matPresets:{
      white :{ label:'白模',   color:0xf6f8fb, metalness:.05, roughness:.42, envInt:.55 },
      matte :{ label:'哑光灰', color:0xb9bec7, metalness:.02, roughness:.85, envInt:.40 },
      silver:{ label:'金属银', color:0xd8dce3, metalness:.88, roughness:.20, envInt:1.15 },
      red   :{ label:'车漆红', color:0xc01f2b, metalness:.55, roughness:.26, envInt:1.05 },
      blue  :{ label:'车漆蓝', color:0x1c4fa6, metalness:.55, roughness:.26, envInt:1.05 },
      black :{ label:'车漆黑', color:0x1b1e23, metalness:.62, roughness:.30, envInt:1.10 }
    },
    realSnap:null, snapLoading:false, meshState:'idle', meshTri:0, meshSec:0, cubeT:'',
    /* ViewCube 的 12 条棱 = 两面交界面，每条都挂着同款蓝色旋转柄，
       各自对应一个独立视角（两面法线平分方向）。pos 是棱中心在立方体局部坐标里的位置
       （半边 22px，外扩 0.6px 避免与面共面 z-fighting）；axis：v=沿竖轴Y，h=沿横轴X，d=沿进深Z */
    cubeEdges:[
      { cls:'e-fr', axis:'v', pos:[ 22.6,    0,  22.6], faces:['front','right'],   label:'FRONT + RIGHT'   },
      { cls:'e-fl', axis:'v', pos:[-22.6,    0,  22.6], faces:['front','left'],    label:'FRONT + LEFT'    },
      { cls:'e-br', axis:'v', pos:[ 22.6,    0, -22.6], faces:['back','right'],    label:'BACK + RIGHT'    },
      { cls:'e-bl', axis:'v', pos:[-22.6,    0, -22.6], faces:['back','left'],     label:'BACK + LEFT'     },
      { cls:'e-ft', axis:'h', pos:[   0,  -22.6,  22.6], faces:['front','top'],    label:'FRONT + TOP'     },
      { cls:'e-fb', axis:'h', pos:[   0,   22.6,  22.6], faces:['front','bottom'], label:'FRONT + BOTTOM'  },
      { cls:'e-bt', axis:'h', pos:[   0,  -22.6, -22.6], faces:['back','top'],     label:'BACK + TOP'      },
      { cls:'e-bb', axis:'h', pos:[   0,   22.6, -22.6], faces:['back','bottom'],  label:'BACK + BOTTOM'   },
      { cls:'e-tr', axis:'d', pos:[ 22.6, -22.6,    0], faces:['top','right'],     label:'TOP + RIGHT'     },
      { cls:'e-tl', axis:'d', pos:[-22.6, -22.6,    0], faces:['top','left'],      label:'TOP + LEFT'      },
      { cls:'e-dr', axis:'d', pos:[ 22.6,  22.6,    0], faces:['bottom','right'],  label:'BOTTOM + RIGHT'  },
      { cls:'e-dl', axis:'d', pos:[-22.6,  22.6,    0], faces:['bottom','left'],   label:'BOTTOM + LEFT'   }
    ],
    selectMenuOn:false, selectMode:'all', selectInfo:'',
    /* 测量工具（对齐参考站 CadViewer MeasurementModal） */
    measureTool:'distance',
    measureTools:[
      {v:'distance', label:'距离'},
      {v:'area', label:'区域'},
      {v:'point', label:'点（全局坐标）'},
      {v:'modelpoint', label:'点（模型坐标）'},
      {v:'points', label:'多个点（全局）'},
      {v:'modelpoints', label:'多点（模型）'},
      {v:'path', label:'路径长度'},
      {v:'angle', label:'角度'}
    ],
    /* 测量：对齐 CATIA「测量间距」——两个选择模式 + 计算模式 + 保持测量 */
    selMode1:'any', selMode2:'any',
    selModes:[
      {v:'any',label:'任何几何图形'},
      {v:'pick',label:'拾取点'},
      {v:'point',label:'仅限点'},
      {v:'edge',label:'仅限边线'},
      {v:'surface',label:'仅限曲面'},
      {v:'product',label:'仅限产品'},
      {v:'part',label:'仅限零件'},
      {v:'intersect',label:'相交'},
      {v:'arclimit',label:'边缘限制'},
      {v:'arc',label:'弧中心'},
      {v:'coord',label:'坐标'}],
    calcMode:'dist',
    calcModes:[
      {v:'dist',label:'最小距离'},
      {v:'angle',label:'角度'},
      {v:'point',label:'坐标'},
      {v:'area',label:'区域面积'},
      {v:'path',label:'路径长度'},
      {v:'points',label:'多点'}],
    measKeep:true, measOnlyShow:false,
    snapMode:'auto', snapModes:[
      {v:'auto',label:'自动（端点 / 边）'},
      {v:'vertex',label:'仅端点'},
      {v:'edge',label:'仅棱边'},
      {v:'center',label:'三角面中心'},
      {v:'none',label:'自由（面上点）'}],
    shiftAlign:'', /* '' | 'h' | 'v'：按住 Shift 时的水平/垂直约束提示 */
    draftPts:[], draftWorld:[], measureHint:'',
    /* 屏幕空间标注数据（每帧由 3D 投影刷新） */
    draftSp:[], previewSp:null, previewText:'', previewPx:null,
    hoverSp:null, hoverEdgeSp:null, hoverKindLabel:'' } },
  computed:{
    shadeLabel(){ return this.shadeLabels[this.shadeMode] },
    workbenchLabel(){ const l=this.workbenchLayouts.find(x=>x.v===this.workbenchLayout); return l?l.label:'单窗口' },
    workbenchViews(){
      const map={single:['Perspective'],h2:['Perspective','Front'],v2:['Perspective','Right'],
        quad:['Perspective','Front','Right','Top'],three:['Perspective','Front','Right']};
      const def=map[this.workbenchLayout]||['Perspective'];
      const src=(this.workbenchAngles.length===def.length)?this.workbenchAngles:def;
      return src.map((a,i)=>({id:i,angle:a}));
    },
    activeSceneLight(){ return this.sceneLights[this.sceneLightType]||this.sceneLights.key },
    /* 当前拾取粒度：显示在「选择」菜单上，避免误以为点一下就是选面 */
    selModeName(){ return {all:'全部', face:'面', edge:'边', point:'点'}[this.selectMode]||'全部' },
    engineLabel(){ return this.ext()==='wire' ? 'Alias' : 'eDrawings' },
    /* 把 12 条棱展开成 24 块柄板：每条棱两块，各贴在一个相邻面的平面上。
       原因是柄板是"平面"——只贴一面时，正看另一面有两条边会看不到柄（侧视厚度为 0）。
       每块板的 transform = 平移到棱心 + 绕"该面法线"自转（把长轴转到棱的方向）+ 朝向该面。
       CSS 变换从右往左生效，所以朝向写在最后、法线自转写在最前，面内自转写在中间。 */
    cubeBars(){
      const FR={ front:'', back:'rotateY(180deg)', right:'rotateY(90deg)', left:'rotateY(-90deg)',
                 top:'rotateX(90deg)', bottom:'rotateX(-90deg)' };
      const out=[];
      (this.cubeEdges||[]).forEach(e=>{
        const [x,y,z]=e.pos||[0,0,0];
        const T=`translate3d(${x}px,${y}px,${z}px)`;
        (e.faces||[]).forEach(f=>{
          let pre='', post='';            // pre: 绕面法线自转（写在最左）；post: 面内自转
          if(f==='front'||f==='back'){ if(e.axis==='h') post=' rotateZ(90deg)' }
          else if(f==='left'||f==='right'){ if(e.axis==='d') pre=' rotateX(90deg)' }
          else { if(e.axis==='h') pre=' rotateY(90deg)' }
          out.push({ key:e.cls+'-'+f, axis:e.axis, tf:T+pre+' '+(FR[f]||'')+post,
                     faces:e.faces, label:e.label });
        });
      });
      return out;
    },
    /* 专有格式尚未拿到真实网格时，显示解析等待态（不渲染占位零件） */
    pending(){
      return this.isProprietary(this.ext()) && !this.meshTri && this.meshState!=='failed';
    },
    extLabel(){ return (FORMAT_LABEL[this.ext()]||'专有 CAD').split(' ')[0] },
    defaultMeasureHint(){
      return ({ distance:'在图形中选择两个点作为距离。',
        area:'选择点序列，双击或按 Esc 完成区域。',
        point:'选择一个点，读取全局坐标。',
        modelpoint:'选择一个点，读取模型坐标（mm）。',
        points:'选择多个点，双击或按 Esc 完成。',
        modelpoints:'选择多个点，双击或按 Esc 完成。',
        path:'依次点击路径点，双击或按 Esc 完成，读取路径长度。',
        angle:'依次选择三个点（第二点为顶点）计算角度。' })[this.measureTool] || '';
    },
    /* 面板副标题：当前测量工具名（参考站写法「距离测量 / 清除」） */
    toolTitle(){
      const t=(this.measureTools.find(x=>x.v===this.measureTool)||{}).label || '';
      return t ? t.replace(/（.*?）/g,'') + '测量' : '';
    },
    lastHV(){
      const m=this.measures[this.measures.length-1];
      return m && m.hv ? m.hv : null;
    },
    /* 测量结果区：读最后一条测量（CATIA 对话框只显示当前一组结果） */
    lastMeasure(){ return this.measures.length ? this.measures[this.measures.length-1] : null },
    resSel1(){ return this.ptText(this.lastMeasure && this.lastMeasure.ptsLocal && this.lastMeasure.ptsLocal[0]) },
    resSel2(){ return this.ptText(this.lastMeasure && this.lastMeasure.ptsLocal && this.lastMeasure.ptsLocal[1]) },
    resDist(){
      const m=this.lastMeasure;
      if(!m) return '';
      if(m.dist==null || m.tool==='angle') return '';
      return m.dist.toFixed(3)+' mm';
    },
    resAngle(){
      const m=this.lastMeasure;
      if(!m) return '';
      if(m.angle==null) return '';
      return m.angle.toFixed(2)+'°';
    },
    /* ---- 零件 / 图层 ---- */
    namingTip(){
      const n=this.naming||{};
      if(n.mode==='vehicle') return '按几何特征自动识别命名：车身主体、四轮（轮胎/轮辋/刹车盘）、侧围车门、灯组、座舱内饰；'
        + '源文件（Alias WIRE / eDrawings STL）不含零件原名，改名会覆盖识别结果';
      return '按几何特征自动识别命名：主体/外壳板/钣件/结构件/小件 + 方位；源文件不含零件原名';
    },
    renamedCount(){
      return this.parts.filter(p=>p.name!==p.base).length;
    },
    partsVisibleCount(){
      const n=this.parts.filter(p=>!p.hidden).length;
      return n + (this.fragCount && !this.fragHidden ? this.fragCount : 0);
    },
    partsStateLabel(){
      const st=this.partsState;
      if(st==='loading') return '读取分件数据…';
      if(st==='building') return '正在构件…';
      if(st==='failed') return '拆分失败';
      if(st==='ready') return this.parts.length+(this.fragCount?1:0)+' 项 · '+(this.meshTri||0).toLocaleString()+' 面';
      return '未拆分';
    },
    /* 列表行：前 MAX_INDIV 个零件逐条，其余合并成「碎片」一行（避免上千行拖慢渲染） */
    partRows(){
      const rows=this.parts.map(p=>({
        key:'p'+p.id, kind:'part', id:p.id, name:p.name, base:p.base, count:p.count,
        hidden:!!p.hidden, colorHex:this.hx(this.effColorHex(p))
      }));
      if(this.fragCount){
        rows.push({ key:'frag', kind:'frag', id:-1, name:'碎片（'+this.fragCount+' 块）',
          count:this.fragFaces, hidden:!!this.fragHidden, colorHex:this.hx(this.effColorHex(null)) });
      }
      const q=(this.partSearch||'').trim();
      if(!q) return rows;
      return rows.filter(r=> r.name.indexOf(q)>=0 || String(r.base||'').indexOf(q)>=0 || String(r.count).indexOf(q)>=0);
    }
  },
  watch:{
    /* 转换期间累计耗时，让长等待有可见反馈 */
    meshState(v){
      clearInterval(this._meshSecTimer);
      if(v==='converting'){ this.meshSec=0; this._meshSecTimer=setInterval(()=>{ this.meshSec++ },1000) }
    }
  },
  mounted(){ this.initScene(); this._key = e=>{
      if(e.altKey && (e.key==='m'||e.key==='M')){ e.preventDefault(); this.toggleMeasure(); return }
      if(e.altKey && (e.key==='a'||e.key==='A')){ e.preventDefault(); this.toggleAnalysis(); return }
      if(e.altKey && (e.key==='r'||e.key==='R')){ e.preventDefault(); this.loadRealSnap(false); return }
      if(e.altKey && (e.key==='g'||e.key==='G')){ e.preventDefault(); this.loadRealMesh(true,false); return }
      if(e.altKey && (e.key==='s'||e.key==='S')){ e.preventDefault(); this.toggleSelectMenu(); return }
      const typ=(e.target&&e.target.tagName||'').toLowerCase();
      const inField = typ==='input'||typ==='textarea';
      /* F2 = 给当前选中的零件改名（零件面板打开时） */
      if(e.key==='F2' && this.partsMode && this.partsState==='ready' && !inField){
        const row=this.partRows.find(x=>x.key===this.partSel && x.kind==='part');
        if(row){ e.preventDefault(); this.startRename(row); return }
      }
      if(!inField && e.shiftKey && (e.key==='F'||e.key==='f')){ e.preventDefault(); this.setSelectMode('face'); return }
      if(!inField && !e.altKey && (e.key==='a'||e.key==='A')){ this.setSelectMode('all'); return }
      if(!inField && !e.altKey && (e.key==='e'||e.key==='E')){ this.setSelectMode('edge'); return }
      if(!inField && !e.altKey && (e.key==='v'||e.key==='V')){ this.setSelectMode('point'); return }
      if(e.key==='F'||e.key==='f') this.fit();
      if(e.key==='Home') this.resetView();
      if(e.key==='Escape'){
        if(this.renameKey){ this.cancelRename(); return }
        /* 正在输入框里就只退出输入，别把整个查看器关了 */
        if(inField){ if(e.target && e.target.blur) e.target.blur(); return }
        if(this.selectMenuOn){ this.selectMenuOn=false; return }
        if(this._selObj){ this.clearSelection(); return }
        if(this.measureMode) this.toggleMeasure();
        else if(this.analysisMode) this.toggleAnalysis();
        else this.$emit('close')
      }
    }; window.addEventListener('keydown',this._key) },
  beforeDestroy(){ window.removeEventListener('keydown',this._key);
    if(this._resizeObserver){ this._resizeObserver.disconnect(); this._resizeObserver=null }
    if(this._resize) window.removeEventListener('resize',this._resize);
    cancelAnimationFrame(this._raf); clearTimeout(this._meshTimer); clearInterval(this._meshSecTimer); clearTimeout(this._aliasSnapTimer); clearTimeout(this._namesTimer); clearTimeout(this._outlineTimer);
    if(this._occtWorker){ this._occtWorker.terminate(); this._occtWorker=null }
    if(this._partsRAF){ cancelAnimationFrame(this._partsRAF); this._partsRAF=0 }
    try{ this.clearSelection() }catch(e){}
    if(this._renderer){ this._renderer.dispose(); this._renderer.domElement.remove() } },
  methods:{
    ext(){
      let e=(this.asset.name||'').split('.').pop().toLowerCase();
      // 文件名常被去掉扩展名（如 "Aeromax (1) (1)"），用 object_key 兜底判断真实格式
      if(!MODEL_EXT.includes(e) && !PROPRIETARY_EXT.includes(e)){
        const k=(this.asset.object_key||'').split('.').pop().toLowerCase();
        if(k) e=k;
      }
      return e;
    },
    isProprietary(ext){
      if (PROPRIETARY_EXT.includes(ext)) return true;
      // 素材名可能被去掉扩展名，用 object_key 兜底判断
      const k=(this.asset.object_key||'').toLowerCase();
      return PROPRIETARY_EXT.some(e=>k.endsWith('.'+e));
    },
    initScene(){
      const vp = this.$refs.vp, W = vp.clientWidth, H = vp.clientHeight;
      const scene = new THREE.Scene();
      // 背景交给视口 CSS 渐变（深灰），渲染器透明叠加，接近 eDrawings/CATIA 观察窗质感
      scene.background = null;
      const camera = new THREE.PerspectiveCamera(32, W/H, 0.1, 4000);
      const renderer = new THREE.WebGLRenderer({ antialias:true, alpha:true, preserveDrawingBuffer:true });
      renderer.setClearAlpha(0);
      // 高分屏最多 2 倍像素比：轮廓锯齿明显少，又不至于在 4K 屏上把 67 万面拖爆
      renderer.setSize(W,H); renderer.setPixelRatio(Math.min(window.devicePixelRatio||1, 2));
      vp.appendChild(renderer.domElement);
      const key=new THREE.DirectionalLight(0xffffff,0), fill=new THREE.DirectionalLight(0xffffff,0), rim=new THREE.DirectionalLight(0xffffff,0);
      const head=new THREE.PointLight(0xffffff,0,0,2), ambient=new THREE.HemisphereLight(0xe9edf5,0x777783,0);
      [key,fill,rim].forEach(l=>{ scene.add(l); scene.add(l.target) });
      scene.add(head); scene.add(ambient);
      this._lightRig={key,fill,rim,head,ambient};
      // 环境反射：金属/车漆没有 envMap 会渲染成死黑，用程序化室内环境生成（不依赖 HDR 文件）。
      // 注意不能挂到 scene.environment：那样连普通塑料/分件色都会被 IBL 洗白，颜色发灰。
      // 这里只把贴图交给高 metalness 的材质当 envMap 用。
      try{
        const pmrem = new THREE.PMREMGenerator(renderer);
        this._envTex = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
        pmrem.dispose();
      }catch(e){ console.warn('[CadViewer] env map skipped:', e && e.message) }
      const grid = new THREE.GridHelper(220, 44, 0x6f7480, 0x4e535c); grid.position.y = -8; grid.visible = true; scene.add(grid);
      this._grid = grid;
      const group = new THREE.Group(); scene.add(group); this._group = group;
      this._camera = camera; this._baseCamera = camera; this._renderer = renderer; this._scene = scene;
      // 相机轨道：默认标准等轴测视图（同时看到 TOP / FRONT / RIGHT 三面）
      this._sph = new THREE.Spherical(95, 0.9553, Math.PI/4);
      this._target = new THREE.Vector3(0,0,0);
      this.applySceneLights();
      this._home = { r:95, phi:0.9553, theta:Math.PI/4 };
      this.applyCam(camera);
      // 工作窗单视口初始状态（切多视口时由 setWorkbenchLayout 重建）
      this._wbStates=[{cam:camera, sph:this._sph, target:this._target, angle:'Perspective'}];
      this.bindControls(renderer.domElement, vp, camera);
      this._resize = ()=>{
        const w=Math.max(1,vp.clientWidth),h=Math.max(1,vp.clientHeight);
        renderer.setSize(w,h);
        // A layout transition does not fire window.resize. Keep every camera's
        // projection in sync with the pane it renders in.
        const rects=this.workbenchLayout==='single'?[[0,0,1,1]]:this.wbRects();
        (this._wbStates||[]).forEach((st,i)=>{
          const r=rects[i]; if(!st||!st.cam||!r) return;
          const rw=w*r[2], rh=h*r[3];
          if(rw>0&&rh>0){ st.cam.aspect=rw/rh; st.cam.updateProjectionMatrix() }
        });
        if(this.workbenchLayout==='single'&&this._baseCamera){
          this._baseCamera.aspect=w/h; this._baseCamera.updateProjectionMatrix();
        }
      };
      window.addEventListener('resize', this._resize);
      if(typeof ResizeObserver!=='undefined'){
        this._resizeObserver=new ResizeObserver(()=>this._resize());
        this._resizeObserver.observe(vp);
      }
      const animate = ()=>{ this._raf = requestAnimationFrame(animate);
        // 多工作窗：scissor 分区渲染，每个子窗用自己的相机；单窗走原路径
        if(this.workbenchLayout!=='single' && this._wbStates && this._wbStates.length){
          this._wbWasMulti=true;
          try{
            const W=renderer.domElement.width/renderer.getPixelRatio();
            const H=renderer.domElement.height/renderer.getPixelRatio();
            renderer.setScissorTest(true);
            const rects=this.wbRects();
            for(let i=0;i<this._wbStates.length;i++){
              const st=this._wbStates[i], r=rects[i]; if(!r||!r[2]||!r[3]) continue;
              const x=Math.round(r[0]*W), y=Math.round((1-r[1]-r[3])*H);
              const w=Math.round(r[2]*W), h=Math.round(r[3]*H);
              st.cam.aspect=w/h; st.cam.updateProjectionMatrix();
              renderer.setViewport(x,y,w,h); renderer.setScissor(x,y,w,h);
              // applyCam 用全局 this._sph/_target；为每个子窗临时套用它的状态
              const ps=this._sph, pt=this._target;
              this._sph=st.sph; this._target=st.target; this.applyCam(st.cam);
              this._sph=ps; this._target=pt;
              if(this._lightRig&&this._lightRig.head) this._lightRig.head.position.copy(st.cam.position);
              renderer.render(scene,st.cam);
            }
            renderer.setScissorTest(false);
            renderer.setViewport(0,0,W,H);
            // ViewCube / 栅格可见性跟着活动视口，而不是最后渲染的那个子窗
            const act=this._wbStates[this.workbenchActive];
            if(act) this.applyCam(act.cam);
          }catch(e){ console.error('[CadViewer] workbench render failed:',e) }
          if(this.measureMode) this.updateAnno(this._camera, vp);
          return;
        }
        // 从工作窗切回单视口后，确保 scissor 关闭且 viewport 覆盖整块 canvas；
        // 否则可能残留上一次多视口的分区矩形，画面只占一部分、比例失真。
        if(this._wbWasMulti){
          renderer.setScissorTest(false);
          renderer.setViewport(0,0,renderer.domElement.width,renderer.domElement.height);
          this._wbWasMulti=false;
        }
        if(this._lightRig&&this._lightRig.head) this._lightRig.head.position.copy(camera.position);
        try{ renderer.render(scene,camera) }
        catch(e){
          console.error('[CadViewer] render failed:',e)
          // A stale/partial CAD helper can reach Three.js without a backing typed array.
          // Isolate malformed drawables once, then keep rendering the valid Alias surfaces.
          let removed=0;
          scene.traverse(o=>{
            const geo=o.geometry;
            if(!o.visible||!geo) return;
            const attrs=geo.attributes||{};
            // OCCT can emit an empty/malformed index wrapper for a few trimmed patches;
            // render them as non-indexed geometry instead of passing an undefined array to WebGL.
            if(geo.index&&!ArrayBuffer.isView(geo.index.array)) geo.setIndex(null);
            const invalid=Object.keys(attrs).some(key=>!attrs[key]||!ArrayBuffer.isView(attrs[key].array)||attrs[key].array.byteLength===0)
              || (geo.index&&(!ArrayBuffer.isView(geo.index.array)||geo.index.array.byteLength===0));
            if(invalid){
              o.visible=false; removed++;
              console.warn('[CadViewer] skipped invalid drawable:',o.name||o.type,
                Object.keys(attrs).map(k=>`${k}:${attrs[k]&&attrs[k].array&&attrs[k].array.constructor&&attrs[k].array.constructor.name||'missing'}:${attrs[k]&&attrs[k].array&&attrs[k].array.length||0}`).join(','),
                geo.index&&geo.index.array&&geo.index.array.constructor&&geo.index.array.constructor.name||'no-index');
            }
          });
          if(removed){ try{ renderer.render(scene,camera) }catch(retryError){ console.error('[CadViewer] render retry failed:',retryError) } }
          else console.error('[CadViewer] render failed without an invalid geometry attribute:',e);
        }
        if(this.measureMode) this.updateAnno(camera, vp);
      };
      animate();
      this.loadModel(group);
    },
    /* 根据扩展名选择真实解析器 */
    loadModel(group){
      this.clearSelection();
      this._zUp = false;                  // 直读 STL/OBJ/PLY 不做轴向转换；专有格式转换时会置 true
      const ext = this.ext(), url = this.fileUrl(this.asset) + '&v=' + Date.now();
      const finish = (obj, isReal) => {
        this._group.add(obj); this._wire = obj.userData && obj.userData.wire;
        this.loading = false;
        this.formatTag = FORMAT_LABEL[ext] || (isReal ? '3D 网格' : FORMAT_LABEL.catpart);
        this.collectMeshes(obj);
        this.fitReal(obj);
      };
      // 专有 CAD 格式（CATPart/WIRE）：不画占位零件，直接展示解析等待态，真实网格就绪后自动切入
      if (this.isProprietary(ext)) {
        this.loading = false;                                  // 交给统一等待态，避免“模型解析中”文字重叠
        this.formatTag = (FORMAT_LABEL[ext]||'专有 CAD') + ' · 解析中';
        if(ext==='wire') this.loadAliasNativeMesh(false)
        else this.loadRealMesh(false, true)
        return;
      }
      if (ext==='stl') {
        new STLLoader().load(url, raw=>{
          let geo=raw;
          try{ if(geo.attributes.normal) geo.deleteAttribute('normal'); geo=mergeVertices(geo,1e-4); geo.computeVertexNormals() }
          catch(e){ geo.computeVertexNormals() }
          const mesh = new THREE.Mesh(geo, this.stdMat());
          const wire = new THREE.LineSegments(new THREE.EdgesGeometry(geo, 32),
            new THREE.LineBasicMaterial({ color:0x2b2f33, transparent:true, opacity:.5 }));
          mesh.userData.wire = wire; mesh.add(wire);
          finish(mesh, true);
        }, undefined, e=>{ console.error('[CadViewer] STL load fail:', e && e.message || e); this.fallback(group, ext) });
      } else if (ext==='obj') {
        new OBJLoader().load(url, obj=>{ obj.traverse(o=>{ if(o.isMesh){ o.material=this.stdMat(); o.userData.wire=null } }); finish(obj, true) },
          undefined, ()=>this.fallback(group, ext));
      } else if (ext==='gltf' || ext==='glb') {
        new GLTFLoader().load(url, g=>finish(g.scene, true), undefined, ()=>this.fallback(group, ext));
      } else if (ext==='ply') {
        new PLYLoader().load(url, raw=>{ let geo=raw;
          try{ if(geo.attributes.normal) geo.deleteAttribute('normal'); geo=mergeVertices(geo,1e-4); geo.computeVertexNormals() }
          catch(e){ geo.computeVertexNormals() }
          const mesh = new THREE.Mesh(geo, this.stdMat());
          mesh.userData.wire = new THREE.LineSegments(new THREE.EdgesGeometry(geo, 32),
            new THREE.LineBasicMaterial({ color:0x2b2f33, transparent:true, opacity:.5 }));
          mesh.add(mesh.userData.wire); finish(mesh, true) },
          undefined, ()=>this.fallback(group, ext));
      } else {
        // CATPart 等专有格式或图片/媒体：示意模型（曲面面板，可贴图片纹理）
        this.fallback(group, ext);
      }
    },
    async loadAliasNativeMesh(refresh){
      this.loading=true; this.meshState='converting'; this.formatTag='Alias 原生曲面 · 初始化'
      const tok=localStorage.getItem('orange_token')||''
      try{
        const request=async()=>fetch(`/api/asset-server/asset/${this.asset.id}/alias-mesh${refresh?'?refresh=1':''}`,{headers:{Authorization:'Bearer '+tok},cache:'no-store'})
        let res=await request(), tries=0
        while(res.status===202 && tries++<450){
          this.formatTag='Alias 原生曲面细分 · '+Math.round(tries*2.5)+'s'
          await new Promise(resolve=>setTimeout(resolve,2500)); res=await request()
        }
        if(!res.ok){ const j=await res.json().catch(()=>({})); throw new Error(j.msg||j.detail||'Alias 网格生成失败') }
        this._takeMeshTol(res)
        this.formatTag='Alias 原生曲面网格 · 加载中'
        const buffer=await res.arrayBuffer()
        if(!this.applyMeshBuffer(buffer)) throw new Error('Alias 原生曲面网格无效')
        this.meshState='ready'; this.isProxy=false; this.loading=false
      }catch(e){
        console.error('[CadViewer] Alias native tessellation failed:',e)
        this.loading=false; this.meshState='failed'; this.formatTag='Alias 曲面预览失败'
        this.$message({type:'error',duration:10000,message:'Alias 网页曲面预览失败：'+(e.message||e)})
      }
    },
    retryMesh(){ if(this.ext()==='wire') this.loadAliasNativeMesh(true); else this.loadRealMesh(true) },
    fallback(group, ext){
      if (ext && CAT_EXT.includes(ext)) this.formatTag = FORMAT_LABEL.catpart;
      else if (ext && ext!=='wire') this.formatTag = '';
      const geo = new THREE.PlaneGeometry(56, 40, 60, 44);
      const pos = geo.attributes.position;
      for(let i=0;i<pos.count;i++){
        const x=pos.getX(i), y=pos.getY(i);
        pos.setZ(i, 3.2*Math.cos(x/18) + 2.2*Math.sin(y/11) + Math.abs(x)/24 - 1.6);
      }
      geo.computeVertexNormals();
      const mat = new THREE.MeshStandardMaterial({ color:0xdfe3ea, metalness:.5, roughness:.38, side:THREE.DoubleSide });
      if (this.asset.file_type === 'image') {
        new THREE.TextureLoader().load(this.fileUrl(this.asset), tex => {
          tex.encoding = THREE.sRGBEncoding;
          mat.map = tex; mat.color.set(0xffffff); mat.metalness = .3; mat.roughness = .5;
          mat.needsUpdate = true;
        }, undefined, ()=>{});
      }
      const mesh = new THREE.Mesh(geo, mat); mesh.rotation.x = -Math.PI/2.4; group.add(mesh);
      const wire = new THREE.LineSegments(new THREE.EdgesGeometry(geo, 12),
        new THREE.LineBasicMaterial({ color:0x2b2f33, transparent:true, opacity:.55 }));
      wire.rotation.x = mesh.rotation.x; group.add(wire); this._wire = wire;
      this._mesh = mesh; this._meshes = [mesh];
      this.loading = false;
    },
    stdMat(){ return new THREE.MeshStandardMaterial({ color:0xf6f8fb, metalness:.05, roughness:.42, side:THREE.DoubleSide }) },
    collectMeshes(obj){ const list=[]; obj.traverse(o=>{ if(o.isMesh||o.isLineSegments) list.push(o) }); this._meshes = list; this.computeAnalysis() },
    /* 从三角网格计算模型分析数据（原始局部坐标，缩放前） */
    computeAnalysis(){
      try{
        const meshes=(this._meshes||[]).filter(o=>o.isMesh && o.geometry && o.geometry.attributes.position);
        if(!meshes.length) return;
        const triangleCount=meshes.reduce((sum,m)=>sum+(m.geometry.index?m.geometry.index.count:m.geometry.attributes.position.count)/3,0);
        // Full per-triangle area/volume/centroid analysis is synchronous and can block the
        // browser for dense Alias tessellations. Keep the preview interactive and report the
        // reliable mesh counts + bounding dimensions; defer expensive analysis for smaller CAD.
        if(triangleCount>1500000){
          const box=new THREE.Box3(); let verts=0;
          meshes.forEach(m=>{
            const pos=m.geometry.attributes.position; verts+=pos.count;
            if(!m.geometry.boundingBox) m.geometry.computeBoundingBox();
            if(m.geometry.boundingBox&&!m.geometry.boundingBox.isEmpty()) box.union(m.geometry.boundingBox);
          });
          const size=box.getSize(new THREE.Vector3());
          this.analysis={verts,tris:Math.round(triangleCount),meshes:meshes.length,size,area:0,volume:0,center:box.getCenter(new THREE.Vector3()),zUp:!!this._zUp};
          return;
        }
        let verts=0, tris=0, area=0, vol=0;
        const a=new THREE.Vector3(), b=new THREE.Vector3(), c=new THREE.Vector3(), ab=new THREE.Vector3(), ac=new THREE.Vector3(), cross=new THREE.Vector3();
        const centroid=new THREE.Vector3(); let cw=0;
        meshes.forEach(m=>{
          const pos=m.geometry.attributes.position, idx=m.geometry.index;
          verts+=pos.count;
          const n=idx?idx.count:pos.count;
          for(let i=0;i<n;i+=3){
            const i0=idx?idx.getX(i):i, i1=idx?idx.getX(i+1):i+1, i2=idx?idx.getX(i+2):i+2;
            a.fromBufferAttribute(pos,i0); b.fromBufferAttribute(pos,i1); c.fromBufferAttribute(pos,i2);
            ab.subVectors(b,a); ac.subVectors(c,a); cross.crossVectors(ab,ac);
            const ar=cross.length()/2; area+=ar;
            tris++;
            vol+=a.dot(cross)/6;
            centroid.addScaledVector(a.add(b).add(c).multiplyScalar(1/3), ar); cw+=ar;
          }
        });
        // 包围盒取各网格的几何坐标（模型坐标），不用 setFromObject(group)：
        // 分件后 group 里套了一层缩放，用世界坐标会把「归一化后的 60 单位」当尺寸。
        const box=new THREE.Box3();
        meshes.forEach(m=>{
          if(!m.geometry.boundingBox) m.geometry.computeBoundingBox();
          const bb=m.geometry.boundingBox;
          if(bb && !bb.isEmpty()) box.union(bb);
        });
        const size=box.getSize(new THREE.Vector3());
        if(cw>0) centroid.multiplyScalar(1/cw);
        // 几何在 applyMeshBuffer 里 rotateX(-90°) 从 CATIA 的 Z 向上转成了 three.js 的 Y 向上：
        // 场景里 Y 是高度、Z 是宽度，直接用会得到「宽=车高、高=车宽」。
        // 面板按原始 CAD 坐标报数（X 长 / Y 宽 / Z 高），这里换回去。
        let dims=size.clone(), ctr=centroid.clone();
        if(this._zUp){
          dims.set(size.x, size.z, size.y);
          ctr.set(centroid.x, -centroid.z, centroid.y);
        }
        this.analysis={ verts, tris, meshes:meshes.length, size:dims, area, volume:Math.abs(vol), center:ctr, zUp:!!this._zUp };
      }catch(e){ console.error('[CadViewer] analysis fail:',e); this.analysis=null }
    },
    fmt(v){ return Math.abs(v)>=1000 ? v.toFixed(0) : v.toFixed(2) },
    /* 归一化 + 按当前视角自适应取景距离：模型在视口里大小稳定，接近 CAD 制图视图 */
    fitReal(obj){
      const box = new THREE.Box3().setFromObject(obj);
      if (box.isEmpty()) return;
      const size = box.getSize(new THREE.Vector3()), center = box.getCenter(new THREE.Vector3());
      const maxDim = Math.max(size.x, size.y, size.z) || 1;
      const s = 60 / maxDim;                       // 先归一化到 60 单位
      obj.scale.setScalar(s);
      obj.position.set(-center.x*s, -center.y*s, -center.z*s);   // 几何中心对齐原点
      obj.updateMatrixWorld(true);
      const b2 = new THREE.Box3().setFromObject(obj);
      // 栅格地板贴到模型最低点下方，避免穿过车身
      if (this._grid) this._grid.position.y = b2.min.y - 0.8;
      const cam = this._camera;
      const dir = new THREE.Vector3().setFromSpherical(this._sph).normalize();   // target→相机
      const right = new THREE.Vector3().crossVectors(new THREE.Vector3(0,1,0), dir).normalize();
      const up = new THREE.Vector3().crossVectors(dir, right).normalize();
      const tanV = Math.tan(THREE.MathUtils.degToRad(cam.fov)/2);
      const tanH = tanV * (cam.aspect || 1);
      let r = 0;
      for (let i=0;i<8;i++){
        const p = new THREE.Vector3(i&1?b2.max.x:b2.min.x, i&2?b2.max.y:b2.min.y, i&4?b2.max.z:b2.min.z);
        const along = p.dot(dir), px = Math.abs(p.dot(right)), py = Math.abs(p.dot(up));
        // 横向留 1.75 档、纵向留 1.5 档余量：等轴测下模型占屏宽约 55%
        r = Math.max(r, along + px/tanH*1.00, along + py/tanV*0.88);
      }
      this._target.set(0,0,0);
      this._sph.radius = r || 95;
      this._home = { r:this._sph.radius, phi:this._sph.phi, theta:this._sph.theta };
      this.applyCam(cam);
    },
    bindControls(el, vp, camera){
      let drag=false, pan=false, lx=0, ly=0, moved=false;
      el.addEventListener('contextmenu', e=>e.preventDefault());
      el.addEventListener('mousedown', e=>{
        // 鼠标落在哪个工作窗就激活哪个，交互作用于该窗相机
        if(this.workbenchLayout!=='single'){
          const vi=this._viewAtPoint(e.clientX,e.clientY);
          if(vi!==this.workbenchActive) this._activateView(vi);
        }
        drag=true; moved=false; pan=e.shiftKey||e.button===1||e.button===2; lx=e.clientX; ly=e.clientY
      });
      window.addEventListener('mouseup', ()=>{ drag=false });
      window.addEventListener('mousemove', e=>{
        if(!drag) return;
        const dx=e.clientX-lx, dy=e.clientY-ly; lx=e.clientX; ly=e.clientY;
        if(Math.abs(dx)+Math.abs(dy)>2) moved=true;
        const cam=this._camera||camera;   // 活动工作窗的相机
        if(pan){
          // 抓取式平移：目标点朝鼠标反方向跑，模型看起来就跟着鼠标走。
          // 方向一律取自相机自身 right/up（底视图 camera.up=(0,0,1)、侧视图都不再错），
          // 步长按视口高度换算成「每像素对应多少世界单位」，做到 1:1 跟手。
          cam.updateMatrixWorld();
          const right=new THREE.Vector3().setFromMatrixColumn(cam.matrixWorld,0);
          const up=new THREE.Vector3().setFromMatrixColumn(cam.matrixWorld,1);
          const k=2*this._sph.radius*Math.tan(THREE.MathUtils.degToRad(cam.fov)/2)/((vp&&vp.clientHeight)||720);
          this._target.addScaledVector(right,-dx*k);
          this._target.addScaledVector(up, dy*k);
        } else {
          // phi 允许越过水平线：上限 1.55 会把视角锁死在赤道以上，底视图转不出来
          this._sph.theta -= dx*0.006; this._sph.phi = Math.max(0.02, Math.min(Math.PI-0.02, this._sph.phi - dy*0.006));
        }
        this.applyCam(cam);
      });
      el.addEventListener('wheel', e=>{ e.preventDefault();
        if(this.workbenchLayout!=='single'){
          const vi=this._viewAtPoint(e.clientX,e.clientY);
          if(vi!==this.workbenchActive) this._activateView(vi);
        }
        this._sph.radius = Math.max(15, Math.min(600, this._sph.radius * (e.deltaY>0?1.1:0.9)));
        this.applyCam(this._camera||camera) }, { passive:false });
      // 测量模式：点击模型表面拾取点（拖拽不触发）
      el.addEventListener('click', e=>{
        if(moved || e.button!==0) return;
        if(this.measureMode) this.pickMeasurePoint(e);
        else if(!this.analysisMode) this.doSelect(e);
      });
      // 测量模式下移动鼠标实时预览；Shift 键用于水平/垂直对齐约束
      el.addEventListener('mousemove', e=>{
        if(drag) return;
        if(this.measureMode) this.hoverMeasure(e);
        else if(this.selectMode==='face' && !this.analysisMode) this.hoverFace(e);
      });
      el.addEventListener('mouseleave', ()=>{ this.clearFaceHover() });
      el.addEventListener('dblclick', e=>{ if(this.measureMode && this.draftPts.length>=2){ e.preventDefault(); this.finishDraft() } });
    },
    /* ---- 测量工具 ---- */
    toggleMeasure(){
      this.measureMode=!this.measureMode;
      if(this.measureMode) this.analysisMode=false;
      if(!this.measureMode) this.clearMeasureDraft();
      else this.measureHint=this.defaultMeasureHint;
    },
    /* ---- 分析工具 ---- */
    toggleAnalysis(){
      this.analysisMode=!this.analysisMode;
      if(this.analysisMode){ this.measureMode=false; this.clearMeasureDraft(); if(!this.analysis) this.computeAnalysis() }
    },
    exportReport(){
      const a=this.analysis; if(!a) return this.$message.warning('暂无分析数据');
      const lines=[
        '模型分析报告', '文件：'+this.asset.name,
        '生成时间：'+new Date().toLocaleString(), '',
        '【几何统计】', '顶点数：'+a.verts, '三角面数：'+a.tris, '网格对象：'+a.meshes, '',
        '【包围盒尺寸 mm】', '长 X：'+this.fmt(a.size.x), '宽 Y：'+this.fmt(a.size.y), '高 Z：'+this.fmt(a.size.z), '',
        '【物理属性】', '表面积 mm²：'+this.fmt(a.area), '体积 mm³：'+this.fmt(a.volume),
        '质心 (x,y,z)：'+this.fmt(a.center.x)+', '+this.fmt(a.center.y)+', '+this.fmt(a.center.z), '',
        this.isProxy ? '注：代理几何数据，仅供演示'
          : (a.zUp ? '注：基于模型三角网格计算，尺寸/质心已换算回原始 CAD 坐标（Z 向上）' : '注：基于模型三角网格计算，尺寸为场景坐标（Y 向上）')
      ];
      const blob=new Blob([lines.join('\n')],{type:'text/plain;charset=utf-8'});
      const url=URL.createObjectURL(blob), el=document.createElement('a');
      el.href=url; el.download=(this.asset.name||'model')+'_分析报告.txt'; el.click(); URL.revokeObjectURL(url);
      this.$message.success('分析报告已导出');
    },
    /* ---- 选择工具（全部 / 面 / 边 / 点） ---- */
    toggleSelectMenu(){ this.selectMenuOn=!this.selectMenuOn },
    setSelectMode(m){ this.selectMode=m; this.selectMenuOn=false; this.clearSelection(); this.clearFaceHover();
      const names={all:'全部',face:'面',edge:'边',point:'点'};
      this.selectInfo='选择模式：'+(names[m]||m)+' · 点击模型进行选择';
      this.$message.success('选择模式：'+(names[m]||m)) },
    clearSelection(){
      if(!this._selObj) return;
      this._scene.remove(this._selObj);
      if(this._selObj.geometry) this._selObj.geometry.dispose();
      if(this._selObj.material) this._selObj.material.dispose();
      this._selObj=null; this.selectInfo='';
    },
    raycastHit(e){
      if(!this._renderer||!this._meshes) return null;
      const el=this._renderer.domElement, r=el.getBoundingClientRect();
      const mouse=new THREE.Vector2(((e.clientX-r.left)/r.width)*2-1, -((e.clientY-r.top)/r.height)*2+1);
      const ray=new THREE.Raycaster(); ray.setFromCamera(mouse,this._camera);
      const meshes=(this._meshes||[]).filter(o=>o.isMesh&&o.visible);
      const hits=ray.intersectObjects(meshes,false);
      return hits.length?hits[0]:null;
    },
    /* ---------- 屏幕投影 / 端点·棱边捕捉 ---------- */
    vpSize(){ const vp=this.$refs.vp; return { w:(vp&&vp.clientWidth)||1, h:(vp&&vp.clientHeight)||1 } },
    screenOf(v){
      const {w,h}=this.vpSize();
      const p=v.clone().project(this._camera);
      return { x:(p.x+1)*0.5*w, y:(1-p.y)*0.5*h };
    },
    /* 棱边集合：EdgesGeometry 生成的 LineSegments，每 6 个 float 一条线段（随物体局部坐标） */
    edgeSets(){
      const ver=this._edgeVer||0;
      if(this._edgeSets && this._edgeSets.src===this._meshes && this._edgeSets.ver===ver) return this._edgeSets.sets;
      const sets=[];
      const visible=(o)=>{ let v=o.visible, p=o.parent; while(v && p){ v=p.visible; p=p.parent } return !!v };
      (this._meshes||[]).forEach(o=>{
        const pos=o.isLineSegments && o.geometry && o.geometry.attributes.position;
        // 隐藏的零件不参与捕捉，否则会吸附到看不见的棱边
        if(pos && pos.count>=2 && visible(o)) sets.push({ wire:o, arr:pos.array });
      });
      this._edgeSets={ src:this._meshes, ver, sets };
      return sets;
    },
    /* 在屏幕空间找最近的端点 / 棱边（像素距离，符合视觉直觉）。
       顶点阈值 12px、棱边 16px，都没命中就退回面片上的点。 */
    findSnap(hit){
      const mode=this.snapMode;
      const face={ world:hit.point.clone(), kind:'face', edge:null };
      if(mode==='none') return face;
      const o=hit.object, geo=o.geometry, pos=geo&&geo.attributes.position;
      if(mode==='center'){
        const f=hit.face;
        if(f && pos){
          const idx=geo.index, ids=[f.a,f.b,f.c].map(i=>idx?idx.getX(i):i);
          const c=new THREE.Vector3();
          ids.forEach(i=>c.add(new THREE.Vector3().fromBufferAttribute(pos,i)));
          return { world:c.multiplyScalar(1/3).applyMatrix4(o.matrixWorld), kind:'center', edge:null };
        }
        return face;
      }
      const {w:W,h:H}=this.vpSize();
      const ps=this.screenOf(hit.point);
      const vpM=new THREE.Matrix4().multiplyMatrices(this._camera.projectionMatrix, this._camera.matrixWorldInverse);
      const m4=new THREE.Matrix4();
      const allowV=(mode==='auto'||mode==='vertex'), allowE=(mode==='auto'||mode==='edge');
      let bestV=null, bVd=Infinity, bestE=null, bEd=Infinity;
      const p1=[0,0], p2=[0,0];
      const sets=this.edgeSets();
      for(let s=0;s<sets.length;s++){
        const st=sets[s]; st.wire.updateWorldMatrix(true,false);
        m4.multiplyMatrices(vpM, st.wire.matrixWorld);
        const e=m4.elements, arr=st.arr;
        const prj=(x,y,z,out)=>{
          const cw=e[3]*x+e[7]*y+e[11]*z+e[15];
          if(cw<=1e-6) return false;
          out[0]=((e[0]*x+e[4]*y+e[8]*z+e[12])/cw+1)*0.5*W;
          out[1]=(1-((e[1]*x+e[5]*y+e[9]*z+e[13])/cw))*0.5*H;
          return true;
        };
        for(let i=0;i+5<arr.length;i+=6){
          const x1=arr[i],y1=arr[i+1],z1=arr[i+2],x2=arr[i+3],y2=arr[i+4],z2=arr[i+5];
          if(!prj(x1,y1,z1,p1) || !prj(x2,y2,z2,p2)) continue;
          if(allowV){
            let d=(p1[0]-ps.x)*(p1[0]-ps.x)+(p1[1]-ps.y)*(p1[1]-ps.y);
            if(d<bVd){ bVd=d; bestV={x:x1,y:y1,z:z1,wire:st.wire} }
            d=(p2[0]-ps.x)*(p2[0]-ps.x)+(p2[1]-ps.y)*(p2[1]-ps.y);
            if(d<bVd){ bVd=d; bestV={x:x2,y:y2,z:z2,wire:st.wire} }
          }
          if(allowE){
            const ax=p2[0]-p1[0], ay=p2[1]-p1[1], l2=ax*ax+ay*ay;
            let t=l2>1e-9 ? ((ps.x-p1[0])*ax+(ps.y-p1[1])*ay)/l2 : 0;
            t=Math.max(0,Math.min(1,t));
            const qx=p1[0]+ax*t, qy=p1[1]+ay*t;
            const d=(ps.x-qx)*(ps.x-qx)+(ps.y-qy)*(ps.y-qy);
            if(d<bEd){ bEd=d; bestE={a:[x1,y1,z1], b:[x2,y2,z2], t, wire:st.wire} }
          }
        }
      }
      // 顶点 / 棱边各自有容差；两者都命中时取更近的那个——
      // 靠近棱边中段时边距离≈0、顶点距离>0，自然选中"线"；靠近转角时才选"点"
      const V_T=9*9, E_T=14*14;
      const useV=bestV && bVd<=V_T && (!bestE || bVd<=bEd);
      if(useV){
        const wv=new THREE.Vector3(bestV.x,bestV.y,bestV.z).applyMatrix4(bestV.wire.matrixWorld);
        return { world:wv, kind:'vertex', edge:null };
      }
      if(bestE && bEd<=E_T){
        const wa=new THREE.Vector3(bestE.a[0],bestE.a[1],bestE.a[2]).applyMatrix4(bestE.wire.matrixWorld);
        const wb=new THREE.Vector3(bestE.b[0],bestE.b[1],bestE.b[2]).applyMatrix4(bestE.wire.matrixWorld);
        const at=wa.clone().lerp(wb,bestE.t);
        // 边段可能短到只有几像素（细分网格），沿边方向延长，让"选中的线"看得见
        const segLen=wa.distanceTo(wb);
        let ea=wa, eb=wb;
        if(segLen < 2.2){
          const d=(segLen>1e-6)? wb.clone().sub(wa).normalize() : new THREE.Vector3(1,0,0);
          ea=at.clone().addScaledVector(d,-2.2); eb=at.clone().addScaledVector(d,2.2);
        }
        return { world:at, kind:'edge', edge:[ea,eb] };
      }
      return face;
    },
    /* 整件几何的拾取/高亮用哪个变换：分件模式下几何空间没变，跟着分件组走 */
    pickMatrix(){
      if(this._partGroup) return this._partGroup.matrixWorld;
      if(this._mesh) return this._mesh.matrixWorld;
      return this._group.matrixWorld;
    },
    /* 分件模式下补打一枪整件几何：分件几何按零件重排过、丢了曲面编号，
       但顶点坐标与整件几何完全一致，重打就能拿回原始三角面 -> 曲面 id */
    raycastFull(e){
      if(!this._renderer||!this._fullGeo) return null;
      const el=this._renderer.domElement, r=el.getBoundingClientRect();
      const mouse=new THREE.Vector2(((e.clientX-r.left)/r.width)*2-1, -((e.clientY-r.top)/r.height)*2+1);
      const ray=new THREE.Raycaster(); ray.setFromCamera(mouse,this._camera);
      if(this._partGroup) this._partGroup.updateMatrixWorld(true);
      else if(this._mesh) this._mesh.updateMatrixWorld(true);
      const tmp=new THREE.Mesh(this._fullGeo);
      tmp.matrixAutoUpdate=false;
      tmp.matrixWorld.copy(this.pickMatrix());
      const hits=ray.intersectObject(tmp,false);
      return hits.length?hits[0]:null;
    },
    /* 按 CAD 面编号抽出该面的全部三角面，拼成可直接挂到场景的几何（世界坐标）。
       STL 时代只能选到一个三角形，因为三角面本身没有"面"的概念；
       CVM1 v2 里每个三角面带曲面 id，这里按 id 聚合就还原出 CAD 的一整块面。 */
    buildFaceGeometry(pid){
      const geo=this._fullGeo||(this._mesh&&this._mesh.geometry), pat=this._patch;
      if(!geo || !pat || !geo.index) return null;
      const idx=geo.index, pos=geo.attributes.position, n=pat.length;
      let cnt=0;
      for(let t=0;t<n;t++) if(pat[t]===pid) cnt++;
      if(!cnt) return null;
      const arr=new Float32Array(cnt*9);
      let o=0, area=0;
      for(let t=0;t<n;t++){
        if(pat[t]!==pid) continue;
        const v=[0,0,0,0,0,0,0,0,0];
        for(let k=0;k<3;k++){
          const vi=idx.getX(t*3+k);
          const x=pos.getX(vi), y=pos.getY(vi), z=pos.getZ(vi);
          v[k*3]=x; v[k*3+1]=y; v[k*3+2]=z;
          arr[o++]=x; arr[o++]=y; arr[o++]=z;
        }
        const ux=v[3]-v[0], uy=v[4]-v[1], uz=v[5]-v[2];
        const wx=v[6]-v[0], wy=v[7]-v[1], wz=v[8]-v[2];
        area+=0.5*Math.hypot(uy*wz-uz*wy, uz*wx-ux*wz, ux*wy-uy*wx);
      }
      const g=new THREE.BufferGeometry();
      g.setAttribute('position', new THREE.BufferAttribute(arr,3));
      g.applyMatrix4(this.pickMatrix());      // 面片跟着模型整体缩放/摆位（分件模式走分件组的变换）
      return { geo:g, tris:cnt, area };
    },
    faceHighlightMat(opacity){
      // 分件模式下分件几何的顶点被重新焊接，与整件几何的深度值对不齐，
      // polygonOffset 压不住遮挡，直接关深度测试让选中面置顶显示
      const top=!!this._partGroup;
      return new THREE.MeshBasicMaterial({ color:0x62c462, transparent:true, opacity,
        side:THREE.DoubleSide, depthWrite:false, depthTest:!top,
        polygonOffset:true, polygonOffsetFactor:-2, polygonOffsetUnits:-2 });
    },
    /* 「面」模式下鼠标划过时淡淡预览一下是哪块面，点击才正式选中 */
    hoverFace(e){
      // 分件模式下每次悬停要全量射线扫整件几何（几十万面），太费，只保留点击拾取
      if(!this._patch || this._partGroup) return;
      const now=performance.now();
      if(now-(this._lastFaceHover||0)<90) return;
      this._lastFaceHover=now;
      const hit=this.raycastHit(e);
      if(!hit || hit.object!==this._mesh){ this.clearFaceHover(); return }
      const pid=this._patch[hit.faceIndex];
      if(pid===this._hoverPid) return;
      this.clearFaceHover();
      this._hoverPid=pid;
      const fg=this.buildFaceGeometry(pid);
      if(!fg) return;
      const m=new THREE.Mesh(fg.geo, this.faceHighlightMat(.24));
      m.renderOrder=997; this._scene.add(m); this._faceHover=m;
    },
    clearFaceHover(){
      if(this._faceHover){
        this._scene.remove(this._faceHover);
        this._faceHover.geometry.dispose(); this._faceHover.material.dispose();
        this._faceHover=null;
      }
      this._hoverPid=-1;
    },
    doSelect(e){
      this.selectMenuOn=false;
      const hit=this.raycastHit(e);
      this.clearSelection();
      this.clearFaceHover();
      if(!hit) return;
      const o=hit.object; o.updateMatrixWorld();
      if(this.selectMode==='all'){
        const box=new THREE.Box3().setFromObject(o);
        const helper=new THREE.Box3Helper(box, 0x35b57f);
        if(helper.material){ helper.material.depthTest=false; helper.material.transparent=true; helper.material.opacity=.9 }
        helper.renderOrder=997; this._scene.add(helper); this._selObj=helper;
        const gb=o.geometry.boundingBox || (o.geometry.computeBoundingBox(), o.geometry.boundingBox);
        const s=(gb||new THREE.Box3()).getSize(new THREE.Vector3());
        this.selectInfo='已选择整体 · '+s.x.toFixed(1)+'×'+s.y.toFixed(1)+'×'+s.z.toFixed(1)+' mm';
        return;
      }
      const f=hit.face;
      if(!f) return;
      const pos=o.geometry.attributes.position, mw=o.matrixWorld;
      const lA=new THREE.Vector3().fromBufferAttribute(pos,f.a);
      const lB=new THREE.Vector3().fromBufferAttribute(pos,f.b);
      const lC=new THREE.Vector3().fromBufferAttribute(pos,f.c);
      const vA=lA.clone().applyMatrix4(mw), vB=lB.clone().applyMatrix4(mw), vC=lC.clone().applyMatrix4(mw);
      if(this.selectMode==='face'){
        // 有 CAD 面编号时整块曲面高亮（和专业 CAD 查看器一致），没有才退回单三角形
        let pid;
        if(o===this._mesh && this._patch) pid=this._patch[hit.faceIndex];
        else if(this._patch && this._fullGeo){
          // 分件模式：分件网格没有曲面编号，回整件几何再拾一次
          const h2=this.raycastFull(e);
          if(h2) pid=this._patch[h2.faceIndex];
        }
        if(pid!==undefined){
          const fg=this.buildFaceGeometry(pid);
          if(fg){
            const m=new THREE.Mesh(fg.geo, this.faceHighlightMat(.82));
            m.renderOrder=998; this._scene.add(m); this._selObj=m;
            const a=fg.area, areaTxt=a>=1e6 ? (a/1e6).toFixed(2)+' m²' : a.toFixed(0)+' mm²';
            this.selectInfo='已选择曲面 #'+(pid+1)+' · 面积 '+areaTxt+' · '+fg.tris.toLocaleString()+' 三角面';
            return;
          }
        }
        const g=new THREE.BufferGeometry();
        g.setAttribute('position', new THREE.Float32BufferAttribute([vA.x,vA.y,vA.z, vB.x,vB.y,vB.z, vC.x,vC.y,vC.z],3));
        g.computeVertexNormals();
        const m=new THREE.Mesh(g, new THREE.MeshBasicMaterial({ color:0x35b57f, transparent:true, opacity:.6, side:THREE.DoubleSide, depthTest:false }));
        m.renderOrder=998; this._scene.add(m); this._selObj=m;
        const area=0.5*lA.clone().sub(lB).cross(lC.clone().sub(lB)).length();
        this.selectInfo='已选择一个面 · 面积 '+area.toFixed(1)+' mm²';
      } else if(this.selectMode==='edge'){
        const wedges=[[vA,vB],[vB,vC],[vC,vA]], ledges=[[lA,lB],[lB,lC],[lC,lA]];
        let bi=0, bd=Infinity;
        wedges.forEach(([p,q],idx)=>{ const cp=new THREE.Vector3(); new THREE.Line3(p,q).closestPointToPoint(hit.point,true,cp);
          const d=cp.distanceTo(hit.point); if(d<bd){ bd=d; bi=idx } });
        const g=new THREE.BufferGeometry().setFromPoints(wedges[bi]);
        const m=new THREE.Line(g, new THREE.LineBasicMaterial({ color:0x35b57f, depthTest:false }));
        m.renderOrder=998; this._scene.add(m); this._selObj=m;
        this.selectInfo='已选择一条边 · 长 '+ledges[bi][0].distanceTo(ledges[bi][1]).toFixed(2)+' mm';
      } else if(this.selectMode==='point'){
        let bi=0, bd=Infinity;
        [vA,vB,vC].forEach((p,idx)=>{ const d=p.distanceTo(hit.point); if(d<bd){ bd=d; bi=idx } });
        const world=[vA,vB,vC][bi], local=[lA,lB,lC][bi];
        const m=new THREE.Mesh(new THREE.SphereGeometry(1.1,16,12), new THREE.MeshBasicMaterial({ color:0x35b57f, depthTest:false }));
        m.position.copy(world); m.renderOrder=999; this._scene.add(m); this._selObj=m;
        this.selectInfo='已选择一个点 ('+local.x.toFixed(1)+', '+local.y.toFixed(1)+', '+local.z.toFixed(1)+')';
      }
    },
    raycast(e){
      if(!this._renderer||!this._meshes) return null;
      const el=this._renderer.domElement, r=el.getBoundingClientRect();
      const mouse=new THREE.Vector2(((e.clientX-r.left)/r.width)*2-1, -((e.clientY-r.top)/r.height)*2+1);
      const ray=new THREE.Raycaster(); ray.setFromCamera(mouse,this._camera);
      const meshes=this._meshes.filter(o=>o.isMesh&&o.visible);
      const hits=ray.intersectObjects(meshes,false);
      return hits.length ? hits[0].point : null;
    },
    /* 取测量点：按捕捉模式吸附到端点 / 棱边 / 面中心，返回 {world, local, kind, edge}。
       尺寸用 local（模型原始 mm），视觉用 world（已缩放，画在正确位置）。 */
    measurePointAt(e){
      const hit=this.raycastHit(e);
      if(!hit) return null;
      const snap=this.findSnap(hit);
      const world=snap.world.clone();
      // Shift 水平/垂直对齐：约束到与前一点相同的 Y（水平）或相同的水平位置（垂直）
      if(e.shiftKey && this.draftWorld.length){
        const prev=this.draftWorld[this.draftWorld.length-1];
        if(this.shiftAlign==='h') world.y=prev.y;
        else if(this.shiftAlign==='v'){ world.x=prev.x; world.z=prev.z }
      }
      const local=hit.object.worldToLocal(world.clone());
      return { world, local, kind:snap.kind, edge:snap.edge };
    },
    pickMeasurePoint(e){
      const p=this.measurePointAt(e);
      if(!p){ this.$message.warning('请点击模型表面'); return }
      const tag=({vertex:'端点',edge:'棱边',center:'面中心',face:'面上点'})[p.kind]||'';
      const tool=this.measureTool;
      // CATIA 的「选择模式 1/2」：第一个点按模式 1 过滤，第二个点按模式 2
      const slot=this.draftPts.length?2:1;
      const mode=slot===1?this.selMode1:this.selMode2;
      if(!this.selAccept(p.kind, mode)){
        this.$message.warning(this.selModeHint(mode));
        return;
      }
      if(tool==='distance' || tool==='angle'){
        this.draftPts.push(p.local); this.draftWorld.push(p.world);
        const need=tool==='angle'?3:2;
        if(this.draftPts.length<need){
          this.measureHint='已捕捉'+tag+' · '+(tool==='angle'?'再选 '+(need-this.draftPts.length)+' 个点（第二点为顶点）':'再选 1 个点完成距离');
          return;
        }
        if(tool==='distance') this.commitDistance();
        else this.commitAngle();
      } else if(tool==='point' || tool==='modelpoint'){
        this.commitPoint(p, tool==='modelpoint');
      } else { // area / points / modelpoints / path：连续点选，双击或“完成”结束
        this.draftPts.push(p.local); this.draftWorld.push(p.world);
        this.measureHint='已捕捉'+tag+' · 已选 '+this.draftPts.length+' 点 · 双击或点「确定」结束';
      }
    },
    /* 把草稿点/端点标记交给测量结果接管：草稿清空但不能 dispose（节点还要显示在图上） */
    ownDraft(){
      const marks=this._draftMarks||[];
      this._draftMarks=[]; this.draftPts=[]; this.draftWorld=[]; this.shiftAlign='';
      return marks;
    },
    /* 距离：真实距离 + 水平/垂直分量 + 屏幕标注（尺寸界线 + 箭头 + 中点数值） */
    commitDistance(){
      const a=this.draftPts[0], b=this.draftPts[1], dist=a.distanceTo(b);
      const dx=b.x-a.x, dy=b.y-a.y, dz=b.z-a.z;
      const hv={ h:Math.sqrt(dx*dx+dz*dz), v:dy };
      const wa=this.draftWorld[0].clone(), wb=this.draftWorld[1].clone();
      const pa=a.clone(), pb=b.clone();
      this.ownDraft();
      this.addMeasure({ kind:'点-点-距离', dist, angle:null, text:dist.toFixed(3)+' mm',
        detail:'水平 '+hv.h.toFixed(2)+' / 垂直 '+hv.v.toFixed(2)+' mm', hv,
        pts:[wa,wb], ptsLocal:[pa,pb] });
      this.measureHint='';
    },
    /* 角度：三点，第二点为顶点 */
    commitAngle(){
      const [a,b,c]=this.draftPts;
      const v1=a.clone().sub(b), v2=c.clone().sub(b);
      let ang=0;
      if(v1.length()>1e-9 && v2.length()>1e-9) ang=THREE.MathUtils.radToDeg(v1.angleTo(v2));
      const pts=this.draftWorld.map(p=>p.clone());
      const locals=this.draftPts.map(p=>p.clone());
      this.ownDraft();
      this.addMeasure({ kind:'三点角度', dist:null, angle:ang, text:ang.toFixed(2)+'°',
        detail:'角度（第二点为顶点）', pts, ptsLocal:locals });
      this.measureHint='';
    },
    /* 单点坐标：global=世界坐标，model=模型原始 mm */
    commitPoint(p, isModel){
      const v=isModel?p.local:p.world;
      const text='('+v.x.toFixed(1)+', '+v.y.toFixed(1)+', '+v.z.toFixed(1)+')';
      this.ownDraft();
      this.addMeasure({ kind:isModel?'模型坐标':'全局坐标', dist:0, angle:null, text,
        detail:isModel?'模型坐标 mm':'全局坐标', pts:[p.world.clone()], ptsLocal:[p.local.clone()] });
    },
    /* 3D 线段已不再使用：标注统一由 SVG 屏幕层绘制，这里保留空实现兼容调用点 */
    makeLine(){ return null },
    addMeasure(m){
      m.tool=m.tool||this.measureTool; m.pts=m.pts||null;
      m.sp=null; m.sx=null; m.sy=null; m.xt=null; m.ar=null;
      if(!this.measKeep){
        // 不保持测量：新结果替换旧结果
        this.measures.forEach(x=>this._disposeMeasure(x));
        this.measures=[];
      }else if(this.measOnlyShow){
        // 只测量显示：旧标注藏起来，只留最新一条
        this.measures.forEach(x=>{ x.hidden=true });
      }
      m.hidden=false;
      this.measures.push(m); this.$message.success('测量：'+m.text)
    },
    /* 模型局部坐标 -> CAD mm 坐标（几何在 applyMeshBuffer 里 rotateX(-90)，local=(x, z, -y)） */
    ptText(v){
      if(!v) return '';
      const x=v.x, y=-v.z, z=v.y;
      return '('+x.toFixed(1)+', '+y.toFixed(1)+', '+z.toFixed(1)+')';
    },
    /* 选择模式过滤：CATIA 用「仅限点/边线/曲面」限制可以点中的几何类型 */
    selAccept(kind, mode){
      if(!mode || mode==='any' || mode==='pick' || mode==='product' || mode==='part'
         || mode==='intersect' || mode==='coord') return true;
      if(mode==='point' || mode==='arc') return kind==='vertex' || kind==='center';
      if(mode==='edge' || mode==='arclimit') return kind==='edge';
      if(mode==='surface') return kind==='face' || kind==='center';
      return true;
    },
    selModeHint(mode){
      return ({point:'只能点在顶点上；把鼠标移到棱边端点附近再点',
        edge:'只能点在棱边上；靠近棱线时会出现棱边捕捉',
        surface:'只能点在曲面上（三角面内部）',
        arc:'只能点在面中心/弧心上'})[mode] || '当前选择模式不接受这个位置，换个位置再点';
    },
    onCalcModeChange(){
      this.resetMeasureDraft();
      this.measureTool = ({dist:'distance', angle:'angle', point:'point',
        area:'area', path:'path', points:'points'})[this.calcMode] || 'distance';
    },
    measureConfirm(){
      const n=this.draftPts.length;
      if(!n){ this.$message.info('先在模型上选择几何'); return }
      if(this.measureTool==='distance' && n>=2){ this.commitDistance(); return }
      if(this.measureTool==='angle' && n>=3){ this.commitAngle(); return }
      if((this.measureTool==='point'||this.measureTool==='modelpoint') && n>=1){
        this.commitPoint({ world:this.draftWorld[0], local:this.draftPts[0] }, this.measureTool==='modelpoint');
        return;
      }
      this.finishDraft();
    },
    measureCancel(){
      this.resetMeasureDraft();
      this.$message.info('已取消本次测量');
    },
    /* 完成连续点选（区域/多点/路径） */
    finishDraft(){
      const n=this.draftPts.length;
      if(n<2){ this.$message.warning('请至少选择 2 个点'); return }
      const tool=this.measureTool;
      if(tool==='area'){
        // 空间多边形面积：按顶点顺序用叉积求和（投影到最佳拟合平面）
        const pts=this.draftPts, c=new THREE.Vector3();
        pts.forEach(p=>c.add(p)); c.multiplyScalar(1/n);
        let sum=new THREE.Vector3();
        for(let i=0;i<n;i++){ const a=pts[i].clone().sub(c), b=pts[(i+1)%n].clone().sub(c); sum.add(a.cross(b)) }
        const area=sum.length()/2;
        const worlds=this.draftWorld.map(p=>p.clone());
        this.addMeasure({ kind:'区域面积', dist:area, text:area.toFixed(1)+' mm²', detail:'区域面积（'+n+' 点）',
          pts:worlds, closed:true });
      } else if(tool==='path'){
        let len=0; for(let i=1;i<n;i++) len+=this.draftPts[i].distanceTo(this.draftPts[i-1]);
        this.addMeasure({ kind:'路径长度', dist:len, text:len.toFixed(3)+' mm', detail:'路径长度（'+n+' 点）',
          pts:this.draftWorld.map(p=>p.clone()) });
      } else { // points / modelpoints
        const isModel=tool==='modelpoints';
        const worlds=this.draftWorld.map(p=>p.clone());
        const locals=this.draftPts.map(p=>p.clone());
        locals.forEach((p,i)=>{
          const v=isModel?p:worlds[i];
          this.addMeasure({ kind:'点坐标', dist:0, text:'('+v.x.toFixed(1)+', '+v.y.toFixed(1)+', '+v.z.toFixed(1)+')',
            detail:'点 '+(i+1), pts:[worlds[i]] });
        });
      }
      this.resetMeasureDraft();
    },
    _centroid(pts){
      const c=new THREE.Vector3(); if(!pts||!pts.length) return c;
      pts.forEach(p=>c.add(p)); return c.multiplyScalar(1/pts.length);
    },
    /* ---------- 屏幕空间标注（SVG） ---------- */
    ptsStr(list){
      if(!list||!list.length) return '';
      let s='';
      for(let i=0;i<list.length;i++) s+=(i?' ':'')+list[i].x.toFixed(1)+','+list[i].y.toFixed(1);
      return s;
    },
    /* 端点刻度线：过端点、垂直于测量方向（工程图尺寸界线），两侧不等长以便辨认 */
    tickMarks(p, other){
      let dx=other.x-p.x, dy=other.y-p.y; const L=Math.hypot(dx,dy)||1; dx/=L; dy/=L;
      const nx=-dy, ny=dx, A=14, B=8;
      return [p.x-nx*A, p.y-ny*A, p.x+nx*B, p.y+ny*B];
    },
    /* 两端箭头（三角面）：默认指向内侧；线段太短时朝外，避免两个箭头叠在一起 */
    arrowMarks(a, b){
      let dx=b.x-a.x, dy=b.y-a.y; const L=Math.hypot(dx,dy)||1; dx/=L; dy/=L;
      const AL=11, AW=3.8, flip=L<30;
      const mk=(p,ux,uy)=>{
        const bx=p.x+ux*AL, by=p.y+uy*AL;
        return p.x.toFixed(1)+','+p.y.toFixed(1)+' '
          +(bx-uy*AW).toFixed(1)+','+(by+ux*AW).toFixed(1)+' '
          +(bx+uy*AW).toFixed(1)+','+(by-ux*AW).toFixed(1);
      };
      return flip ? [mk(a,-dx,-dy), mk(b,dx,dy)] : [mk(a,dx,dy), mk(b,-dx,-dy)];
    },
    /* 每帧把测量点 / 草稿 / 悬停点投影到屏幕，算好标注几何。
       只有坐标真的变化才写回，避免 60fps 无谓的响应式渲染。 */
    updateAnno(camera, vp){
      const W=vp.clientWidth||1, H=vp.clientHeight||1;
      const prj=v=>{ const p=v.clone().project(camera); return { x:(p.x+1)*0.5*W, y:(1-p.y)*0.5*H } };
      const near=(a,b)=>a&&b&&Math.abs(a.x-b.x)<0.5&&Math.abs(a.y-b.y)<0.5;

      this.measures.forEach(m=>{
        if(!m.pts || !m.pts.length) return;
        const src = m.closed ? m.pts.concat([m.pts[0]]) : m.pts;
        const sp=src.map(prj);
        let dirty=!m.sp || m.sp.length!==sp.length;
        if(!dirty){ for(let i=0;i<sp.length;i++){ if(!near(m.sp[i],sp[i])){ dirty=true; break } } }
        if(!dirty) return;
        m.sp=sp;
        if(m.tool==='distance' && sp.length===2){
          m.ar=this.arrowMarks(sp[0], sp[1]);
          m.xt=[this.tickMarks(sp[0],sp[1]), this.tickMarks(sp[1],sp[0])];
        } else {
          m.ar=null;
          const xt=[];
          sp.forEach(p=>{ xt.push([p.x-4,p.y,p.x+4,p.y]); xt.push([p.x,p.y-4,p.x,p.y+4]) });
          m.xt=xt;
        }
        let cx=0, cy=0; sp.forEach(p=>{ cx+=p.x; cy+=p.y });
        m.sx=cx/sp.length; m.sy=cy/sp.length;
      });

      // 草稿点（虚线连线）
      const ds=this.draftWorld.map(prj);
      let dDirty=ds.length!==this.draftSp.length;
      if(!dDirty){ for(let i=0;i<ds.length;i++){ if(!near(ds[i],this.draftSp[i])){ dDirty=true; break } } }
      if(dDirty) this.draftSp=ds;

      // 起点 → 当前捕捉点 的实时预览 + 距离数值
      let pv=null;
      if(this._hoverWorld && this.draftSp.length===1 && (this.measureTool==='distance'||this.measureTool==='angle')){
        pv=[this.draftSp[0], prj(this._hoverWorld)];
      }
      if(pv){
        if(!this.previewSp || !near(pv[0],this.previewSp[0]) || !near(pv[1],this.previewSp[1])) this.previewSp=pv;
        const d=this._hoverLocal ? this.draftPts[0].distanceTo(this._hoverLocal) : 0;
        this.previewText=d.toFixed(3)+' mm';
        this.previewPx={ x:(pv[0].x+pv[1].x)/2, y:(pv[0].y+pv[1].y)/2 };
      } else if(this.previewSp){ this.previewSp=null; this.previewText=''; this.previewPx=null }

      // 悬停捕捉标记：蓝色小十字 + 类型，命中棱边时整条高亮
      if(this._hoverWorld){
        const hp=prj(this._hoverWorld);
        if(!near(hp,this.hoverSp)) this.hoverSp=hp;
        const lbl=({vertex:'端点',edge:'棱边',center:'面中心',face:''})[this._hoverKind]||'';
        if(lbl!==this.hoverKindLabel) this.hoverKindLabel=lbl;
        this.hoverEdgeSp=this._hoverEdge?[prj(this._hoverEdge[0]), prj(this._hoverEdge[1])]:null;
      } else {
        if(this.hoverSp) this.hoverSp=null;
        if(this.hoverEdgeSp) this.hoverEdgeSp=null;
        if(this.hoverKindLabel) this.hoverKindLabel='';
      }
    },
    /* 再次测量：清空当前结果重来 */
    remeasure(){ this.clearMeasures(); this.measureHint=this.defaultMeasureHint },
    /* 只清除当前测量工具产生的结果（面板「工具名 / 清除」） */
    clearByTool(){
      for(let i=this.measures.length-1;i>=0;i--){
        if((this.measures[i].tool||this.measureTool)===this.measureTool) this.removeMeasure(i);
      }
      this.resetMeasureDraft();
    },
    resetMeasureDraft(){
      (this._draftMarks||[]).forEach(m=>{ this._scene.remove(m); m.geometry.dispose(); m.material.dispose() });
      this._draftMarks=[]; this.draftPts=[]; this.draftWorld=[]; this.measureHint=this.defaultMeasureHint;
    },
    hoverMeasure(e){
      // 捕捉要跑一次 raycast + 全量棱边投影（40 万面模型约 25ms），按 26ms 节流，避免拖动鼠标时掉帧
      const now=performance.now();
      if(!e.shiftKey && this._lastHover && now-this._lastHover<26 && this._hoverWorld) return;
      this._lastHover=now;
      // Shift 对齐提示：与前一点比较，判断是水平还是垂直方向约束
      if(e.shiftKey && this.draftWorld.length){
        const prev=this.draftWorld[this.draftWorld.length-1], cur=this.raycast(e);
        if(cur){
          const dx=Math.abs(cur.x-prev.x), dy=Math.abs(cur.y-prev.y), dz=Math.abs(cur.z-prev.z);
          this.shiftAlign = dy >= (dx+dz) ? 'v' : 'h';
        }
      } else this.shiftAlign='';
      // 捕捉预览与点击共用同一套吸附逻辑：看到什么就选到什么
      const p=this.measurePointAt(e);
      if(p){ this._hoverWorld=p.world; this._hoverLocal=p.local; this._hoverKind=p.kind; this._hoverEdge=p.edge||null }
      else { this._hoverWorld=null; this._hoverLocal=null; this._hoverKind=''; this._hoverEdge=null }
    },
    /* 端点标记已改由 SVG 屏幕层绘制（尺寸界线/十字），不再往 3D 场景塞球体和方块 */
    drawMarker(){},
    clearMeasureDraft(){
      this._first=null; this.draftPts=[]; this.draftWorld=[]; this.shiftAlign='';
      (this._draftMarks||[]).forEach(m=>{ this._scene.remove(m); m.geometry.dispose(); m.material.dispose() });
      this._draftMarks=[];
      if(this._hoverMark){ this._scene.remove(this._hoverMark); this._hoverMark.geometry.dispose(); this._hoverMark.material.dispose(); this._hoverMark=null }
    },
    /* 移除一条测量：线段 + 端点标记一起从场景删掉 */
    _disposeMeasure(m){
      if(!m) return;
      if(m.line){ this._scene.remove(m.line); m.line.geometry.dispose(); m.line.material.dispose() }
      (m.marks||[]).forEach(k=>{ this._scene.remove(k); k.geometry.dispose(); k.material.dispose() });
      if(m.marker && m.marker.isObject3D){ this._scene.remove(m.marker); m.marker.geometry.dispose(); m.marker.material.dispose() }
    },
    removeMeasure(i){
      const m=this.measures[i]; if(!m)return;
      this._disposeMeasure(m);
      this.measures.splice(i,1);
    },
    clearMeasures(){
      this.measures.forEach(m=>this._disposeMeasure(m));
      this.measures=[]; this.clearMeasureDraft(); this.measureHint=this.defaultMeasureHint;
    },
    applyCam(camera){
      const p = new THREE.Vector3().setFromSpherical(this._sph).add(this._target);
      // 正上方俯视(phi≈0)/正下方仰视(phi≈π)时视线与默认 up(+Y) 平行，lookAt 会退化，
      // 临时换一个 up 轴，保证 TOP/BOTTOM 是正视图而不是歪的
      const eps = 1e-3;
      if(this._sph.phi < eps) camera.up.set(0,0,-1);
      else if(this._sph.phi > Math.PI-eps) camera.up.set(0,0,1);
      else camera.up.set(0,1,0);
      camera.position.copy(p); camera.lookAt(this._target);
      // 相机落到地平线以下（看模型底部）时隐藏地板栅格，否则栅格线会横在模型前面；
      // 正好平视(phi=π/2)时栅格也是纯侧视的一条线，一并隐藏
      if(this._grid) this._grid.visible = this.gridOn && this._sph.phi < Math.PI/2 - 0.005;
      // ViewCube 姿态用数据驱动（不要命令式写内联样式，否则 Vue 复用节点时会把样式带到别的元素上）
      // 球坐标是弧度：phi 从 +Y 轴量（0=顶, π=底），theta 绕 Y 轴。
      // CSS 立方体无旋转时 front(+Z) 朝观察者；rotateX(phi°-90) 让顶面按仰角露出，
      // rotateY(-theta°) 让 right 面转到右前。必须先把弧度换成角度，旧代码把弧度当角度算出 5012°。
      const phiDeg = this._sph.phi * 180 / Math.PI;
      const thetaDeg = this._sph.theta * 180 / Math.PI;
      this.cubeT = `rotateX(${(phiDeg-90).toFixed(2)}deg) rotateY(${(-thetaDeg).toFixed(2)}deg)`;
    },
    /* 拖动任意一条棱的蓝色柄：
       - 位移 < 4px 视为单击 → 切到该两面平分视角
       - 竖棱/进深棱：横向拖动绕竖轴(Y)转（改方位角）
       - 横棱：纵向拖动绕横轴(X)转（改仰角） */
    startEdgeDrag(e, edge){
      const startX=e.clientX, startY=e.clientY;
      const t0=this._sph.theta, p0=this._sph.phi, r=this._sph.radius;
      const vert = (edge.axis!=='h');
      let moved=false;
      const move=ev=>{
        if(!moved && Math.abs(ev.clientX-startX)+Math.abs(ev.clientY-startY)>4) moved=true;
        if(!moved) return;
        if(vert){
          this._sph.set(r, p0, t0-(ev.clientX-startX)*0.012);
        } else {
          const ph = p0 - (ev.clientY-startY)*0.012;
          this._sph.set(r, Math.max(0.02, Math.min(Math.PI-0.02, ph)), t0);
        }
        this._target.set(0,0,0); this.applyCam(this._camera);
      };
      const up=()=>{
        window.removeEventListener('mousemove',move); window.removeEventListener('mouseup',up);
        if(!moved) this.snapEdge(edge.faces, edge.label);
      };
      window.addEventListener('mousemove',move); window.addEventListener('mouseup',up);
    },
    cycleShade(){
      const wasAliasWire=this.ext()==='wire' && this.shadeMode===0;
      this.shadeMode=(this.shadeMode+1)%4;
      const aliasWire=this.ext()==='wire' && this.shadeMode===0;
      if(aliasWire){
        this._aliasWireGridBefore=this.gridOn;
        this.gridOn=false;
        if(this._grid) this._grid.visible=false;
      }else if(wasAliasWire && this._grid){
        this.gridOn=this._aliasWireGridBefore!==false;
        this._grid.visible=this.gridOn;
      }
      (this._meshes||[]).forEach(o=>{
        if(o.isMesh && o.material){
          // OBJ/CVM 三角边会把车身变成密集的三角网。Alias 的线框模式改为
          // 保留深度缓冲但不绘制曲面填充，再叠加曲面边界和稀疏曲面走向线。
          if(this.ext()==='wire'){
            o.material.wireframe=false;
            o.material.colorWrite=!aliasWire;
            o.material.needsUpdate=true;
          }else o.material.wireframe=this.shadeMode===0;
        }
      });
      if(aliasWire){
        // Alias 线框：填充面 colorWrite=false 但仍写深度，线框保持 depthTest=true，
        // 让正面遮挡背面——否则内外线全透叠成一团乱麻、车轮变实心黑块。
        // 等参线抽稀(1/6)并调亮，得到参考图那种干净的曲面走向线框。
        if(!this.quadOn){ this._aliasWireAutoQuad=true; this.toggleQuad() }
        // 用线框专用抽稀重建覆盖层（普通「曲面网格」仍画全部）
        if(this._quadOverlay){
          const old=this._quadOverlay;
          this._quadOverlay=null;
          this._scene.remove(old); this._disposeObj(old);
        }
        this._buildQuadOverlay(true);
        if(this._quadOverlay){
          this._quadOverlay.visible=true;
          this._quadOverlay.material.depthTest=true;
          this._quadOverlay.material.color.setHex(0xe0e6ee);
          this._quadOverlay.material.opacity=1;
        }
        (this._wires&&this._wires.length?this._wires:(this._wire?[this._wire]:[]))
          .forEach(w=>{ if(w&&w.material) w.material.depthTest=true });
      }else if(wasAliasWire){
        // 退出线框：恢复全量等参线覆盖层（若之前是自动开的则关掉）
        if(this._aliasWireAutoQuad){
          this._aliasWireAutoQuad=false;
          if(this.quadOn) this.toggleQuad();
          // 线框用的抽稀覆盖层要销毁，避免用户之后手动开「曲面网格」时复用它
          if(this._quadOverlay){
            const old=this._quadOverlay;
            this._quadOverlay=null;
            this._scene.remove(old); this._disposeObj(old);
          }
        }else if(this.quadOn && this._quadOverlay){
          const old=this._quadOverlay;
          this._quadOverlay=null;
          this._scene.remove(old); this._disposeObj(old);
          this._buildQuadOverlay(false);
          if(this._quadOverlay){
            this._quadOverlay.material.depthTest=true;
            this._quadOverlay.material.color.setHex(0x5fe0a4);
            this._quadOverlay.material.opacity=.75;
          }
        }
      }
      // 0 线框 / 1 着色+边线 / 2 纯着色 / 3 半透明 —— 只有纯着色时藏边线
      const hideWire = this.shadeMode===2;
      (this._wires && this._wires.length ? this._wires : (this._wire?[this._wire]:[]))
        .forEach(w=>{ if(w) w.visible = !hideWire });
      this.applyLook(); },
    toggleGrid(){ this.gridOn=!this.gridOn; this._grid.visible = this.gridOn },
    captureSceneLightUndo(){ this.sceneLightUndo=JSON.parse(JSON.stringify(this.sceneLights)) },
    undoSceneLight(){
      if(!this.sceneLightUndo) return;
      this.sceneLights=JSON.parse(JSON.stringify(this.sceneLightUndo)); this.sceneLightUndo=null; this.applySceneLights();
    },
    resetSceneLightType(){
      this.captureSceneLightUndo();
      this.$set(this.sceneLights,this.sceneLightType,JSON.parse(JSON.stringify(DEFAULT_SCENE_LIGHTS[this.sceneLightType])));
      this.applySceneLights();
    },
    resetSceneLights(){
      this.captureSceneLightUndo(); this.sceneLights=JSON.parse(JSON.stringify(DEFAULT_SCENE_LIGHTS)); this.applySceneLights();
    },
    applySceneLights(){
      const rig=this._lightRig, configs=this.sceneLights;
      if(!rig) return;
      const target=this._target||new THREE.Vector3();
      ['key','fill','rim'].forEach(id=>{
        const cfg=configs[id], light=rig[id]; if(!cfg||!light) return;
        const az=THREE.MathUtils.degToRad(cfg.azimuth), el=THREE.MathUtils.degToRad(cfg.elevation), radius=140;
        light.visible=!!cfg.enabled; light.intensity=cfg.intensity; light.color.set(cfg.color);
        light.target.position.copy(target);
        light.position.set(target.x+Math.cos(el)*Math.cos(az)*radius,
          target.y+Math.sin(el)*radius,target.z+Math.cos(el)*Math.sin(az)*radius);
      });
      const h=configs.head; rig.head.visible=!!h.enabled; rig.head.intensity=h.intensity; rig.head.color.set(h.color);
      const a=configs.ambient; rig.ambient.visible=!!a.enabled; rig.ambient.intensity=a.intensity; rig.ambient.color.set(a.color);
    },
    /* ==================== 浮动面板拖动 ====================
       CATIA 的「测量间距」对话框可以随手拖到不挡模型的位置，这里同款处理：
       按住面板标题栏拖动，位置记在 this._panelPos[key] 里，面板关闭再打开
       还在原处。拖动过程中直接改 DOM style（不走 Vue 渲染），松手才落记录。 */
    panelStyle(key){
      const p=this._panelPos&&this._panelPos[key];
      return p?{ left:p.x+'px', top:p.y+'px', right:'auto', bottom:'auto' }:{};
    },
    startPanelDrag(ev,key){
      if(ev.button!==0) return;
      const el=ev.currentTarget&&ev.currentTarget.parentElement;
      const host=this.$refs.vp;
      if(!el||!host) return;
      ev.preventDefault();
      ev.stopPropagation();
      const r=el.getBoundingClientRect(), hr=host.getBoundingClientRect();
      const offX=ev.clientX-r.left, offY=ev.clientY-r.top;
      const move=e=>{
        let x=e.clientX-hr.left-offX, y=e.clientY-hr.top-offY;
        x=Math.max(2,Math.min(hr.width-r.width-2,x));
        y=Math.max(2,Math.min(hr.height-Math.min(r.height,hr.height-4),y));
        el.style.left=x+'px'; el.style.top=y+'px';
        el.style.right='auto'; el.style.bottom='auto';
        this._panelPos[key]={x,y};
      };
      const up=()=>{
        document.removeEventListener('mousemove',move);
        document.removeEventListener('mouseup',up);
        document.body.style.userSelect='';
      };
      if(!this._panelPos) this._panelPos={};
      document.addEventListener('mousemove',move);
      document.addEventListener('mouseup',up);
      document.body.style.userSelect='none';
    },

    /* ==================== 断面 / 剖切 ====================
       三件事彼此独立，可任意组合：
       - 视觉剖切 clipOn：THREE.Plane 裁掉一半模型，看内部结构
       - 截面线 showLine：网格∩平面逐三角面求交，画的是**真实轮廓**，不是包围盒
       - 截面面 showFace：stencil 计数法填充实体断面，观感同 CATIA 的切口
       persist 打开时收起面板不撤断面，下次点开接着调。 */
    /* 工具栏按钮的三种状态：
       ① 断面未开 → 开启断面 + 打开面板
       ② 断面开着但面板收起（持久断面）→ 重新打开面板继续调，不打断剖切
       ③ 断面开着且面板也开着 → 取消选中：收面板、撤裁剪、藏断面辅助，模型还原
       想「收起面板但保留断面」用面板右上角 ×（由「持久断面」开关控制）。 */
    toggleSectionPanel(){
      if(this.sectionOn && !this.sectionPanelOn){
        this.sectionPanelOn=true;
        if(!this.sectionOutlineTris) this.refreshSection();
        return;
      }
      if(this.sectionOn || this.sectionPanelOn){
        this.sectionPanelOn=false;
        this.disableSection();
        return;
      }
      this.sectionPanelOn=true;
      this.enableSection();
    },
    closeSectionPanel(){
      this.sectionPanelOn=false;
      if(!this.sectionPersist) this.disableSection();
    },
    enableSection(){
      this.sectionOn=true;
      if(!this._sectionPlane) this._sectionPlane=new THREE.Plane(new THREE.Vector3(1,0,0),0);
      if(this._renderer) this._renderer.localClippingEnabled=true;
      this.ensureSectionHelpers();
      this.calcSectionRange();
      if(!this._secInited){
        this.sectionPos=Math.round((this.sectionMin+this.sectionMax)/2);
        this._secInited=true;
      }
      this.autoSectionSign();
      this.refreshSection();
    },
    /* 裁剪方向默认「切掉靠近相机的一半」——否则断面朝里，看到的还是完整外壳，
       用户会以为没生效（CATIA 的 section 也是这个语义）。翻转键在此基础上取反。 */
    autoSectionSign(){
      const ax=this.sectionAxis;
      const v=new THREE.Vector3(ax==='X'?1:0, ax==='Z'?1:0, ax==='Y'?1:0); // CAD→场景
      const cam=this._camera?this._camera.position.clone().sub(this._target):null;
      this._secSign=(cam && cam.dot(v)>0)?-1:1;
    },
    disableSection(){
      this.sectionOn=false;
      this.sectionFlip=false;
      this.sectionOutlineTris=0;
      if(this._sectionFill) this._sectionFill.visible=false;
      if(this._sectionFrame) this._sectionFrame.visible=false;
      if(this._sectionOutline) this._sectionOutline.visible=false;
      clearTimeout(this._outlineTimer);
      this.applyClip();
    },
    /* 当前状态整体重刷：换模型、切轴、切显示项都走这里 */
    refreshSection(){
      this.calcSectionRange();
      this._rebuildSectionPlaneGeo();
      this.updateSection();
    },
    ensureSectionHelpers(){
      if(!this._sectionFill){
        // 断面填充：几何由轮廓环三角化生成（世界坐标），材质只用来看个"实体感"
        const m=new THREE.MeshStandardMaterial({
          color:0x8e9aab, metalness:0.05, roughness:0.9,
          side:THREE.DoubleSide, polygonOffset:true,
          polygonOffsetFactor:-2, polygonOffsetUnits:-2});
        // Three.js still validates geometry attributes during render setup, even while the
        // section cap is hidden. Give the placeholder a valid empty position buffer until
        // the section calculation replaces its geometry.
        const sectionFillGeo=new THREE.BufferGeometry();
        sectionFillGeo.setAttribute('position', new THREE.Float32BufferAttribute([], 3));
        this._sectionFill=new THREE.Mesh(sectionFillGeo, m);
        this._sectionFill.renderOrder=2;
        this._sectionFill.visible=false;
        this._scene.add(this._sectionFill);
      }
      if(!this._sectionFrame){
        const m=new THREE.LineBasicMaterial({color:0x35b57f,transparent:true,opacity:.5,depthTest:false});
        this._sectionFrame=new THREE.LineSegments(new THREE.EdgesGeometry(new THREE.PlaneGeometry(1,1)),m);
        this._sectionFrame.renderOrder=3;
        this._sectionFrame.visible=false;
        this._scene.add(this._sectionFrame);
      }
      if(!this._sectionOutline){
        const g=new THREE.BufferGeometry();
        g.setAttribute('position',new THREE.BufferAttribute(new Float32Array(0),3));
        const m=new THREE.LineBasicMaterial({color:0x4dffb0,transparent:true,opacity:.95});
        this._sectionOutline=new THREE.LineSegments(g,m);
        this._sectionOutline.frustumCulled=false;
        this._sectionOutline.visible=false;
        this._scene.add(this._sectionOutline);
      }
    },
    _rebuildSectionPlaneGeo(){
      // 尺寸要跟世界尺度一致：mm 范围 × 网格缩放
      const ci=this.sectionAxis==='X'?0:(this.sectionAxis==='Y'?2:1);
      const sc=this._mesh?this._mesh.scale.getComponent(ci):1;
      const size=Math.max(this.sectionMax-this.sectionMin,300)*1.8*sc;
      if(this._sectionFrame){
        this._sectionFrame.geometry.dispose();
        this._sectionFrame.geometry=new THREE.EdgesGeometry(new THREE.PlaneGeometry(size,size));
      }
    },
    calcSectionRange(){
      // 取模型包围盒（分件模式用整件几何），按当前轴的 CAD 坐标给滑块定范围
      const geo=this._fullGeo||(this._mesh&&this._mesh.geometry);
      if(!geo) return;
      if(!geo.boundingBox) geo.computeBoundingBox();
      const bb=geo.boundingBox; if(!bb) return;
      const i=this.sectionAxis==='X'?0:(this.sectionAxis==='Y'?2:1); // STL 已 rotateX(-90)：Y↔Z
      const lo=bb.min.getComponent(i), hi=bb.max.getComponent(i);
      this._secLo=lo; this._secHi=hi;
      this.sectionMin=Math.floor(lo-5); this.sectionMax=Math.ceil(hi+5);
    },
    /* 切轴时把位置重置到中位（否则切到窄轴会落在模型外，看着像没反应） */
    setSectionAxis(ax){
      if(this.sectionAxis===ax) return;
      this.sectionAxis=ax;
      this.calcSectionRange();
      this.sectionPos=Math.round((this.sectionMin+this.sectionMax)/2);
      this.autoSectionSign();
      this.refreshSection();
    },
    flipSection(){ this.sectionFlip=!this.sectionFlip; this.updateSection() },
    resetSection(){
      this.sectionFlip=false;
      this.calcSectionRange();
      this.sectionPos=Math.round((this.sectionMin+this.sectionMax)/2);
      this.autoSectionSign();
      this.refreshSection();
    },
    onSectionDrag(){
      // 拖动过程中只更新裁剪面与断面位置（几十微秒），轮廓线交给节流慢慢算
      this.updateSection(true);
    },
    onSectionSettle(){ this.updateSection() },
    updateSection(quick){
      if(!this.sectionOn||!this._sectionPlane) return;
      const sign=(this._secSign||1)*(this.sectionFlip?-1:1);
      // three.js 场景是 Y-up；CAD 的 X/Y/Z 对应场景的 X/Z/Y（STL 已转 -90°）
      const n=new THREE.Vector3();
      if(this.sectionAxis==='X') n.set(sign,0,0);
      else if(this.sectionAxis==='Y') n.set(0,0,sign);   // CAD Y -> 场景 Z
      else n.set(0,sign,0);                              // CAD Z -> 场景 Y
      // 滑块值是 CAD 毫米（几何原始坐标），three 的裁剪面却活在世界空间：
      // 网格带 0.0159 缩放 + 平移，不换算的话滑块滑到中间，实际切点在 60 倍远处。
      const ci=this.sectionAxis==='X'?0:(this.sectionAxis==='Y'?2:1);
      const mm=this._mesh||null;
      const sc=mm?mm.scale.getComponent(ci):1;
      const ofs=mm?mm.position.getComponent(ci):0;
      const wv=this.sectionPos*sc+ofs;          // 平面在世界空间的坐标
      // 裁剪平面：保留 normal·p + constant > 0 的部分
      this._sectionPlane.normal.copy(n);
      this._sectionPlane.constant=-n.dot(n)*wv*sign;
      // 轮廓求交在几何本地坐标（毫米）里算，本地 constant 由世界 constant 反推
      if(!this._secPlaneLocal) this._secPlaneLocal=new THREE.Plane();
      this._secPlaneLocal.normal.copy(n);
      this._secPlaneLocal.constant=(this._sectionPlane.constant+n.dot(n)*ofs*sign)/sc;
      // 断面辅助几何：平面几何默认在 XY 面、法线 +Z，旋到裁剪法线方向
      const pos=n.clone().multiplyScalar(wv);
      const q=new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0,0,1),n);
      [this._sectionFrame].forEach(o=>{
        if(!o) return;
        o.position.copy(pos); o.quaternion.copy(q);
      });
      this.applyClip();
      if(!quick) this.scheduleOutline();
    },
    scheduleOutline(){
      clearTimeout(this._outlineTimer);
      if(!this.sectionOn) return;
      if(!this.sectionShowLine && !this.sectionShowFace){
        if(this._sectionOutline) this._sectionOutline.visible=false;
        if(this._sectionFill) this._sectionFill.visible=false;
        this.sectionOutlineTris=0;
        return;
      }
      this._outlineTimer=setTimeout(()=>this.buildSectionOutline(),80);
    },
    /* 网格 ∩ 平面：逐三角面判三个顶点的符号，穿过就求两条边的交点。
       67 万面约 40~70ms，只在拖动结束后跑，拖动中不重算。 */
    buildSectionOutline(){
      const geo=this._fullGeo||(this._mesh&&this._mesh.geometry);
      const pl=this._secPlaneLocal||this._sectionPlane, out=this._sectionOutline;
      if(!geo||!pl||!out||!this.sectionOn) return;
      const arr=geo.attributes.position.array;
      const idx=geo.index?geo.index.array:null;
      const nx=pl.normal.x, ny=pl.normal.y, nz=pl.normal.z, cn=pl.constant;
      const nTri=idx?idx.length/3:(arr.length/9);
      const eps=1e-7, pts=[];
      for(let t=0;t<nTri;t++){
        let i0,i1,i2;
        if(idx){ const b=t*3; i0=idx[b]*3; i1=idx[b+1]*3; i2=idx[b+2]*3 }
        else { i0=t*9; i1=i0+3; i2=i0+6 }
        const ax=arr[i0],ay=arr[i0+1],az=arr[i0+2];
        const bx=arr[i1],by=arr[i1+1],bz=arr[i1+2];
        const cx=arr[i2],cy=arr[i2+1],cz=arr[i2+2];
        const da=nx*ax+ny*ay+nz*az+cn;
        const db=nx*bx+ny*by+nz*bz+cn;
        const dc=nx*cx+ny*cy+nz*cz+cn;
        const sa=da>eps, sb=db>eps, sc=dc>eps;
        if(sa===sb&&sb===sc) continue;           // 整面在同侧，不相交
        // 三条边里恰好两条会跨过平面；顶点正好落在平面上时用另一条补
        let px=0,py=0,pz=0,qx=0,qy=0,qz=0,got=0;
        const cut=(xa,ya,za,da_,xb,yb,zb,db_)=>{
          const d=da_-db_; if(Math.abs(d)<1e-12) return;
          const u=da_/d;
          const X=xa+(xb-xa)*u, Y=ya+(yb-ya)*u, Z=za+(zb-za)*u;
          if(got===0){ px=X;py=Y;pz=Z;got=1 } else if(got===1){ qx=X;qy=Y;qz=Z;got=2 }
        };
        if(sa!==sb) cut(ax,ay,az,da,bx,by,bz,db);
        if(got<2&&sb!==sc) cut(bx,by,bz,db,cx,cy,cz,dc);
        if(got<2&&sc!==sa) cut(cx,cy,cz,dc,ax,ay,az,da);
        if(got===2) pts.push(px,py,pz,qx,qy,qz);
      }
      const g=out.geometry;
      g.setAttribute('position',new THREE.BufferAttribute(new Float32Array(pts),3));
      g.computeBoundingSphere();
      out.matrixAutoUpdate=false;
      out.matrix.copy(this.pickMatrix());
      out.matrixWorldNeedsUpdate=true;
      this.sectionOutlineTris=pts.length/6; this._secSeg=pts;
      out.visible=this.sectionOn&&this.sectionShowLine&&pts.length>0;
      this.buildSectionFace(pts);
    },
    /* 断面「面」：把上一步算出的截面线段做扫描线奇偶填充，得到真实截面（不是贴图）。
       为什么不走 stencil 计数：那套只能填充「视线穿过实体的区域」，斜视时比真实
       截面大一圈，看着像贴了一层投影；CATIA 的切口是按几何求交出来的，只有
       扫描线/三角化这条路能做到。 */
    buildSectionFace(seg){
      const fill=this._sectionFill;
      if(!fill) return;
      const show=this.sectionOn&&this.sectionShowFace;
      if(!show||!seg.length){ fill.visible=false; return }

      const n=this._sectionPlane.normal;
      let up=new THREE.Vector3(0,1,0);
      if(Math.abs(n.dot(up))>0.9) up=new THREE.Vector3(1,0,0);
      const u=new THREE.Vector3().crossVectors(up,n).normalize();
      const v=new THREE.Vector3().crossVectors(n,u).normalize();

      // ── 去重 ────────────────────────────────────────────────────────────
      // 相邻三角面共边处会算出两条一模一样的线段；不去重会破坏下面的奇偶规则
      const q8=v=>Math.round(v*8)/8;
      const seen=new Set(); const es=[];
      for(let i=0;i<seg.length;i+=6){
        const ax=q8(seg[i]),ay=q8(seg[i+1]),az=q8(seg[i+2]);
        const bx=q8(seg[i+3]),by=q8(seg[i+4]),bz=q8(seg[i+5]);
        const k1=ax+','+ay+','+az, k2=bx+','+by+','+bz;
        if(k1===k2) continue;
        const kk=k1<k2?k1+'|'+k2:k2+'|'+k1;
        if(seen.has(kk)) continue;
        seen.add(kk);
        const p=new THREE.Vector3(ax,ay,az), r=new THREE.Vector3(bx,by,bz);
        es.push({x0:p.dot(u), y0:p.dot(v), x1:r.dot(u), y1:r.dot(v), p, r, ylo:0, yhi:0});
      }
      if(!es.length){ fill.visible=false; return }

      // ── 扫描线奇偶填充 ──────────────────────────────────────────────────
      // 为什么不用「追闭合环 + ShapeUtils 三角化」：Alias 是开放壳模型，相邻构造面
      // 不共边，截面拿到的是一堆开放弧段（实测 968 段只有 28 个悬空端点，但追出来的
      // 环只有 1 个），绝大多数轮廓进不了环，填出来是零星碎片。
      // 换成扫描线：水平线与所有线段求交、按 x 排序、奇偶配对成实心段。开放弧段也能
      // 正确识别内外（壳体的截面就是「外皮-内皮」之间那条带）。相邻扫描线之间用梯形
      // 连接，边缘是真实斜边而不是台阶。
      let ylo=1e30, yhi=-1e30;
      es.forEach(e=>{
        e.ylo=Math.min(e.y0,e.y1); e.yhi=Math.max(e.y0,e.y1);
        if(e.ylo<ylo) ylo=e.ylo; if(e.yhi>yhi) yhi=e.yhi;
      });
      es.sort((a,b)=>a.ylo-b.ylo);
      const BANDS=Math.min(900,Math.max(60,Math.round((yhi-ylo)/1.2)));
      const step=(yhi-ylo)/BANDS||1;
      let ptr=0; let act=[];
      const crossAt=y=>{
        while(ptr<es.length&&es[ptr].ylo<=y) act.push(es[ptr++]);
        act=act.filter(e=>e.yhi>y);
        const out=[];
        for(let i=0;i<act.length;i++){
          const e=act[i];
          e.t=(y-e.y0)/((e.y1-e.y0)||1e-12);
          out.push({x:e.x0+(e.x1-e.x0)*e.t, e, t:e.t});
        }
        out.sort((a,b)=>a.x-b.x);
        return out;
      };
      const v3=(c)=>{ const e=c.e, t=c.t; return [
        e.p.x+(e.r.x-e.p.x)*t, e.p.y+(e.r.y-e.p.y)*t, e.p.z+(e.r.z-e.p.z)*t ] };
      const pos=[];
      let prev=null, tris=0;
      // 每行取「最外两个交点」填实 —— 而不是逐对奇偶配对。
      // 奇偶配对在开放壳上会因为弧段进出而奇偶翻转，填出来是一条条横带（实测）；
      // 取外轮廓则每行都稳定，相邻行连成梯形，边缘就是真实截面轮廓。
      for(let k=0;k<=BANDS;k++){
        const cur=crossAt(ylo+step*k);
        if(prev&&prev.length>=2&&cur.length>=2){
          const a=v3(prev[0]), b=v3(prev[prev.length-1]);
          const c2=v3(cur[0]), d=v3(cur[cur.length-1]);
          pos.push(a[0],a[1],a[2], b[0],b[1],b[2], d[0],d[1],d[2]);
          pos.push(a[0],a[1],a[2], d[0],d[1],d[2], c2[0],c2[1],c2[2]);
          tris+=2;
        }
        prev=cur;
      }
      this._secDbg={edges:es.length, bands:BANDS, tris, raw:seg.length/6};
      if(!tris){ fill.visible=false; return }
      const fg=fill.geometry;
      fg.setAttribute('position',new THREE.Float32BufferAttribute(pos,3));
      fg.setIndex(null);
      fg.computeVertexNormals();
      fg.computeBoundingSphere();
      fill.matrixAutoUpdate=false;
      fill.matrix.copy(this.pickMatrix());
      fill.matrixWorldNeedsUpdate=true;
      fill.visible=true;
    },
    toggleSecShow(what){
      if(what==='line'){ this.sectionShowLine=!this.sectionShowLine; this.sectionShowLine?this.scheduleOutline():this.scheduleOutline() }
      else if(what==='face') this.sectionShowFace=!this.sectionShowFace;
      else this.sectionShowFrame=!this.sectionShowFrame;
      this.applyClip();
    },
    toggleSectionClip(){
      this.sectionClipOn=!this.sectionClipOn;
      this.applyClip();
    },
    togglePersist(){
      this.sectionPersist=!this.sectionPersist;
      if(!this.sectionPersist&&!this.sectionPanelOn) this.disableSection();
    },
    applyClip(){
      const on=this.sectionOn;
      const planes=(on&&this.sectionClipOn)?[this._sectionPlane]:[];
      const capOn=!!(on&&this.sectionShowFace);
      // 只有「有没有裁剪 / 有没有断面填充」变化才需要重编译材质；
      // 平面位置每帧都在变，但 GL 是从 plane 对象实时读的，不必 needsUpdate（否则拖动时 300 个材质重编译会卡死）
      const stamp=(planes.length?'1':'0')+(capOn?'1':'0');
      const dirty=this._clipStamp!==stamp;
      this._clipStamp=stamp;
      const paint=m=>{
        if(!m) return;
        m.clippingPlanes=planes;
        // 线框（LineBasicMaterial）也要裁，否则被切掉那半的线还留在画面里
        if(dirty) m.needsUpdate=true;
      };
      // 递归到子对象：线框是 mesh 的子节点，不一起裁的话被切掉那半的线会留在画面上
      const paintObj=o=>{
        if(!o) return;
        if(o.material) paint(o.material);
        if(o.children&&o.children.length) o.children.forEach(paintObj);
      };
      if(this.parts.length||this._frag){
        this.parts.forEach(p=>{const e=this._partMap&&this._partMap[p.id];if(e)paintObj(e.mesh)});
        if(this._frag)paintObj(this._frag.mesh);
      }
      (this._meshes||[]).forEach(paintObj);
      paintObj(this._mesh);
      if(this._sectionFill && !capOn) this._sectionFill.visible=false;
      if(this._sectionFrame) this._sectionFrame.visible=!!(on&&this.sectionShowFrame&&this.sectionPanelOn);
      if(this._sectionOutline) this._sectionOutline.visible=!!(on&&this.sectionShowLine&&this.sectionOutlineTris>0);
    },

    /* ==================== 斑马纹 ====================
       基于世界法线在屏幕空间的投影做明暗条带（类似 CATIA/UG 的斑马纹），
       用来肉眼检查曲面 G0/G1 连续性：条纹在接缝处断开=不连续，转折=曲率突变。 */
    toggleZebra(){
      this.zebraOn=!this.zebraOn;
      this.applyZebra();
    },
    /* 开关同步到场景里所有 Standard 材质：优先改 uZebra uniform（不重编译，
       取消的瞬间条纹就消失、颜色/光照完全恢复）；材质还没编译过（没有
       zebraShader）时退回 needsUpdate，让 onBeforeCompile 注入时带对初值。 */
    applyZebra(){
      const on=this.zebraOn, seen=new Set();
      const hit=m=>{
        if(!m) return;
        const list=Array.isArray(m)?m:[m];
        list.forEach(mm=>{
          if(!mm||!mm.isMeshStandardMaterial||seen.has(mm.uuid)) return;
          seen.add(mm.uuid);
          mm.userData.zebra=on;
          const s=mm.userData.zebraShader;
          if(s&&s.uniforms&&s.uniforms.uZebra) s.uniforms.uZebra.value=on?1:0;
          else mm.needsUpdate=true;
        });
      };
      const walk=o=>{
        if(!o) return;
        if(o.material) hit(o.material);
        if(o.children&&o.children.length) o.children.forEach(walk);
      };
      walk(this._mesh);
      (this._meshes||[]).forEach(walk);
      if(this._frag) walk(this._frag.mesh);
      this.parts.forEach(p=>{ const e=this._partMap&&this._partMap[p.id]; if(e) walk(e.mesh) });
      if(this._renderer) this._renderer.localClippingEnabled=true;
    },
    /* ==================== 曲面网格（方形 / NURBS 近似） ====================
       服务端预处理时把同一张 NURBS 曲面上、跨对角线且几乎共面的两片三角重新配成
       四边形，只把外框写进 CVM1。这里按索引取顶点画成绿色线框，覆盖在着色模型上：
       线是网格状而不是三角状，用来核对曲面分块/走向，最接近原始 NURBS 控制网。 */
    toggleQuad(){
      this.quadOn=!this.quadOn;
      if(!this.quadOn){
        if(this._quadOverlay) this._quadOverlay.visible=false;
        return;
      }
      if(!this._quadOverlay) this._buildQuadOverlay();
      if(this._quadOverlay){
        this._quadOverlay.visible=true;
      }else{
        this.quadOn=false;
        this.$message.warning('当前模型没有四边形网格数据，请重新生成网格缓存');
      }
    },
    _buildQuadOverlay(wireDraft){
      let arr=null;
      // 首选 v4 稀疏曲面网：后端按曲面 PCA 栅格化， line 端点已是 CAD 毫米坐标，
      // 只需跟着几何一起做 rotateX(-90°) 的 Z-up→Y-up 变换。
      const c=this._coarseGrid;
      if(c&&c.length){
        // 用主网格（干净）的包围盒定阈值，不能用 coarseGrid 自己的：
        // 后端 PCA 栅格化偶尔混入原点级的巨型脏点，把包围盒撑到公里级，
        // 线框模式下这些跨越全场的长直线会横穿画面。两端点都必须在模型附近。
        const mg=this._mesh&&this._mesh.geometry;
        if(mg) mg.computeBoundingBox();
        const bb=mg&&mg.boundingBox;
        const ctr=bb?bb.getCenter(new THREE.Vector3()):new THREE.Vector3();
        const diag=bb?bb.getSize(new THREE.Vector3()).length():1;
        // CAD 坐标是 Z-up(mm)，主网格已 rotateX(-90°) 变成 Y-up；这里 coarse 还是 CAD 坐标
        // （x, y=宽, z=高），转成与 ctr(three Y-up) 同一坐标再比：cx=cad.x, cy=cad.z, cz=-cad.y
        const lim=diag*0.6, maxLen=diag*0.06;
        const inside=(x,y,z)=>{
          const dx=x-ctr.x, dy=z-ctr.y, dz=-y-ctr.z;
          return dx*dx+dy*dy+dz*dz < lim*lim;
        };
        // 收集有效段（去掉脏点/长线）
        const segs=[];
        for(let i=0;i<c.length;i+=6){
          if(!inside(c[i],c[i+1],c[i+2]) || !inside(c[i+3],c[i+4],c[i+5])) continue;
          const dx=c[i+3]-c[i], dy=c[i+4]-c[i+1], dz=c[i+5]-c[i+2];
          if(dx*dx+dy*dy+dz*dz > maxLen*maxLen) continue;
          segs.push(i);
        }
        let out;
        // v10+ 的 coarse 是后端从 NURBS 参数域均匀采样的原生等参线，本身就是
        // 连贯长曲线，前端不必再串链/抽稀（否则反而丢掉小曲面的正常走向线）。
        // v4 及以下的 PCA 栅格线才需要前端补救。
        const nativeIso=(this._cvmVersion||0)>=9;
        if(wireDraft && nativeIso){
          out=[];
          for(const i of segs){
            out.push(c[i],c[i+2],-c[i+1], c[i+3],c[i+5],-c[i+4]);
          }
        }else if(wireDraft){
          // 旧 v4：把首尾相连的短段串成连续折线，再「整条」抽稀。
          // 若按单段抽稀会把每条走向线打成孤立短划（看起来碎）。
          const key=(x,y,z)=>Math.round(x)+','+Math.round(y)+','+Math.round(z);
          const ends=segs.map(i=>[key(c[i],c[i+1],c[i+2]),key(c[i+3],c[i+4],c[i+5])]);
          const byEnd=new Map();
          ends.forEach((e,si)=>{
            for(const k of e){ let l=byEnd.get(k); if(!l){l=[];byEnd.set(k,l)} l.push(si) }
          });
          const seen=new Uint8Array(segs.length);
          const chains=[];
          for(let si=0;si<segs.length;si++){
            if(seen[si]) continue;
            seen[si]=1;
            const chain=[si];
            // 从种子段的两端各向外扩展（每点最多接 2 段），串成一条连续折线
            for(const seedDir of [0,1]){
              let cur=si, atEnd=seedDir;
              while(true){
                const ek=ends[cur][atEnd];
                const nb=byEnd.get(ek)||[];
                let next=-1;
                for(const n of nb){ if(!seen[n]){ next=n; break } }
                if(next<0) break;
                seen[next]=1; chain.push(next);
                // next 从 ek 这端接上，下次要走它的另一端
                atEnd=(ends[next][0]===ek)?1:0;
                cur=next;
              }
            }
            chains.push(chain);
          }
          out=[];
          // 只保留较长的折线（连续的走向线），丢掉大量短碎线。
          // 阈值按折线长度的 90 分位取，保证不同模型自适应。
          const sorted=chains.map(ch=>ch.length).sort((a,b)=>a-b);
          const minLen=Math.max(8, sorted[Math.floor(sorted.length*0.9)]||8);
          for(const chain of chains){
            if(chain.length<minLen) continue;
            for(const si of chain){
              const i=segs[si];
              out.push(c[i],c[i+2],-c[i+1], c[i+3],c[i+5],-c[i+4]);
            }
          }
        }else{
          out=[];
          for(const i of segs){
            out.push(c[i],c[i+2],-c[i+1], c[i+3],c[i+5],-c[i+4]);
          }
        }
        arr=new Float32Array(out);
      }else{
        // 老缓存兜底：按面序抽稀真实四边形（每 8 个索引 = 一个方形）
        const q=this._quadEdges, geo=this._fullGeo;
        if(!q||!q.length||!geo||!geo.attributes.position) return;
        const p=geo.attributes.position.array, stride=this.quadStride||12, out=[];
        for(let k=0;k<q.length/8;k+=stride){
          const b=k*8;
          for(let j=0;j<8;j++){
            const v=q[b+j]*3;
            out.push(p[v],p[v+1],p[v+2]);
          }
        }
        arr=new Float32Array(out);
      }
      const g=new THREE.BufferGeometry();
      g.setAttribute('position',new THREE.BufferAttribute(arr,3));
      const m=new THREE.LineSegments(g,new THREE.LineBasicMaterial({
        color:0x5fe0a4, transparent:true, opacity:.75 }));
      m.renderOrder=4; m.matrixAutoUpdate=false;
      m.matrix.copy(this.pickMatrix()); m.matrixWorldNeedsUpdate=true;
      this._scene.add(m);
      this._quadOverlay=m;
    },
    setQuadStride(n){
      this.quadStride=n;
      if(this._quadOverlay){ this._scene.remove(this._quadOverlay); this._disposeObj(this._quadOverlay); this._quadOverlay=null }
      if(this.quadOn) this._buildQuadOverlay();
    },
    /* ============ 工作窗视图（多视口，scissor 分区渲染） ============
       单个 renderer/canvas 上用 scissor 切成多个子窗，每个子窗独立相机与视角。
       交互只在活动子窗生效：鼠标落下时按坐标找到子窗、把它的 sph/target 同步到
       全局 this._sph/_target 供现有交互逻辑复用。 */
    setWorkbenchLayout(layout){
      this.workbenchLayout=layout; this.workbenchMenu=false; this.wbenchMax=-1;
      this.workbenchActive=0;
      const n=layout==='single'?1:(layout==='quad'?4:(layout==='three'?3:2));
      const vp=this.$refs.vp, W=(vp&&vp.clientWidth)||1, H=(vp&&vp.clientHeight)||1;
      // 每次切布局都用新布局的默认视角（不能复用上次的角度，长度相同时会串）
      const DEF={single:['Perspective'],h2:['Perspective','Front'],v2:['Perspective','Right'],
        quad:['Perspective','Front','Right','Top'],three:['Perspective','Front','Right']};
      const angles=(DEF[layout]||['Perspective']).slice();
      this.workbenchAngles=angles.slice();
      const ANG={ Perspective:[0.9553,Math.PI/4], Front:[Math.PI/2,0], Back:[Math.PI/2,Math.PI],
                  Right:[Math.PI/2,Math.PI/2], Left:[Math.PI/2,-Math.PI/2], Top:[0.0001,0], Bottom:[Math.PI-0.0001,0] };
      this._wbStates=[];
      for(let i=0;i<n;i++){
        let cam;
        if(i===0 && this._baseCamera){ cam=this._baseCamera }
        else{
          cam=new THREE.PerspectiveCamera(32,W/H,0.1,4000);
        }
        const [phi,theta]=ANG[angles[i]]||ANG.Perspective;
        this._wbStates.push({
          cam, sph:new THREE.Spherical(this._home.r||95,phi,theta),
          target:new THREE.Vector3(), angle:angles[i],
        });
      }
      // 活动窗 = 0，把它的状态设为全局，供交互与 ViewCube 复用
      this._activateView(0);
      const rects=this.wbRects();
      this._wbStates.forEach((st,i)=>{
        const r=rects[i]; if(!r||!r[2]||!r[3]) return;
        st.cam.aspect=(W*r[2])/(H*r[3]); st.cam.updateProjectionMatrix();
      });
      // 布局切换改的是 canvas 内的分区，视口容器本身尺寸会在 Vue 渲染后才稳定。
      // 立刻读 clientHeight 可能拿到切换前的半窗高度，导致单窗口恢复后 aspect
      // 仍是半窗比例（模型被压扁）。下一帧强制重算一次。
      this.$nextTick(()=>requestAnimationFrame(()=>{ if(this._resize) this._resize() }));
    },
    _activateView(i){
      if(!this._wbStates||!this._wbStates[i]) return;
      this.workbenchActive=i;
      const st=this._wbStates[i];
      this._sph=st.sph; this._target=st.target; this._camera=st.cam;
      this.applyCam(st.cam);
    },
    setActiveView(i){ if(this.workbenchLayout==='single')return; this._activateView(i) },
    /* 鼠标坐标落在哪个子窗（返回索引），考虑最大化 */
    _viewAtPoint(clientX,clientY){
      if(this.wbenchMax>=0) return this.wbenchMax;
      const vp=this.$refs.vp; if(!vp) return 0;
      const r=vp.getBoundingClientRect();
      const fx=(clientX-r.left)/r.width, fy=(clientY-r.top)/r.height;
      const L=this.workbenchLayout;
      if(L==='h2') return fy<0.5?0:1;
      if(L==='v2') return fx<0.5?0:1;
      if(L==='quad') return (fy<0.5?0:2)+(fx<0.5?0:1);
      if(L==='three'){ // 上大窗 + 下两窗
        if(fy<0.5) return 0;
        return fx<0.5?1:2;
      }
      return 0;
    },
    /* 每个子窗的屏幕矩形（比例 0~1），供 scissor 与 DOM 标签共用 */
    wbRects(){
      const L=this.workbenchLayout;
      if(this.wbenchMax>=0){
        const a=[];
        for(let i=0;i<this.workbenchViews.length;i++) a.push(i===this.wbenchMax?[0,0,1,1]:[0,0,0,0]);
        return a;
      }
      if(L==='h2') return [[0,0,1,.5],[0,.5,1,.5]];
      if(L==='v2') return [[0,0,.5,1],[.5,0,.5,1]];
      if(L==='quad') return [[0,0,.5,.5],[.5,0,.5,.5],[0,.5,.5,.5],[.5,.5,.5,.5]];
      if(L==='three') return [[0,0,1,.5],[0,.5,.5,.5],[.5,.5,.5,.5]];
      return [[0,0,1,1]];
    },
    wbPaneStyle(id){
      const r=this.wbRects()[id]||[0,0,1,1];
      return {left:(r[0]*100)+'%', top:(r[1]*100)+'%', width:(r[2]*100)+'%', height:(r[3]*100)+'%'};
    },
    toggleMaxView(i){ if(this.workbenchLayout==='single')return; this.wbenchMax=this.wbenchMax===i?-1:i },
    cycleViewAngle(i){
      const order=['Perspective','Top','Front','Right','Back','Left','Bottom'];
      const st=this._wbStates&&this._wbStates[i]; if(!st) return;
      const k=(order.indexOf(st.angle)+1)%order.length;
      st.angle=order[k];
      const ANG={ Perspective:[0.9553,Math.PI/4], Front:[Math.PI/2,0], Back:[Math.PI/2,Math.PI],
                  Right:[Math.PI/2,Math.PI/2], Left:[Math.PI/2,-Math.PI/2], Top:[0.0001,0], Bottom:[Math.PI-0.0001,0] };
      const [phi,theta]=ANG[st.angle]||ANG.Perspective;
      st.sph.phi=phi; st.sph.theta=theta; st.target.set(0,0,0);
      // 更新响应式标签
      this.$set(this.workbenchAngles,i,st.angle);
      if(this.workbenchActive===i) this.applyCam(st.cam);
    },
    fit(){ this._sph.radius = this._home.r || 95; this.applyCam(this._camera) },
    resetView(){ this._sph.set(this._home.r,this._home.phi,this._home.theta); this._target.set(0,0,0); this.applyCam(this._camera) },
    isoView(){ this._sph.set(this._home.r||95, 0.9553, Math.PI/4); this.applyCam(this._camera) },
    snap(dir){
      const R=this._home.r||95, PI=Math.PI;
      // phi 是从 +Y 轴量的极角：0=正上方俯视（TOP），π=正下方仰视（BOTTOM）。
      // 四个侧面必须精确 phi=π/2（与模型同高、视线水平），否则会带一点俯角，看着"不是正视图"。
      // TOP/BOTTOM 用 0 / π 的精确值，applyCam 里会给相机换 up 轴避免 lookAt 退化。
      const map={ front:[R,PI/2,0], back:[R,PI/2,PI], top:[R,0,0], bottom:[R,PI,0],
                  right:[R,PI/2,PI/2], left:[R,PI/2,-PI/2] };
      const [r,phi,theta]=map[dir]||map.front;
      this._sph.set(r,phi,theta); this._target.set(0,0,0); this.applyCam(this._camera) },
    /* 两面交界面（棱）视角：把两个面的法线取平均，得到 45° 平分方向。
       例：FRONT(+Z)+RIGHT(+X) → 视线方向 (1,0,1)/√2 → phi=90°, theta=45°，
       此时两个面在画面里各占一半，能同时看清交线处的细节。 */
    snapEdge(faces, label){
      const SPH={ front:[Math.PI/2,0], back:[Math.PI/2,Math.PI], right:[Math.PI/2,Math.PI/2],
                  left:[Math.PI/2,-Math.PI/2], top:[0.0001,0], bottom:[Math.PI-0.0001,0] };
      const vec=f=>{ const s=SPH[f]||SPH.front; return [Math.sin(s[0])*Math.sin(s[1]), Math.cos(s[0]), Math.sin(s[0])*Math.cos(s[1])] };
      const [a,b]=(faces&&faces.length===2?faces:['front','right']).map(vec);
      let x=a[0]+b[0], y=a[1]+b[1], z=a[2]+b[2];
      const len=Math.hypot(x,y,z)||1;
      const phi=Math.acos(Math.max(-1,Math.min(1,y/len)));
      const theta=Math.atan2(x,z);
      const R=this._sph.radius||this._home.r||95;
      this._sph.set(R, phi, theta); this._target.set(0,0,0); this.applyCam(this._camera);
      this.$message({ message:'两面视角：'+(label||(faces||[]).join(' + ')), type:'info', duration:1600 });
    },
    /* 真实快照：
       - WIRE：Alias 通道，直接把 three.js 中的 Alias 真实网格渲染成 PNG（不走 eDrawings）
       - 其它专有格式：调用后台用本机 eDrawings 渲染真实几何
       silent=true 时用于默认自动加载：不弹提示、失败静默退回代理几何 */
    loadRealSnap(refresh, silent){
      if(this.snapLoading) return;
      if(this.ext()==='wire'){ this.loadAliasSnap(refresh, silent); return; }
      this.snapLoading=true;
      const tok=localStorage.getItem('orange_token')||'';
      const url=`/api/asset-server/asset/${this.asset.id}/snapshot${refresh?'?refresh=1':''}`;
      fetch(url,{headers:{Authorization:'Bearer '+tok},cache:'no-store'})
        .then(async r=>{
          if(!r.ok){
            let msg='渲染失败';
            try{ const j=await r.json(); msg=j.error||msg }catch(e){}
            throw new Error(msg);
          }
          return r.blob();
        })
        .then(b=>{
          if(this.realSnap) URL.revokeObjectURL(this.realSnap);
          this.realSnap=URL.createObjectURL(b);
          if(!silent) this.$message.success('已生成 eDrawings 真实渲染快照');
        })
        .catch(e=>{
          if(silent){
            // 默认加载失败：保留代理几何，仅在格式标签提示，避免打断
            this.formatTag=(FORMAT_LABEL[this.ext()]||'专有 CAD')+' · 代理预览';
          } else {
            const m=e.message||'渲染失败';
            // eDrawings 在本机崩溃/白屏时，明确告知并给出可行的替代路径，
            // 而不是让用户对着空白快照或一句“渲染失败”发懵。
            const edwCrash=/崩溃|0xc0000005|空白|无法启动|超时/i.test(m);
            this.$message({
              type:'error', duration:edwCrash?9000:6000,
              message: edwCrash
                ? (m+'。可点「真实网格」用已缓存的几何查看；这是本机 eDrawings 环境问题，非模型损坏。')
                : m
            });
          }
        })
        .finally(()=>{ this.snapLoading=false });
    },
    /* WIRE 真实快照：首选 VRED 直接读 WIRE 的原生 NURBS 曲面渲染——车身连续无缝，
       不像 AlToObj->STL 那样因三角化产生开放壳/散架；失败再退回 WebGL 网格导出。 */
    loadAliasSnap(refresh, silent){
      if(this.snapLoading) return;
      this.snapLoading=true;
      const tok=localStorage.getItem('orange_token')||'';
      const url=`/api/asset-server/asset/${this.asset.id}/snapshot?engine=vred${refresh?'&refresh=1':''}`;
      fetch(url,{headers:{Authorization:'Bearer '+tok},cache:'no-store'})
        .then(async r=>{
          if(!r.ok){ const j=await r.json().catch(()=>({})); throw new Error(j.error||('HTTP '+r.status)) }
          const blob=await r.blob();
          if(this.realSnap && this.realSnap.indexOf('blob:')===0) URL.revokeObjectURL(this.realSnap);
          this.realSnap=URL.createObjectURL(blob);
          this.snapEngine='vred';
          if(!silent) this.$message.success('已生成 Alias 原生渲染快照（VRED）');
          this.snapLoading=false;
        })
        .catch(e=>{
          console.warn('[VRED] 原生快照失败，回退 WebGL：',e);
          this.snapLoading=false;
          if(silent) return;
          this.$message({type:'warning',message:'VRED 原生渲染失败，改用网格快照：'+e.message});
          this._grabWebglSnap(false);
        });
    },
    /* 回退：把已加载的 three.js 网格画面导出成 PNG（三角网格渲染，可能有开放边） */
    _grabWebglSnap(silent){
      if(this.snapLoading && silent) return;
      this.snapLoading=true;
      const grab=()=>{
        // 深灰不透明背景渲染一帧，避免透明 PNG 在浅灰浮层上看不清白色模型
        const r=this._renderer, sc=this._scene, cam=this._camera;
        if(!r||!cam){ this.snapLoading=false; return; }
        const prevBg=sc.background;
        sc.background=new THREE.Color(0x2b2d31);
        try{ r.render(sc,cam); }catch(e){}
        let dataUrl=null;
        try{ dataUrl=r.domElement.toDataURL('image/png'); }catch(e){}
        sc.background=prevBg;
        try{ r.render(sc,cam); }catch(e){}
        if(dataUrl){
          if(this.realSnap && this.realSnap.indexOf('blob:')===0) URL.revokeObjectURL(this.realSnap);
          this.realSnap=dataUrl;
          if(!silent) this.$message.success('已生成 Alias 真实渲染快照');
        } else if(!silent){
          this.$message({type:'error',message:'Alias 快照导出失败，请确认浏览器已启用 WebGL'});
        }
        this.snapLoading=false;
      };
      if(this.meshState==='ready' && this._mesh){ grab(); return; }
      // silent 兜底来自真实网格转换失败：此时已无可用网格，静默返回，避免与 loadRealMesh 互相递归
      if(silent){ this.snapLoading=false; return; }
      // 用户主动点击：网格未就绪则触发 Alias 转换，然后轮询等待
      if(this.meshState==='idle'||this.meshState==='failed') this.loadRealMesh(false, true);
      let tries=0;
      const wait=()=>{
        if(this.meshState==='ready' && this._mesh){ grab(); return; }
        if(this.meshState==='failed'){
          this.snapLoading=false;
          if(!silent) this.$message({type:'error',message:'Alias 几何转换失败，无法生成快照'});
          return;
        }
        if(++tries>360){ this.snapLoading=false;
          if(!silent) this.$message({type:'error',message:'Alias 几何转换超时'}); return; }
        this._aliasSnapTimer=setTimeout(wait,500);
      };
      wait();
    },
    /* 导出当前 WebGL 画面作为素材缩略图（批量渲染脚本调用）。
       参考站点是上传时用 Alias 离线渲染一张模型图存 OSS；我们复用已加载的
       CVM1 网格，用 three.js 渲染一帧回传服务端保存。 */
    exportThumbnail(){
      const r=this._renderer, sc=this._scene, cam=this._camera;
      if(!r||!cam||!this._mesh){ return Promise.reject(new Error('模型尚未就绪')) }
      const prevBg=sc.background, prevGrid=this._grid?this._grid.visible:null;
      const prevPos=cam.position.clone(), prevQuat=cam.quaternion.clone(), prevTarget=this._target&&this._target.clone();
      const dpr=r.getPixelRatio();
      const oldW=r.domElement.width/dpr, oldH=r.domElement.height/dpr;  // CSS 逻辑尺寸
      // 参考站点的缩略图：浅灰背景 + 居中整车铺满画面，无栅格
      sc.background=new THREE.Color(0xdcdfe4);
      if(this._grid) this._grid.visible=false;
      let dataUrl=null;
      try{
        // 临时把画布设成 760x512，用等轴测相机对准包围盒，让模型占满画面
        r.setSize(760,512,false);
        const box=new THREE.Box3().setFromObject(this._mesh);
        const c=box.getCenter(new THREE.Vector3()), size=box.getSize(new THREE.Vector3());
        const radius=Math.max(size.x,size.y,size.z)/2||1;
        const tmp=new THREE.PerspectiveCamera(cam.fov,760/512,cam.near,cam.far);
        tmp.position.set(c.x+radius*1.9, c.y+radius*1.35, c.z+radius*1.9);
        tmp.lookAt(c); tmp.updateMatrixWorld();
        r.render(sc,tmp);
        dataUrl=r.domElement.toDataURL('image/png');
      }catch(e){}
      // 恢复查看器：尺寸、背景、栅格、相机
      try{ r.setSize(oldW,oldH,false) }catch(e){}
      sc.background=prevBg;
      if(this._grid && prevGrid!==null) this._grid.visible=prevGrid;
      cam.position.copy(prevPos); cam.quaternion.copy(prevQuat);
      if(this._target && prevTarget) this._target.copy(prevTarget);
      try{ cam.updateMatrixWorld(); r.render(sc,cam) }catch(e){}
      if(!dataUrl) return Promise.reject(new Error('canvas 导出失败'));
      const tok=localStorage.getItem('orange_token')||'';
      return fetch(`/api/asset-server/asset/${this.asset.id}/thumbnail/render`,{
        method:'POST', headers:{'Content-Type':'application/json',Authorization:'Bearer '+tok},
        body:JSON.stringify({png:dataUrl})
      }).then(async res=>{ const j=await res.json().catch(()=>({})); if(!res.ok) throw new Error(j.detail||'保存失败'); return j });
    },
    /* ===== 真实网格：eDrawings 把专有格式转成 STL，three.js 实时渲染（可旋转/缩放/测量/分析） ===== */
    loadRealMesh(refresh, silent){
      if(this.meshState==='converting') return;
      const tok=localStorage.getItem('orange_token')||'';
      const url=`/api/asset-server/asset/${this.asset.id}/mesh${refresh?'?refresh=1':''}`;
      this.meshState='converting';
      fetch(url,{headers:{Authorization:'Bearer '+tok},cache:'no-store'})
        .then(async r=>{
          if(r.status===200){
            this._takeMeshTol(r);
            const buf=await r.arrayBuffer();
            if(this.applyMeshBuffer(buf)){ this.meshState='ready'; this.isProxy=false; }
            else { this.meshState='failed'; }
            return;
          }
          if(r.status===202){ this.pollMesh(tok,0); return; }
          let msg='转换失败';
          try{ const j=await r.json(); msg=j.msg||j.error||msg }catch(e){}
          throw new Error(msg);
        })
        .catch(e=>{
          this.meshState='failed';
          if(!silent) this.$message({type:'warning',duration:6000,message:'真实几何转换失败：'+(e.message||e)});
          this.loadRealSnap(false,true);   // 兜底：静态快照
        });
    },
    /* 服务端在响应头里带回本次网格的实际弦高容差（mm）；eDrawings 转的没有这个头，保持 0 */
    _takeMeshTol(r){
      const tol=parseFloat(r.headers.get('X-Mesh-Tol')||'0');
      this.meshTol=(tol>0)?tol:0;
    },
    pollMesh(tok, tries){
      if(tries>150){ this.meshState='failed'; this.loadRealSnap(false,true); return; }
      clearTimeout(this._meshTimer);
      this._meshTimer=setTimeout(()=>{
        fetch(`/api/asset-server/asset/${this.asset.id}/mesh`,{headers:{Authorization:'Bearer '+tok},cache:'no-store'})
          .then(async r=>{
            if(r.status===200){
              this._takeMeshTol(r);
              const buf=await r.arrayBuffer();
              if(this.applyMeshBuffer(buf)){ this.meshState='ready'; this.isProxy=false; }
              else this.pollMesh(tok,tries+1);
              return;
            }
            if(r.status===202){ this.pollMesh(tok,tries+1); return; }
            let msg='转换失败'; try{const j=await r.json();msg=j.msg||msg}catch(e){}
            throw new Error(msg);
          })
          .catch(()=>{ this.meshState='failed'; this.loadRealSnap(false,true); });
      },2500);
    },
    _disposeObj(o){
      try{
        o.traverse(c=>{
          if(c.geometry) c.geometry.dispose();
          if(c.material){ (Array.isArray(c.material)?c.material:[c.material]).forEach(m=>m&&m.dispose&&m.dispose()); }
        });
      }catch(e){}
    },
    /* 把 STL / CVM1 二进制解析成 three.js 网格替换掉代理几何 */
    applyMeshBuffer(buf){
      if(this.applyPreparedMesh(buf)) return true;
      try{
        let geo=new STLLoader().parse(buf);
        // eDrawings 导出沿用 CATIA 的 Z 轴向上；three.js 是 Y 轴向上，转 -90° 让模型“立起来”
        geo.rotateX(-Math.PI/2);
        this._zUp = true;   // 记下做过轴向转换，分析面板据此把尺寸换回 CAD 的 X/Y/Z
        // STL 是非索引几何，直接 computeVertexNormals 得到面法线（每个三角面一个明暗块=flat）。
        // 先按顶点位置合并再算法线得到平滑法线（smooth shading），消除“全是三角形”的观感。
        try{
          if(geo.attributes.normal) geo.deleteAttribute('normal');
          geo = mergeVertices(geo, 1e-4);
          geo.computeVertexNormals();
        }catch(e){ console.warn('[CadViewer] smooth failed, fallback:',e); geo.computeVertexNormals() }
        const tris=(geo.index ? geo.index.count : (geo.attributes.position && geo.attributes.position.count)) / 3 || 0;
        if(!tris) return false;
        // 阈值 32°：只保留明显锐边，曲面上的细分三角边不再显示
        return this._installMesh(geo, new THREE.EdgesGeometry(geo, 32), tris);
      }catch(e){ console.error('[CadViewer] mesh parse fail:', e); return false; }
    },
    /* CVM1：服务端预处理好的索引几何。
       好处：① 前端不用再做 mergeVertices（几十万面时那步要卡 5-10 秒）
             ② 法线是「按二面角分组」算的——曲面内平滑、硬边锐利，不再糊成塑料
             ③ 直接带硬边索引，线框只画真正的棱，不会满屏三角噪点 */
    applyPreparedMesh(buf){
      try{
        const dv=new DataView(buf);
        const magic=String.fromCharCode(dv.getUint8(0),dv.getUint8(1),dv.getUint8(2),dv.getUint8(3));
        if(magic!=='CVM1') return false;
        const nV=dv.getUint32(8,true), nI=dv.getUint32(12,true), nE=dv.getUint32(16,true), mLen=dv.getUint32(20,true);
        const meta=JSON.parse(new TextDecoder().decode(new Uint8Array(buf,24,mLen)));
        let off=24+mLen;
        const pos=new Float32Array(buf.slice(off,off+nV*12)); off+=nV*12;
        const nrm=new Float32Array(buf.slice(off,off+nV*12)); off+=nV*12;
        const idx=new Uint32Array(buf.slice(off,off+nI*4)); off+=nI*4;
        const edg=nE?new Uint32Array(buf.slice(off,off+nE*4)):null;
        off+=nE*4;
        // v2：每个三角面属于哪个 CAD 曲面（Alias 曲面分组 + 平滑合并而来），用于按「面」拾取
        const ver=dv.getUint32(4,true);
        this._cvmVersion=ver;   // v10+ 的 coarse 是后端原生等参线，前端无需折线抽稀
        const nT=nI/3|0;
        const patch=(ver>=2 && meta.faces && off+nT*4<=buf.byteLength) ? new Uint32Array(buf.slice(off,off+nT*4)) : null;
        if(patch) off+=nT*4;
        // v3：四边形网格边（NURBS 三角化前的方形控制网），后端把相邻共面三角配对后写入
        let qedges=null, coarse=null;
        if(ver>=3 && meta.quadEdges && off+meta.quadEdges*8<=buf.byteLength){
          qedges=new Uint32Array(buf.slice(off,off+meta.quadEdges*8));
          off+=meta.quadEdges*8;
        }
        // v4：按曲面 PCA 栅格化的稀疏方形网（端点坐标，CAD mm）
        if(ver>=4 && meta.coarseSegs && off+meta.coarseSegs*24<=buf.byteLength){
          coarse=new Float32Array(buf.slice(off,off+meta.coarseSegs*24));
        }
        const geo=new THREE.BufferGeometry();
        geo.setAttribute('position',new THREE.BufferAttribute(pos,3));
        geo.setAttribute('normal',new THREE.BufferAttribute(nrm,3));
        geo.setIndex(new THREE.BufferAttribute(idx,1));
        geo.rotateX(-Math.PI/2);     // 同 STL 分支：CATIA 的 Z-up -> three.js 的 Y-up
        this._zUp=true;
        // 硬边线：拷贝一份位置，避免与主体几何共用 attribute（分件替换几何时会被释放）
        let wireGeo=null;
        if(edg && edg.length){
          const wp=new Float32Array(edg.length*3);
          for(let i=0;i<edg.length;i++){ const v=edg[i]*3; wp[i*3]=pos[v]; wp[i*3+1]=pos[v+1]; wp[i*3+2]=pos[v+2] }
          wireGeo=new THREE.BufferGeometry();
          wireGeo.setAttribute('position',new THREE.BufferAttribute(wp,3));
        }
        const tris=nI/3||meta.tris||0;
        if(!tris) return false;
        return this._installMesh(geo, wireGeo, tris, patch, meta.faces||0, qedges, coarse);
      }catch(e){ console.warn('[CadViewer] CVM1 parse fail, fallback to STL:',e); return false }
    },
    /* 公共收尾：清场 -> 建 mesh（+ 线框）-> 刷新标签/分析/取景 */
    _installMesh(geo, wireGeo, tris, patch, nFace, qedges, coarse){
      // 换模型：上一份四边形网格线整体作废
      if(this._quadOverlay){ this._scene.remove(this._quadOverlay); this._disposeObj(this._quadOverlay); this._quadOverlay=null }
      this._quadEdges=qedges||null; this._coarseGrid=coarse||null; this.quadOn=false;
      // 分件模式下换模型：整件网格被暂存着（不在场景里），geometry 在下面释放，
      // 这里把它和线框/材质引用一起清掉，避免悬空引用
      if(this._wholeMesh){
        // 不在场景里（分件模式）时这里释放；在场景里的随后会被下面的清场统一释放
        if(!this._group.children.includes(this._wholeMesh)) this._disposeObj(this._wholeMesh);
        this._wholeMesh=null;
      }
      // 上一份整件几何若已不在场景里（分件模式下换模型），这里顺手释放
      if(this._fullGeo && this._fullGeo!==geo &&
         !this._group.children.some(c=>c.geometry===this._fullGeo)) this._fullGeo.dispose();
      [...this._group.children].forEach(c=>{ this._group.remove(c); this._disposeObj(c); });
      const mesh=new THREE.Mesh(geo, this.partMaterial(null));
      if(wireGeo){
        const wire=new THREE.LineSegments(wireGeo,
          new THREE.LineBasicMaterial({ color:0x22262b, transparent:true, opacity:.95 }));
        mesh.userData.wire=wire; mesh.add(wire);
        this._wire=wire;
      }else{ mesh.userData.wire=null; this._wire=null }
      this._group.add(mesh);
      this._meshes=[mesh]; this._mesh=mesh;
      // CAD 面编号：三角面 index -> 曲面 id，点选时整块曲面高亮（对齐专业 CAD 查看器）
      this._patch=patch||null; this._faceCount=nFace||0;
      // 分件后整件网格会被替换掉，但几何先留着：分件几何与它同一坐标空间，
      // 「面」拾取要靠它还原原始三角面 -> 曲面 id
      this._fullGeo=geo;
      // 换回整件网格时清掉分件状态，避免两套对象同时存在
      this._wires=[]; this._partGroup=null; this._partMap={}; this._frag=null; this._isoId=null;
      this._edgeSets=null; this.parts=[]; this.fragCount=0; this.fragFaces=0; this.partsState='idle';
      this.meshTri=tris;
      const alias=this.ext()==='wire';
      const src = alias ? 'Alias 原生曲面' : 'eDrawings 真实几何';
      this.formatTag=(alias?'Alias 曲面网格 · ':'STL 实体网格 · ')+src+'（'+tris.toLocaleString()+' 面'
        + (this._faceCount?(' / '+this._faceCount.toLocaleString()+' 个曲面'):'')
        + (this.meshTol>0?(' · 精度 '+String(+this.meshTol.toFixed(3))+' mm'):'')
        + (this._quadEdges&&this._quadEdges.length?(' · 方形网 '+Math.round(this._quadEdges.length/4).toLocaleString()+' 段'):'')+'）';
      this.isProxy=false; this.loading=false;
      // 记下整件网格的原始标签，关闭零件面板时按这个还原
      this._wholeFormatTag=this.formatTag;
      this.collectMeshes(mesh);   // 触发分析计算
      this.fitReal(mesh);
      this.applyLook();           // 套用当前材质/配色（半透明模式也一并生效）
      if(this.sectionOn) this.refreshSection();   // 断面跟随新模型
      if(this.realSnap){ URL.revokeObjectURL(this.realSnap); this.realSnap=null }
      return true;
    },
    /* ==================== 零件 / 图层 ==================== */
    hx(v){ return '#'+('000000'+((v>>>0)&0xffffff).toString(16)).slice(-6) },
    toggleParts(){
      if(this.partsMode){
        // 关闭面板：还原成拆分前的整件白模，保留当前镜头视角
        this.partsMode=false;
        this.restoreWholeMesh();
      } else {
        this.partsMode=true;
        if(this.partsState==='idle') this.loadParts(false);
      }
    },
    /* 退出零件模式：把暂存的整件网格放回场景，清掉分件与着色，回到白模初始外观。
       不动相机 —— 用户在分件模式里转过的视角原样保留。 */
    restoreWholeMesh(){
      if(this._partsRAF){ cancelAnimationFrame(this._partsRAF); this._partsRAF=0 }
      this.clearSelection();
      // 释放分件（整件网格在 buildParts 里是移出场景而非释放，可以直接拿回来）
      if(this._partGroup){ this._disposeObj(this._partGroup); this._group.remove(this._partGroup) }
      this._partGroup=null; this._partMap={}; this._frag=null; this._isoId=null;
      this.parts=[]; this.fragCount=0; this.fragFaces=0; this.fragHidden=false; this.fragColor=null;
      this.partSel=''; this.partsState='idle'; this.partsBuild=null; this.partsError='';
      this.matPreset='white'; this.partColorMode='auto';
      if(this._wholeMesh){
        if(!this._group.children.includes(this._wholeMesh)) this._group.add(this._wholeMesh);
        this._mesh=this._wholeMesh; this._meshes=[this._wholeMesh];
        this._wire=this._wholeMesh.userData.wire||null; this._wires=[]; this._edgeSets=null;
        this.formatTag=this._wholeFormatTag||this.formatTag;
        this.collectMeshes(this._wholeMesh);
        this.applyLook();
      }
    },
    setPreset(k){ this.matPreset=k; this.applyLook() },
    setColorMode(m){ this.partColorMode=m; this.applyLook() },
    /* 零件的最终颜色：手工指定 > 自动分件色 / 统一颜色 */
    effColorHex(p){
      const preset=this.matPresets[this.matPreset]||this.matPresets.white;
      if(p){ if(p.color!=null) return p.color }
      else if(this.fragColor!=null) return this.fragColor;
      if(this.partColorMode==='auto' && p) return p.auto;
      return preset.color;
    },
    /* 自动分件色：黄金角取色，相邻零件颜色差异大又不会太艳 */
    partAutoColor(i){ const c=new THREE.Color(); c.setHSL(((i*137.508)%360)/360, .62, .52); return c.getHex() },
    /* 给材质注入斑马纹 shader。
       条纹取向用「反射向量在观察空间的 x/y 分量」而不是法线夹角：
       这样横向(U)/纵向(V)是两组真正互相垂直的条纹，曲面上连续流动，
       等价于 CATIA/UG 的环境条纹检查（isophote），能一眼看出 G0/G1 断裂。 */
    _installZebra(mat){
      mat.userData.zebra=false;
      const dirVal=()=>this.zebraDir==='u'?0:(this.zebraDir==='v'?1:2);
      mat.onBeforeCompile=(shader)=>{
        shader.vertexShader=shader.vertexShader
          .replace('#include <common>','#include <common>\nvarying vec3 vWNormal;\nvarying vec3 vViewDir;')
          .replace('#include <worldpos_vertex>',
            `#include <worldpos_vertex>
             vWNormal=normalize(mat3(modelMatrix)*objectNormal);
             vViewDir=normalize(cameraPosition-(modelMatrix*vec4(transformed,1.0)).xyz);`);
        shader.fragmentShader=shader.fragmentShader
          .replace('#include <common>',
            '#include <common>\nvarying vec3 vWNormal;\nvarying vec3 vViewDir;\n'+
            'uniform float uZebra;\nuniform float uZebraDir;\nuniform float uZebraFreq;\nuniform float uZebraWidth;')
          .replace('#include <dithering_fragment>',
            `#include <dithering_fragment>
             if(uZebra>0.5){
               vec3 N=normalize(vWNormal);
               vec3 V=normalize(vViewDir);
               vec3 R=normalize(reflect(-V,N));
               // 反射向量转到观察空间：x 对应屏幕横向、y 对应屏幕纵向
               vec3 Rv=(viewMatrix*vec4(R,0.0)).xyz;
               float a=Rv.y*uZebraFreq;                  // 横向条纹（沿纵向变化）
               float b=Rv.x*uZebraFreq;                  // 纵向条纹（沿横向变化）
               float c=(Rv.x+Rv.y)*0.7071*uZebraFreq;    // 斜向条纹（45°，三向用）
               // 粗细：把 smoothstep 的阈值整体平移，正 → 亮带变窄，负 → 亮带变宽
               float bias=(0.5-uZebraWidth)*1.6;
               float wa=fwidth(a)*1.5+0.02;
               float wb=fwidth(b)*1.5+0.02;
               float wc=fwidth(c)*1.5+0.02;
               // bias 作用在 sin 上（等价于平移 smoothstep 阈值），保证 wa 始终为正
               float ba=smoothstep(-wa,wa,sin(a)-bias);
               float bb=smoothstep(-wb,wb,sin(b)-bias);
               float bc=smoothstep(-wc,wc,sin(c)-bias);
               float z = uZebraDir<0.5 ? ba : (uZebraDir<1.5 ? bb : max(max(ba,bb),bc));
               vec3 zc=mix(vec3(0.13,0.15,0.19),vec3(0.95,0.96,0.98),z);
               gl_FragColor.rgb=zc;
             }`);
        shader.uniforms.uZebra={value:mat.userData.zebra?1:0};
        shader.uniforms.uZebraDir={value:dirVal()};
        shader.uniforms.uZebraFreq={value:this.zebraFreq};
        shader.uniforms.uZebraWidth={value:this.zebraWidth/100};
        mat.userData.zebraShader=shader;
      };
      mat.customProgramCacheKey=()=> 'zebra-'+(mat.userData.zebra?'1':'0');
    },
    /* 方向/密度/粗细只改 uniform，不触发重编译 */
    updateZebra(){
      const paint=m=>{
        const s=m&&m.userData&&m.userData.zebraShader;
        if(!s) return;
        s.uniforms.uZebraDir.value=this.zebraDir==='u'?0:(this.zebraDir==='v'?1:2);
        s.uniforms.uZebraFreq.value=this.zebraFreq;
        if(s.uniforms.uZebraWidth) s.uniforms.uZebraWidth.value=this.zebraWidth/100;
      };
      this.parts.forEach(p=>{const e=this._partMap&&this._partMap[p.id];if(e)paint(e.mesh.material)});
      if(this._frag)paint(this._frag.mesh.material);
      (this._meshes||[]).forEach(o=>{ if(o&&o.isMesh) paint(o.material) });
      if(this._mesh&&this._mesh.material) paint(this._mesh.material);
    },
    setZebraDir(d){ this.zebraDir=d; this.updateZebra() },
    partMaterial(p){
      const preset=this.matPresets[this.matPreset]||this.matPresets.white;
      const xray=this.shadeMode===3;
      const mat=new THREE.MeshStandardMaterial({
        color:this.effColorHex(p), metalness:preset.metalness, roughness:preset.roughness,
        envMap:preset.metalness>.3?(this._envTex||null):null, envMapIntensity:preset.envInt||1,
        side:THREE.DoubleSide, transparent:xray, opacity:xray?.34:1, depthWrite:!xray });
      this._installZebra(mat);
      mat.userData.zebra=this.zebraOn;
      if(this.sectionOn && this.sectionClipOn && this._sectionPlane) mat.clippingPlanes=[this._sectionPlane];
      return mat;
    },
    /* 外观统一刷新：材质预设 + 配色模式 + 半透明 X-ray */
    applyLook(){
      const preset=this.matPresets[this.matPreset]||this.matPresets.white;
      const xray=this.shadeMode===3;
      const paint=(mat,hex)=>{
        if(!mat) return;
        mat.color.setHex(hex);
        mat.metalness=preset.metalness; mat.roughness=preset.roughness;
        mat.envMap=preset.metalness>.3?(this._envTex||null):null;
        mat.envMapIntensity=preset.envInt||1;
        mat.transparent=xray; mat.opacity=xray?.34:1; mat.depthWrite=!xray;
        mat.side=THREE.DoubleSide; mat.needsUpdate=true;
      };
      if(this.parts.length || this._frag){
        this.parts.forEach(p=>{ const e=this._partMap&&this._partMap[p.id]; if(e) paint(e.mesh.material, this.effColorHex(p)) });
        if(this._frag) paint(this._frag.mesh.material, this.effColorHex(null));
      } else {
        (this._meshes||[]).forEach(o=>{ if(o.isMesh) paint(o.material, preset.color) });
      }
    },
    /* 拉取「用户改过的零件名」，失败不阻断看图（只是名字回到「零件 N」） */
    fetchPartNames(){
      const tok=localStorage.getItem('orange_token')||'';
      return fetch(`/api/asset-server/asset/${this.asset.id}/parts/names`,
        {headers:{Authorization:'Bearer '+tok}})
        .then(r=> r.ok ? r.json() : {})
        .then(m=> (m && typeof m==='object') ? m : {})
        .catch(()=> ({}));
    },
    loadParts(force){
      if(this.partsState==='loading' || this.partsState==='building') return;
      this.partsState='loading'; this.partsError='';
      this.renameKey=''; this.renameDraft='';
      const tok=localStorage.getItem('orange_token')||'';
      const url=`/api/asset-server/asset/${this.asset.id}/parts${force?'?t='+Date.now():''}`;
      const namesP=this.fetchPartNames();
      Promise.all([namesP, fetch(url,{headers:{Authorization:'Bearer '+tok}})])
        .then(async ([names, r])=>{
          // 面板已在下载途中被关掉：别再构建分件，否则关了面板模型却变成分件着色
          if(!this.partsMode) return;
          if(r.status===409) throw new Error('真实网格还没转换完成，等「真实网格」就绪后再拆分');
          if(!r.ok){
            // 服务端把失败原因放在 JSON 的 msg 里，透出来比只显示 HTTP 500 有用得多
            let why='';
            try{ const j=await r.json(); why=(j&&(j.msg||j.detail))||'' }catch(_){}
            throw new Error(why || ('服务端返回 '+r.status));
          }
          const buf=await r.arrayBuffer();
          const dv=new DataView(buf);
          if(buf.byteLength<16) throw new Error('分件数据为空');
          const magic=String.fromCharCode(dv.getUint8(0),dv.getUint8(1),dv.getUint8(2),dv.getUint8(3));
          if(magic!=='CVP1') throw new Error('分件数据格式不符（'+magic+'）');
          const metaLen=dv.getUint32(4,true);
          if(8+metaLen>buf.byteLength) throw new Error('分件数据头损坏');
          const meta=JSON.parse(new TextDecoder('utf-8').decode(new Uint8Array(buf,8,metaLen)));
          this.partNameMap=names||{};
          // meta 长度已按 4 字节对齐，可以直接建 Float32Array 视图（零拷贝）
          const pos=new Float32Array(buf, 8+metaLen);
          this.buildParts(meta, pos);
        })
        .catch(e=>{
          this.partsState='failed'; this.partsError=e.message||String(e);
          this.$message({type:'warning',duration:6000,message:'零件拆分失败：'+(e.message||e)});
        });
    },
    /* 分块构件：每帧最多干 26ms，避免上千块把主线程卡死 */
    buildParts(meta, pos){
      if(this._partsRAF){ cancelAnimationFrame(this._partsRAF); this._partsRAF=0 }
      this.clearSelection();
      // 清掉整件网格/旧分件（此时是替换关系，不是叠加）
      // 整件网格先移出场景但**不释放**：关闭零件面板时要原样还原成白模；
      // 它的几何 _fullGeo 同时供「面」拾取用，材质/线框也一并留着
      const keep=this._fullGeo;
      [...this._group.children].forEach(c=>{
        this._group.remove(c);
        if(c.geometry===keep) this._wholeMesh=c;
        else this._disposeObj(c);
      });
      this._wire=null; this._wires=[]; this._mesh=null; this._meshes=[]; this._edgeSets=null;
      const inner=new THREE.Group(); this._group.add(inner); this._partGroup=inner;

      const all=(meta.parts||[]);
      const indiv=all.slice(0, MAX_INDIV);
      const rest=all.slice(MAX_INDIV);
      this.parts=indiv.map(p=>({ id:p.id, name:(this.partNameMap[String(p.id)]||p.name), base:p.name,
        count:p.count, bbox:p.bbox, area:p.area,
        hidden:false, auto:this.partAutoColor(p.id), color:null }));
      this.fragCount=rest.length;
      this.fragFaces=rest.reduce((s,p)=>s+p.count,0);
      this.fragHidden=false; this.fragColor=null;
      this._partMap={}; this._frag=null; this._isoId=null;
      this.meshTri=meta.tris||0; this._zUp=true;
      this.naming=meta.naming||null;
      this.partsState='building';
      this.partsBuild={done:0,total:indiv.length+1};
      this.partsCost=meta.cost||0;

      const sliceGeo=(p)=>{
        const s=p.start*9, e=(p.start+p.count)*9;
        const g=new THREE.BufferGeometry();
        g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(pos.subarray(s,e)),3));
        g.rotateX(-Math.PI/2);          // CATIA Z-up → three.js Y-up（与整件路径一致）
        try{
          if(g.attributes.normal) g.deleteAttribute('normal');
          const m=mergeVertices(g,1e-4); m.computeVertexNormals(); return m;
        }catch(e){ g.computeVertexNormals(); return g }
      };
      const edgeOf=(geo)=> new THREE.LineSegments(new THREE.EdgesGeometry(geo,32),
        new THREE.LineBasicMaterial({ color:0x22262b, transparent:true, opacity:.95 }));

      let i=0;
      const step=()=>{
        const t0=performance.now();
        while(i<indiv.length && performance.now()-t0<26){
          const p=indiv[i];
          const geo=sliceGeo(p);
          const mesh=new THREE.Mesh(geo, this.partMaterial(this.parts[i]));
          const wire=edgeOf(geo);
          wire.visible=this.shadeMode!==2;
          mesh.add(wire); inner.add(mesh);
          this._partMap[p.id]={ mesh, wire };
          i++; this.partsBuild.done=i;
        }
        if(i<indiv.length){ this._partsRAF=requestAnimationFrame(step); return }
        this.buildFragments(rest, pos, inner);
        this._meshes=[]; this._wires=[];
        inner.traverse(o=>{ if(o.isMesh||o.isLineSegments) this._meshes.push(o) });
        inner.traverse(o=>{ if(o.isLineSegments) this._wires.push(o) });
        this.partsState='ready'; this.partsBuild=null;
        this.meshState='ready'; this.loading=false; this.isProxy=false;
        this.formatTag='STL 实体网格 · 分件 '+all.length+' 块（'+(this.meshTri||0).toLocaleString()+' 面）';
        this.collectMeshes(inner);
        this.fitReal(inner);
        this.applyLook();
        if(this.sectionOn) this.refreshSection();   // 分件材质是新建的，裁剪/stencil 要重新挂
      };
      step();
    },
    /* 其余小件合并成一块「碎片」：draw call 从上千降到 1，逐条看不出差别 */
    buildFragments(rest, pos, inner){
      if(!rest.length){ this._frag=null; return }
      let total=0; rest.forEach(p=>{ total+=p.count });
      const arr=new Float32Array(total*9);
      let o=0;
      rest.forEach(p=>{ const s=p.start*9, e=(p.start+p.count)*9; arr.set(pos.subarray(s,e), o); o+=(e-s) });
      const g=new THREE.BufferGeometry();
      g.setAttribute('position', new THREE.BufferAttribute(arr,3));
      g.rotateX(-Math.PI/2);
      let geo=g;
      try{ const m=mergeVertices(g,1e-4); m.computeVertexNormals(); geo=m }catch(e){ g.computeVertexNormals() }
      const mesh=new THREE.Mesh(geo, this.partMaterial(null));
      let wire=null;
      if(total<150000){    // 碎片多为小件，边线意义不大且很慢，量大时跳过
        wire=new THREE.LineSegments(new THREE.EdgesGeometry(geo,32),
          new THREE.LineBasicMaterial({ color:0x22262b, transparent:true, opacity:.92 }));
        wire.visible=this.shadeMode!==2; mesh.add(wire);
      }
      inner.add(mesh);
      this._frag={ mesh, wire };
    },
    /* ---- 列表交互 ---- */
    rowTarget(r){
      if(r.kind==='frag') return this._frag && this._frag.mesh;
      const e=this._partMap && this._partMap[r.id];
      return e && e.mesh;
    },
    togglePartRow(r){
      if(r.kind==='frag'){
        this.fragHidden=!this.fragHidden;
        const t=this.rowTarget(r); if(t) t.visible=!this.fragHidden;
      } else {
        const p=this.parts.find(x=>x.id===r.id); if(!p) return;
        p.hidden=!p.hidden;
        const t=this.rowTarget(r); if(t) t.visible=!p.hidden;
        if(this._isoId===p.id && p.hidden) this._isoId=null;
      }
      this._edgeVer=(this._edgeVer||0)+1;
    },
    showAllParts(){
      this.parts.forEach(p=>{ p.hidden=false; const e=this._partMap[p.id]; if(e){ e.mesh.visible=true; e.wire.visible=this.shadeMode!==2 } });
      this.fragHidden=false;
      if(this._frag){ this._frag.mesh.visible=true; if(this._frag.wire) this._frag.wire.visible=this.shadeMode!==2 }
      this._isoId=null; this._edgeVer=(this._edgeVer||0)+1;
    },
    hideAllParts(){
      this.parts.forEach(p=>{ p.hidden=true; const e=this._partMap[p.id]; if(e) e.mesh.visible=false });
      this.fragHidden=true; if(this._frag) this._frag.mesh.visible=false;
      this._isoId=null; this._edgeVer=(this._edgeVer||0)+1;
    },
    /* 单击 = 隔离（只留这一件），再点一次恢复 */
    selectPartRow(r){
      if(this.partsState!=='ready') return;
      if(this._isoId!=null && String(this._isoId)===String(r.id) && r.kind==='part'){
        this.showAllParts(); this.partSel=''; return;
      }
      this.parts.forEach(p=>{ const e=this._partMap[p.id]; if(e) e.mesh.visible=(r.kind==='part' && p.id===r.id) });
      if(this._frag) this._frag.mesh.visible=(r.kind==='frag');
      this._isoId=(r.kind==='part'? r.id : 'frag');
      this.partSel=r.key;
      this._edgeVer=(this._edgeVer||0)+1;
    },
    /* 双击 = 把镜头推到这一件（不改可见性） */
    focusPartRow(r){
      const t=this.rowTarget(r); if(!t) return;
      this.partSel=r.key; this.focusOn(t);
    },
    focusOn(obj){
      const box=new THREE.Box3().setFromObject(obj);
      if(box.isEmpty()) return;
      const c=box.getCenter(new THREE.Vector3()), sz=box.getSize(new THREE.Vector3()).length()||1;
      this._target.copy(c);
      this._sph.radius=Math.max(14, sz*0.9);
      this.applyCam(this._camera);
    },
    setPartColor(r,hex){
      const v=parseInt(String(hex).replace('#',''),16);
      if(isNaN(v)) return;
      if(r.kind==='frag'){
        this.fragColor=v;
        if(this._frag) this._frag.mesh.material.color.setHex(v);
        return;
      }
      const p=this.parts.find(x=>x.id===r.id); if(!p) return;
      p.color=v;
      const e=this._partMap[p.id]; if(e) e.mesh.material.color.setHex(v);
    },
    /* 清掉所有手工指定色，回到「自动分件色 / 统一颜色」 */
    clearPartColors(){
      this.parts.forEach(p=>{ p.color=null });
      this.fragColor=null;
      this.applyLook();
    },
    /* ---- 零件改名：铅笔 / F2 进入行内编辑，Enter 或失焦保存，Esc 放弃 ---- */
    startRename(r){
      if(!r || r.kind!=='part') return;
      const p=this.parts.find(x=>x.id===r.id); if(!p) return;
      this.partSel=r.key;
      this.renameKey=r.key; this.renameDraft=p.name;
      this.$nextTick(()=>{
        const ref=this.$refs.renameInput;
        const inp=Array.isArray(ref)? ref[0] : ref;
        if(inp){ inp.focus(); if(inp.select) inp.select() }
      });
    },
    cancelRename(){ this.renameKey=''; this.renameDraft='' },
    commitRename(r){
      if(this.renameKey!==r.key) return;      // Enter 之后紧跟的 blur 不再重复提交
      const p=this.parts.find(x=>x.id===r.id);
      const raw=(this.renameDraft||'').trim().slice(0,60);
      this.renameKey=''; this.renameDraft='';
      if(!p) return;
      const next=raw || p.base;               // 清空 = 还原自动编号
      if(next===p.name) return;
      p.name=next;
      if(next===p.base) this.$delete(this.partNameMap, String(p.id));
      else this.$set(this.partNameMap, String(p.id), next);
      this.savePartNames();
    },
    resetPartNames(){
      if(!this.renamedCount) return;
      this.parts.forEach(p=>{ p.name=p.base });
      this.partNameMap={};
      this.savePartNames();
      this.$message({type:'success',message:'零件名称已恢复自动编号',duration:1600});
    },
    /* 全量覆盖保存；350ms 节流，连续改多个零件只发一次请求 */
    savePartNames(){
      clearTimeout(this._namesTimer);
      this._namesTimer=setTimeout(()=>{
        const tok=localStorage.getItem('orange_token')||'';
        const snapshot=Object.assign({}, this.partNameMap);
        fetch(`/api/asset-server/asset/${this.asset.id}/parts/names`,{
          method:'PUT',
          headers:{'Content-Type':'application/json',Authorization:'Bearer '+tok},
          body:JSON.stringify({names:snapshot})
        }).then(r=>{ if(!r.ok) throw new Error('HTTP '+r.status) })
          .catch(e=> this.$message({type:'warning',duration:5000,
            message:'名字已改，但保存到服务器失败（刷新后会丢）：'+(e.message||e)}));
      }, 350);
    },
    download(){ const a=this.asset;
      fetch(this.fileUrl(a)).then(r=>r.blob()).then(b=>{ const url=URL.createObjectURL(b);
        const el=document.createElement('a'); el.href=url; el.download=a.name; el.click();
        URL.revokeObjectURL(url); this.$message.success('已开始下载 '+a.name) }).catch(()=>this.$message.error('下载失败')) }
  }
}
</script>

<style scoped>
.cad-viewer{position:fixed;inset:0;z-index:3000;background:#232326;display:flex;flex-direction:column;color:#d5d8dc;font-size:12px}
.cv-top{display:flex;justify-content:space-between;align-items:center;background:#1a1a1c;padding:8px 14px}
.cv-title{font-size:13px;font-weight:600}
.cv-title i{cursor:pointer;margin-right:10px;color:#9aa0a8}
.cv-top-actions{display:flex;gap:8px}
.cv-cloud-btn,.cv-dl-btn{background:#2e3033;border:1px solid #3a3d41;color:#d5d8dc;padding:5px 12px;border-radius:3px;cursor:pointer;font-size:12px}
.cv-dl-btn{background:#2e9d6e;border-color:#2e9d6e;color:#fff;font-weight:600}
.cv-menus{display:flex;gap:2px;background:#1a1a1c;padding:0 8px;border-bottom:1px solid #2c2e31;position:relative}
.cv-menu{padding:7px 14px;cursor:pointer;color:#c5c9cf;border-bottom:2px solid transparent}
.cv-menu:first-child{border-bottom-color:#35b57f;color:#fff}
.cv-menu em{font-style:normal;color:#7a8088;font-size:10px;margin-left:4px}
.cv-menu:hover{background:#2c2e31}
.cv-menu.on{color:#fff;border-bottom-color:#ff5a5a}
.cv-mode-tag{display:inline-block;margin-left:6px;padding:0 5px;border-radius:3px;background:#35b57f;color:#0f1012;font-size:11px;line-height:15px}
.cv-select-pop{position:absolute;top:100%;left:64px;z-index:40;background:#26272b;border:1px solid #3a3c42;border-radius:8px;padding:12px 12px 6px;box-shadow:0 12px 30px rgba(0,0,0,.5);width:246px}
.sp-row{display:flex;gap:6px}
.sp-item{flex:1;display:flex;flex-direction:column;align-items:center;gap:3px;padding:9px 4px 7px;background:#1f2024;border:1px solid #34363c;border-radius:6px;color:#aeb3bb;cursor:pointer;transition:.15s}
.sp-item i{font-size:17px;color:#8f959d}
.sp-item div{font-size:12px}
.sp-item em{font-style:normal;font-size:10px;color:#6b7078}
.sp-item:hover{border-color:#4a4d55;color:#e6e9ee}
.sp-item.on{background:#1c3329;border-color:#35b57f;color:#5fe0a4}
.sp-item.on i{color:#35b57f}
.sp-item.on em{color:#3f9e77}
.sp-foot{text-align:center;color:#7a8088;font-size:11px;padding:8px 0 4px}
.cv-tools{display:flex;gap:6px;background:#26282b;padding:8px 12px;border-bottom:1px solid #2c2e31}
.cv-tool{background:transparent;border:none;color:#c5c9cf;cursor:pointer;padding:6px 10px;border-radius:4px;display:flex;flex-direction:column;align-items:center;gap:2px;min-width:64px;line-height:1.2}
.cv-tool i{font-size:18px;margin-bottom:2px}
.cv-tool .hint{font-size:10px;color:#7a8088}
.cv-tool:hover{background:#313438}
.cv-tool.on{background:#2e4a3d}
.cv-tool.active-green{background:#2e9d6e;color:#fff;border-radius:4px}
.cv-tool.active-green .hint{color:#cfeee0}
.caret{font-size:9px;margin-left:3px}
.cv-viewport{flex:1;position:relative;overflow:hidden;cursor:grab;
  background:radial-gradient(ellipse 78% 82% at 50% 44%,#76757f 0%,#67666f 42%,#54535c 74%,#43434b 100%)}
.cv-viewport:active{cursor:grabbing}
/* 工作窗视图：下拉菜单 */
.cv-wb-wrap{position:relative}
.cv-wb-menu{position:absolute;top:100%;right:0;z-index:30;background:#26292d;border:1px solid #45494f;border-radius:4px;
  padding:4px;min-width:120px;box-shadow:0 8px 20px rgba(0,0,0,.45)}
.cv-wb-menu button{display:flex;align-items:center;gap:8px;width:100%;padding:7px 10px;background:transparent;border:none;
  border-radius:3px;color:#c8ccd2;font-size:11px;cursor:pointer;text-align:left}
.cv-wb-menu button:hover{background:#33363b}
.cv-wb-menu button.on{background:#2e9d6e;color:#fff}
/* 子窗边框 + 视角标签 */
.cv-wb-pane{position:absolute;box-sizing:border-box;border:1px solid rgba(120,130,145,.35);pointer-events:none;z-index:3}
.cv-wb-pane.active{border:2px solid #35b57f;box-shadow:inset 0 0 0 1px rgba(53,181,127,.3)}
.cv-wb-tag{position:absolute;left:6px;top:5px;padding:2px 8px;background:rgba(28,30,33,.86);border:1px solid #45494f;
  border-radius:3px;color:#dfe2e7;font-size:10px;cursor:pointer;pointer-events:auto}
.cv-wb-pane.active .cv-wb-tag{border-color:#35b57f;color:#7fe0b0}
.cv-hints{position:absolute;left:14px;top:14px;background:rgba(20,20,22,.82);border:1px solid #3a3d41;border-radius:4px;padding:8px 12px;font-size:11px;color:#c5c9cf;line-height:1.9;pointer-events:none}
.cv-hints b{color:#9aa0a8;font-weight:400}
.cv-format{position:absolute;left:14px;bottom:14px;background:rgba(20,20,22,.82);border:1px solid #3a3d41;border-radius:4px;padding:5px 10px;font-size:11px;color:#9fe3c4;pointer-events:none}
.cv-sel-tip{position:absolute;right:14px;bottom:14px;background:rgba(28,51,41,.92);border:1px solid #35b57f;border-radius:4px;padding:5px 10px;font-size:11px;color:#5fe0a4;pointer-events:none}
.cv-sel-tip i{margin-right:5px}
.cv-cube-wrap{position:absolute;right:22px;top:22px;width:74px;height:74px;pointer-events:none;z-index:20}
.cv-axis{position:absolute;left:-26px;top:46px;width:1px;height:1px;pointer-events:none}
.cv-axis i{position:absolute;left:0;bottom:0;width:2px;border-radius:1px;transform-origin:0 100%}
.cv-axis i::after{content:'';position:absolute;left:-3px;top:-6px;border:4px solid transparent;border-bottom:7px solid currentColor}
.cv-axis .ax-z{height:50px;background:#3b6ff5;color:#3b6ff5;transform:rotate(0deg)}
.cv-axis .ax-x{height:44px;background:#e8543f;color:#e8543f;transform:rotate(122deg)}
.cv-axis .ax-y{height:36px;background:#38b56b;color:#38b56b;transform:rotate(-58deg)}
.cv-cube{width:44px;height:44px;margin:15px;position:relative;transform-style:preserve-3d;transform:rotateX(-25deg) rotateY(30deg);pointer-events:auto;transition:transform .3s}
/* 立方体：44px 见方，深度同为 44（translateZ 22），六个面必须居中对齐，
   否则面从左上角起算、绕中心旋转后会歪斜（旧实现就是面没居中） */
.cf{position:absolute;left:50%;top:50%;width:44px;height:44px;margin:-22px 0 0 -22px;background:#f2f4f7;border:1px solid #9aa0aa;border-radius:4px;display:flex;align-items:center;justify-content:center;font-size:8px;font-weight:700;color:#454b54;cursor:pointer;user-select:none;box-shadow:inset 0 0 0 3px rgba(255,255,255,.55)}
.cf:hover{background:#35b57f;color:#fff}
.cf.front{transform:translateZ(22px)}
.cf.back{transform:rotateY(180deg) translateZ(22px)}
.cf.right{transform:rotateY(90deg) translateZ(22px)}
.cf.left{transform:rotateY(-90deg) translateZ(22px)}
.cf.top{transform:rotateX(90deg) translateZ(22px)}
.cf.bottom{transform:rotateX(-90deg) translateZ(22px)}
/* 每条棱（两面交界面）都挂一根蓝色旋转柄：12×44px 半透明圆柱，
   位置/朝向由 edgeStyle() 内联给出（竖棱竖放、横棱横放、进深棱转 90°）。
   外扩 0.6px 避免与面共面 z-fighting */
.cbar{position:absolute;left:50%;top:50%;width:8px;height:44px;margin:-22px 0 0 -4px;border-radius:4px;
      background:linear-gradient(90deg,rgba(130,175,235,.5),rgba(170,205,248,.95) 42%,rgba(120,165,230,.45));
      border:1px solid rgba(85,135,205,.6);cursor:ew-resize;
      box-shadow:0 0 5px rgba(70,120,190,.35);transition:background .15s,box-shadow .15s}
.cbar:hover{background:linear-gradient(90deg,rgba(90,150,230,.6),rgba(190,218,252,.98) 45%,rgba(90,150,230,.6));
      box-shadow:0 0 8px rgba(70,130,205,.7)}
.bar-h{cursor:ns-resize}
/* 专有 CAD 解析等待态（不渲染占位零件） */
.cv-mesh-banner{position:absolute;left:50%;top:16px;transform:translateX(-50%);z-index:20;width:460px;max-width:78%;background:rgba(23,26,32,.94);border:1px solid #35b57f;border-radius:6px;padding:10px 14px 11px;font-size:12px;color:#c8f2de;line-height:1.5;box-shadow:0 6px 22px rgba(0,0,0,.35)}
.cv-mesh-banner .mb-row{display:flex;align-items:center;gap:7px;font-size:12px}
.cv-mesh-banner .mb-row i{color:#35b57f;animation:cv-spin 1s linear infinite;display:inline-block}
.cv-mesh-banner .mb-row b{font-weight:600;color:#eaf7f1}
.cv-mesh-banner .mb-row em{font-style:normal;margin-left:auto;font-size:10.5px;color:#7fb79d;font-variant-numeric:tabular-nums}
.mb-prog{position:relative;height:2px;margin:9px 0 7px;border-radius:2px;background:#2b333a;overflow:hidden}
.mb-prog b{position:absolute;top:0;left:-40%;width:40%;height:100%;background:linear-gradient(90deg,rgba(53,181,127,0),#35b57f);animation:mb-run 1.6s ease-in-out infinite}
@keyframes mb-run{0%{left:-40%}100%{left:100%}}
.cv-mesh-banner .mb-sub{font-size:10.5px;color:#8fab9f;line-height:1.6}
.cv-mesh-banner.err{border-color:#8a5a3a;color:#f0d9c8}
.cv-mesh-banner.err .mb-row i{color:#ff9d5c;animation:none}
.cv-mesh-banner.err .mb-row b{color:#ffe9d8}
.mb-acts{display:flex;gap:8px;margin-top:9px}
.mb-btn{background:#2b2e33;border:1px solid #3d4147;color:#c9ced6;padding:4px 12px;border-radius:4px;cursor:pointer;font-size:11px}
.mb-btn:hover{border-color:#4d525a;color:#fff}
.mb-btn.primary{background:#2e9d6e;border-color:#2e9d6e;color:#fff;font-weight:600}
.mb-btn.primary:hover{background:#35b57f}
@keyframes cv-spin{to{transform:rotate(360deg)}}
@keyframes cv-spin{to{transform:rotate(360deg)}}
.cv-measure-layer{position:absolute;inset:0;pointer-events:none;overflow:hidden}
/* 标注层：SVG 直接在屏幕像素坐标里画尺寸界线 / 箭头 / 捕捉十字 */
.cv-anno{position:absolute;inset:0;width:100%;height:100%;pointer-events:none;overflow:visible}
.cv-anno .hv-kind{fill:#2f6cf0;font-family:monospace;font-size:10px;font-weight:600}
.cv-measure-label{position:absolute;transform:translate(-50%,-50%);color:#12a85a;font-family:monospace;font-size:11.5px;font-weight:600;white-space:nowrap;
      text-shadow:0 0 3px #fff,0 0 7px rgba(255,255,255,.85),0 1px 2px rgba(255,255,255,.9)}
.cv-measure-label.preview{color:#0f9d55;opacity:.92}
.cv-measure-label em{font-style:normal;font-size:9px;opacity:.85}
.cv-measure-panel{width:274px;box-shadow:0 10px 30px rgba(0,0,0,.42)}
/* ---- 测量间距：与斑马纹/断面面板同款深色皮肤 ---- */
.mp-body{padding-bottom:2px}
.mp-field{display:flex;align-items:center;gap:8px;padding:8px 12px 0}
.mp-field label{width:64px;flex:none;font-size:11px;color:#9aa0a8}
.mp-field select{flex:1;min-width:0;background:#26292d;border:1px solid #45494f;color:#dfe2e7;border-radius:3px;padding:4px 20px 4px 7px;font-size:11px;outline:none;cursor:pointer;appearance:none;
  background-image:linear-gradient(45deg,transparent 50%,#8b9199 50%),linear-gradient(135deg,#8b9199 50%,transparent 50%);
  background-position:calc(100% - 13px) 50%,calc(100% - 8px) 50%;background-size:5px 5px,5px 5px;background-repeat:no-repeat}
.mp-field select:hover{border-color:#5a5e64}
.mp-field select:focus{border-color:#35b57f}
.mp-field select option{background:#26292d;color:#dfe2e7}
.mp-sep{margin:11px 12px 0;padding-top:9px;border-top:1px solid #303236;font-size:10px;color:#35b57f;font-weight:600;letter-spacing:.4px}
.mp-res{margin:6px 12px 0;padding:7px 9px;background:rgba(0,0,0,.22);border:1px solid #35383c;border-radius:4px;display:flex;flex-direction:column;gap:4px}
.mp-res div{display:flex;justify-content:space-between;align-items:center;gap:8px;font-size:11px;color:#9aa0a8}
.mp-res b{font-family:Consolas,monospace;font-weight:600;color:#e4e6ea;max-width:152px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.mp-res b.hi{color:#4fe08e;font-size:12px}
.mp-chk{display:flex;align-items:center;gap:7px;padding:8px 12px 0;font-size:11px;color:#aeb3bb;cursor:pointer;user-select:none}
.mp-box{position:relative;width:14px;height:14px;flex:none;border:1px solid #4d5158;border-radius:3px;background:#26292d;display:flex;align-items:center;justify-content:center;transition:background .12s,border-color .12s}
.mp-box input{position:absolute;left:0;top:0;width:100%;height:100%;margin:0;opacity:0;cursor:pointer}
.mp-box i{font-size:10px;color:#0f1012;display:none;font-weight:700}
.mp-box input:checked~i{display:block}
.mp-box:has(input:checked){background:#35b57f;border-color:#35b57f}
.mp-chk:hover .mp-box{border-color:#5a5e64}
.cv-measure-panel .sec-tip{margin-top:11px;padding:9px 12px 0;border-top:1px solid #303236}
.mp-actions{display:flex;justify-content:flex-end;gap:6px;padding:9px 12px 10px}
.mp-btn{min-width:66px;padding:5px 12px;font-size:11px;border:1px solid #45494f;border-radius:3px;background:#33363b;color:#c5c9cf;cursor:pointer;transition:background .12s,color .12s}
.mp-btn:hover{background:#3d4046;border-color:#5a5e64;color:#fff}
.mp-btn.ok{background:#2e9d6e;border-color:#2e9d6e;color:#fff;font-weight:600}
.mp-btn.ok:hover{background:#35b57f;border-color:#35b57f;color:#0f1012}
.mp-mini{display:flex;flex-wrap:wrap;gap:4px;padding:0 12px 10px;max-height:74px;overflow-y:auto}
.mp-mini-item{padding:1px 7px;background:#26292d;border:1px solid #3a3d41;border-radius:9px;font-size:10px;color:#aeb3bb;font-family:Consolas,monospace}
.mp-mini-item.act{background:#1c3329;border-color:#35b57f;color:#5fe0a4}
.cmp-bar{display:flex;justify-content:space-between;align-items:center;padding:8px 12px 2px;font-size:11px;color:#9aa0a8}
.cmp-link{cursor:pointer;color:#8f959d;font-size:10.5px}
.cmp-link:hover{color:#fff}
.cmp-link.warn:hover{color:#ff8a8a}
.cmp-sub{display:flex;justify-content:space-between;align-items:center;padding:3px 12px 8px;font-size:10.5px;color:#757b83;border-bottom:1px solid #303236}
.cmp-fields{padding:9px 12px 4px;display:flex;flex-direction:column;gap:7px}
.cmp-fields label{display:flex;flex-direction:column;gap:3px;font-size:10px;color:#9aa0a8}
.cmp-fields select{background:#26292d;border:1px solid #45494f;color:#d5d8dc;border-radius:3px;padding:4px 6px;font-size:11px;outline:none;cursor:pointer}
.cmp-fields select:focus{border-color:#35b57f}
.cmp-tip em{display:inline-block;margin-left:6px;padding:1px 5px;background:#35b57f;color:#fff;border-radius:3px;font-style:normal;font-size:9px}
.cmp-hv{display:flex;gap:10px;padding:6px 12px;font-size:10px;color:#8a8f98;border-bottom:1px solid #33363a}
.cmp-hv b{color:#ffd166;font-family:monospace;font-weight:600}
.cmp-head{display:flex;justify-content:space-between;align-items:center;padding:9px 12px;border-bottom:1px solid #3a3d41;font-size:12px;cursor:move;user-select:none}
.cmp-head:active{cursor:grabbing}
.cmp-close{cursor:pointer}
.cmp-head b{font-weight:600}
.cmp-close{cursor:pointer;color:#9aa0a8;font-size:11px}
.cmp-close:hover{color:#ff5a5a}
.cmp-tip{font-size:10px;color:#8a8f98;padding:8px 12px;line-height:1.5;border-bottom:1px solid #33363a}
.cmp-list{max-height:220px;overflow-y:auto}
/* 结果行：黄条高亮 + 黄色等宽数值（对齐参考站测量结果样式） */
.cmp-item{display:flex;align-items:center;gap:8px;padding:7px 12px 7px 10px;font-size:11px;border-bottom:1px solid #2c2f33;border-left:2px solid transparent}
.cmp-item.act{border-left-color:#ffd166;background:rgba(255,209,102,.055)}
.ci-kind{color:#c3c8ce;white-space:nowrap}
.ci-val{margin-left:auto;font-family:monospace;font-size:11.5px;color:#ffd166;white-space:nowrap;letter-spacing:.2px}
.ci-del{color:#5f666e;font-size:12px;cursor:pointer;opacity:0;flex-shrink:0}
.cmp-item:hover .ci-del{opacity:1}
.ci-del:hover{color:#ff5a5a}
.cmp-empty{text-align:center;color:#6a7078;font-size:11px;padding:16px 0}
.cmp-foot{display:flex;justify-content:space-between;padding:7px 12px;font-size:10px;color:#8a8f98;border-top:1px solid #3a3d41}
.cmp-foot span:first-child{cursor:pointer;color:#ff8a8a}
.cmp-foot span:first-child:hover{color:#ff5a5a}
.cv-analysis-panel{position:absolute;right:16px;top:16px;width:258px;background:rgba(28,30,33,.94);border:1px solid #3a3d41;border-radius:6px;color:#d5d8dc;overflow:hidden}
.cv-scene-light-panel{width:min(400px,calc(100vw - 24px));z-index:60;box-shadow:0 8px 26px rgba(0,0,0,.42)}
.cv-scene-light-panel .an-head{min-height:42px;padding:8px 12px;font-size:12px}
.sl-head-actions{display:flex;align-items:center;gap:5px}
.sl-head-actions button{padding:3px 8px;border:1px solid #45494f;border-radius:3px;background:#2b2e32;color:#aeb3bb;font-size:10px;cursor:pointer}
.sl-head-actions button:hover{border-color:#35b57f;color:#e5eee9}
.sl-head-actions i{margin-left:4px}
.sl-body{padding:8px 10px 10px;max-height:none;overflow:visible}
.sl-types{display:flex;gap:4px;align-items:center;margin:0 0 8px}
.sl-types button{display:flex;align-items:center;gap:4px;flex:1;justify-content:center;min-width:0;padding:5px 4px;border:1px solid #3b3e43;border-radius:4px;background:#25272a;color:#aeb3bb;font-size:10px;white-space:nowrap;cursor:pointer}
.sl-types button i{font-size:9px;color:#35b57f}
.sl-types button.on{border-color:#35b57f;background:#1c3329;color:#e1f4e9}
.sl-row{display:grid;grid-template-columns:62px minmax(80px,1fr) 42px;align-items:center;gap:8px;min-height:27px;padding:1px 2px;color:#b9bdc3;font-size:11px}
.sl-row>span{white-space:nowrap}
.sl-row>b{font-size:10px;color:#969ba3;text-align:right;font-weight:400;font-variant-numeric:tabular-nums}
.sl-row input[type=checkbox]{grid-column:2;justify-self:start;width:15px;height:15px;margin:0;accent-color:#35b57f;cursor:pointer}
.sl-range{grid-column:2;width:100%;height:16px;margin:0;accent-color:#35b57f;cursor:pointer}
.sl-color{grid-column:2;width:44px;height:25px;padding:2px;border:1px solid #4a4d52;border-radius:3px;background:#27292d;cursor:pointer}
.an-head{display:flex;align-items:center;justify-content:space-between;padding:9px 12px;border-bottom:1px solid #303236;font-size:12px;color:#e4e6ea;cursor:move;user-select:none}
.an-head i{cursor:pointer}
.an-head:active{cursor:grabbing}
.an-head b{font-weight:600}
.an-head i{cursor:pointer;color:#8b9199;font-size:14px}
.an-head i:hover{color:#fff}
.an-body{max-height:calc(100vh - 190px);overflow-y:auto}
.an-group{padding:9px 12px;border-bottom:1px solid #303236}
.an-gt{font-size:10px;color:#35b57f;margin-bottom:6px;font-weight:600}
.an-row{display:flex;justify-content:space-between;align-items:center;padding:3px 0;font-size:11px;color:#9aa0a8}
.an-row b{color:#e4e6ea;font-weight:600}
.an-mono{font-family:monospace;font-size:10px}
.an-note{font-size:10px;color:#767c85;line-height:1.5;padding:9px 12px}
.an-note i{margin-right:4px}
.an-export{display:block;width:calc(100% - 24px);margin:0 12px 12px;background:#2e9d6e;border:none;color:#fff;padding:8px 0;border-radius:3px;cursor:pointer;font-size:11px;font-weight:600}
/* 动态断面 */
.cv-section-panel{right:16px;left:auto}
.cv-sec-badge{position:absolute;right:16px;bottom:16px;z-index:5;display:flex;align-items:center;gap:12px;padding:7px 10px;background:rgba(28,30,33,.94);border:1px solid #35b57f;border-radius:4px;font-size:11px;color:#7fe7b6;box-shadow:0 4px 14px rgba(0,0,0,.3)}
.cv-sec-badge span{cursor:pointer}
.cv-sec-badge span:hover{color:#fff}
.cv-sec-badge i{cursor:pointer;color:#8b9199}
.cv-sec-badge i:hover{color:#fff}
.sec-row{display:flex;align-items:center;justify-content:space-between;padding:9px 12px 4px;font-size:11px;color:#9aa0a8}
.sec-row span{min-width:50px}
.sec-val{color:#35b57f;font-family:monospace;font-weight:600}
.sec-axes{display:flex;gap:4px}
.sec-axes button{padding:3px 12px;background:#33363b;border:1px solid #45484d;border-radius:3px;color:#c5c9cf;font-size:11px;cursor:pointer}
.sec-axes button.on{background:#35b57f;color:#0f1012;border-color:#35b57f;font-weight:700}
.sec-chips{display:flex;gap:4px;flex-wrap:wrap;justify-content:flex-end}
.sec-chips button{padding:3px 9px;background:#33363b;border:1px solid #45484d;border-radius:3px;color:#c5c9cf;font-size:10px;cursor:pointer}
.sec-chips button:hover{background:#3d4046;border-color:#5a5e64}
.sec-chips button.on{background:#35b57f;color:#0f1012;border-color:#35b57f;font-weight:700}
.sec-range{display:block;width:calc(100% - 24px);margin:4px 12px 8px;accent-color:#35b57f}
.sec-actions{gap:6px;padding-top:6px}
.sec-actions button{flex:1;padding:6px 4px;background:#33363b;border:1px solid #45484d;border-radius:3px;color:#c5c9cf;font-size:10px;cursor:pointer}
.sec-actions button:hover{background:#3d4046;border-color:#5a5e64}
.sec-check{display:flex;align-items:center;gap:6px;padding:4px 12px 8px;font-size:11px;color:#9aa0a8;cursor:pointer}
.sec-check input{accent-color:#35b57f}
.sec-tip{margin:0;padding:0 12px 10px;font-size:10px;color:#767c85;line-height:1.5}
/* 斑马纹提示 */
.cv-quad-tip{position:absolute;left:50%;transform:translateX(-50%);bottom:16px;z-index:5;display:flex;align-items:center;gap:8px;background:rgba(28,30,33,.92);border:1px solid #5a5e64;border-radius:4px;padding:6px 10px;font-size:11px;color:#d5d8dc}
.cv-quad-tip button{padding:3px 10px;background:#33363b;border:1px solid #45484d;border-radius:3px;color:#c5c9cf;font-size:11px;cursor:pointer}
.cv-quad-tip button.on{background:#2e9d6e;border-color:#35b57f;color:#fff}
.cv-quad-tip em{color:#8b9199;font-style:normal;font-size:10px}
.cv-zebra-tip{position:absolute;left:50%;transform:translateX(-50%);bottom:16px;background:rgba(28,30,33,.92);border:1px solid #5a5e64;border-radius:4px;padding:6px 12px;font-size:11px;color:#d5d8dc;display:flex;align-items:center;gap:10px;z-index:5}
.cv-zebra-panel{right:16px;top:auto;bottom:16px}
.cv-zebra-tip i{cursor:pointer;color:#8b9199}
.cv-zebra-tip i:hover{color:#fff}
.an-export:hover{background:#35b57f}
/* ---- 零件 / 图层面板（左侧，与右侧测量/分析面板对称） ---- */
.cv-parts-panel{position:absolute;left:16px;top:16px;width:286px;background:rgba(28,30,33,.95);border:1px solid #3a3d41;border-radius:6px;color:#d5d8dc;overflow:hidden;display:flex;flex-direction:column;max-height:calc(100vh - 172px)}
.pp-look{padding:9px 12px 4px;border-bottom:1px solid #303236}
.pp-row{display:flex;align-items:flex-start;gap:8px;margin-bottom:7px}
.pp-lb{font-size:10px;color:#8b9199;padding-top:4px;width:26px;flex:none}
.pp-chips{display:flex;flex-wrap:wrap;gap:4px;flex:1}
.pp-chips button{display:flex;align-items:center;gap:4px;background:#242629;border:1px solid #3a3d41;color:#aeb3bb;font-size:10px;padding:3px 7px;border-radius:3px;cursor:pointer}
.pp-chips button:hover{border-color:#4d5158;color:#e6e9ee}
.pp-chips button.on{background:#1c3329;border-color:#35b57f;color:#5fe0a4}
.pp-chips button i{width:8px;height:8px;border-radius:2px;display:inline-block}
.pp-bar{display:flex;align-items:center;gap:8px;padding:6px 12px;border-bottom:1px solid #303236;font-size:10px;color:#8b9199}
.pp-state{color:#9aa0a8;flex:none}
.pp-auto{flex:none;font-size:9px;line-height:14px;padding:0 6px;border-radius:8px;cursor:help;
  color:#7ee2b0;background:#1b2b24;border:1px solid #2f6b52}
.pp-bar .cmp-link{margin-left:auto;color:#5fa8ff;cursor:pointer}
.pp-bar .cmp-link + .cmp-link{margin-left:0}
.pp-search{display:flex;align-items:center;gap:8px;padding:7px 12px;border-bottom:1px solid #303236}
.pp-search input{flex:1;background:#1b1c1f;border:1px solid #34363c;border-radius:3px;color:#d5d8dc;font-size:11px;padding:4px 7px;outline:none}
.pp-search input:focus{border-color:#35b57f}
.pp-list{overflow-y:auto;flex:1;min-height:80px}
.pp-item{display:flex;align-items:center;gap:7px;padding:5px 12px;font-size:11px;border-bottom:1px solid #26282b;cursor:default}
.pp-item:hover{background:#26282c}
.pp-item.sel{background:#1c3329;box-shadow:inset 2px 0 0 #35b57f}
.pp-item.off .pp-name,.pp-item.off .pp-meta{color:#5d626a;text-decoration:line-through}
.pp-eye{color:#8f959d;cursor:pointer;font-size:13px}
.pp-eye:hover{color:#e6e9ee}
.pp-item.off .pp-eye{color:#4a4d55}
.pp-color{width:14px;height:14px;padding:0;border:1px solid #3a3d41;border-radius:3px;background:transparent;cursor:pointer;flex:none}
.pp-color::-webkit-color-swatch-wrapper{padding:0}
.pp-color::-webkit-color-swatch{border:none;border-radius:2px}
.pp-name{flex:1;color:#d5d8dc;cursor:pointer;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.pp-item.sel .pp-name{color:#5fe0a4;font-weight:600}
/* 行内改名输入框：占据名字那一列，宽度跟手 */
.pp-rename{flex:1;min-width:0;height:18px;padding:0 5px;font-size:11px;font-family:inherit;
  color:#eef1f5;background:#16181b;border:1px solid #35b57f;border-radius:3px;outline:none}
.pp-edit{color:#6d737b;font-size:12px;cursor:pointer;flex:none;opacity:0;transition:opacity .12s}
.pp-item:hover .pp-edit{opacity:1}
.pp-edit:hover{color:#5fe0a4}
.pp-meta{color:#767c85;font-size:10px;flex:none}
.pp-empty{padding:16px 12px;color:#767c85;font-size:11px;text-align:center;line-height:1.6}
.pp-foot{display:flex;flex-wrap:wrap;align-items:center;gap:4px 8px;padding:6px 12px;font-size:10px;color:#6b7078;border-top:1px solid #303236;background:#1f2124;position:relative;z-index:1}
.pf-tip{flex:1 1 100%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.pp-foot .cmp-link{color:#5fa8ff;cursor:pointer;flex:none}
.pp-prog{position:relative;height:18px;background:#1b1c1f;border-top:1px solid #303236}
.pp-prog b{position:absolute;left:0;top:0;bottom:0;background:rgba(53,181,127,.28);transition:width .12s}
.pp-prog em{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;font-style:normal;font-size:10px;color:#9aa0a8}
.cv-loading{position:absolute;top:50%;left:50%;transform:translate(-50%,-50%);color:#e8eaee}
/* eDrawings 真实快照浮层（白色主题） */
.cv-snap{position:absolute;inset:0;background:#f4f5f7;display:flex;flex-direction:column;z-index:20}
.cv-snap-bar{display:flex;align-items:center;gap:8px;padding:7px 12px;background:#fff;border-bottom:1px solid #e8eaee;color:#2b3138;font-size:12px}
.cv-snap-sub{color:#8a9098;font-size:11px}
.cv-snap-acts{margin-left:auto;display:flex;gap:12px;font-size:14px;color:#8a9098}
.cv-snap-acts i{cursor:pointer}
.cv-snap-acts i:hover{color:#26a174}
.cv-snap img{flex:1;min-height:0;width:100%;object-fit:contain;background:#eceff2}
.cv-snap-load{flex:1;display:flex;align-items:center;justify-content:center;color:#8a9098;font-size:12px}
</style>
