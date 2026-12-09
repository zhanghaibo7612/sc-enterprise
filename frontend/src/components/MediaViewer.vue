<template>
  <div class="media-viewer" v-if="asset">
    <div class="mv-top">
      <div class="mv-title"><i class="el-icon-back" @click="$emit('close')"></i> {{ asset.name }}</div>
      <div class="mv-actions">
        <span class="mv-kind">{{ kindLabel }}</span>
        <button class="mv-dl" @click="download"><i class="el-icon-download"></i> 下载</button>
      </div>
    </div>
    <div class="mv-body">
      <!-- 图片 -->
      <div v-if="kind==='image'" class="mv-image-wrap" @wheel.prevent="zoom">
        <img v-if="!imgError" :src="fileUrl(asset)" :style="{transform:'scale('+scale+')'}" @error="imgError=true"/>
        <div v-else class="mv-fallback"><i class="el-icon-picture-outline"></i><div>图片加载失败</div></div>
        <div class="mv-zoom-tip">滚轮缩放 · {{ Math.round(scale*100) }}% <span @click="scale=1">重置</span></div>
      </div>
      <!-- 视频 -->
      <div v-else-if="kind==='video'" class="mv-video-wrap">
        <video v-if="!mediaError" :src="fileUrl(asset)" controls playsinline @error="mediaError=true"></video>
        <div v-else class="mv-media-tip"><i class="el-icon-video-camera"></i><div>演示素材为占位文件，无实际视频内容</div></div>
      </div>
      <!-- 音频 -->
      <div v-else-if="kind==='audio'" class="mv-audio-wrap">
        <div class="mv-audio-cover"><i class="el-icon-headset"></i></div>
        <div class="mv-audio-name">{{ asset.name }}</div>
        <audio v-if="!mediaError" :src="fileUrl(asset)" controls @error="mediaError=true"></audio>
        <div v-else class="mv-media-tip"><i class="el-icon-headset"></i><div>演示素材为占位文件，无实际音频内容</div></div>
      </div>
      <!-- 文档 / 其他 -->
      <div v-else class="mv-doc-wrap">
        <div class="mv-doc-icon"><i :class="docIcon"></i></div>
        <div class="mv-doc-name">{{ asset.name }}</div>
        <div class="mv-doc-meta">{{ formatLabel }} · {{ fmtSize(asset.size) }} · {{ asset.uploader }} · {{ asset.created_at }}</div>
        <div class="mv-doc-tip">此格式暂不支持在线预览，可下载后查看</div>
        <button class="mv-dl big" @click="download"><i class="el-icon-download"></i> 下载文件</button>
      </div>
    </div>
  </div>
</template>

<script>
export default {
  name: 'MediaViewer',
  props: { asset: Object, fileUrl: Function },
  data(){ return { scale:1, imgError:false, mediaError:false } },
  computed:{
    kind(){
      const t=this.asset.file_type;
      if(t==='image') return 'image';
      if(t==='video') return 'video';
      if(t==='audio') return 'audio';
      return 'document';
    },
    kindLabel(){ return { image:'图片预览', video:'视频播放', audio:'音频播放', document:'文件预览' }[this.kind] },
    formatLabel(){ const e=(this.asset.name||'').split('.').pop(); return e && e.length<=6 ? e.toUpperCase() : (this.asset.file_type||'FILE').toUpperCase() },
    docIcon(){
      const t=this.asset.file_type;
      if(t==='document') return 'el-icon-document';
      return 'el-icon-folder-opened';
    }
  },
  methods:{
    zoom(e){ this.scale=Math.max(.5,Math.min(4, this.scale + (e.deltaY>0?-.12:.12))) },
    fmtSize(b){ if(!b)return '0 KB'; if(b<1024)return '1 KB'; if(b<1048576)return (b/1024).toFixed(0)+' KB'; if(b<1073741824)return (b/1048576).toFixed(1)+' MB'; return (b/1073741824).toFixed(2)+' GB' },
    download(){
      const a=this.asset;
      fetch(this.fileUrl(a)).then(r=>r.blob()).then(b=>{ const url=URL.createObjectURL(b);
        const el=document.createElement('a'); el.href=url; el.download=a.name; el.click();
        URL.revokeObjectURL(url); this.$message.success('已开始下载 '+a.name) }).catch(()=>this.$message.error('下载失败'));
    }
  }
}
</script>

<style scoped>
.media-viewer{position:fixed;inset:0;z-index:3000;background:#1e2023;display:flex;flex-direction:column;color:#d5d8dc;font-size:12px}
.mv-top{display:flex;justify-content:space-between;align-items:center;background:#17181a;padding:10px 16px;border-bottom:1px solid #2c2e31}
.mv-title{font-size:13px;font-weight:600}
.mv-title i{cursor:pointer;margin-right:10px;color:#9aa0a8}
.mv-actions{display:flex;align-items:center;gap:12px}
.mv-kind{color:#8a8f98;font-size:11px}
.mv-dl{background:#2e9d6e;border:1px solid #2e9d6e;color:#fff;padding:6px 14px;border-radius:3px;cursor:pointer;font-size:12px;font-weight:600}
.mv-dl:hover{background:#35b57f}
.mv-body{flex:1;min-height:0;display:flex;align-items:center;justify-content:center;padding:24px}
.mv-image-wrap{position:relative;max-width:100%;max-height:100%;display:flex;align-items:center;justify-content:center;overflow:hidden}
.mv-image-wrap img{max-width:100%;max-height:calc(100vh - 120px);object-fit:contain;transition:transform .15s;cursor:zoom-in}
.mv-zoom-tip{position:absolute;left:50%;bottom:10px;transform:translateX(-50%);background:rgba(20,20,22,.82);border:1px solid #3a3d41;border-radius:4px;padding:5px 12px;font-size:11px;color:#9aa0a8;white-space:nowrap}
.mv-zoom-tip span{margin-left:10px;color:#35b57f;cursor:pointer}
.mv-fallback,.mv-media-tip{color:#767c85;text-align:center;line-height:2}
.mv-fallback i,.mv-media-tip i{font-size:48px;display:block;margin-bottom:8px}
.mv-video-wrap{max-width:100%;max-height:100%;display:flex;align-items:center;justify-content:center}
.mv-video-wrap video{max-width:100%;max-height:calc(100vh - 120px);background:#000}
.mv-audio-wrap{width:420px;max-width:100%;text-align:center}
.mv-audio-cover{width:180px;height:180px;margin:0 auto 20px;border-radius:12px;background:linear-gradient(135deg,#3b82f6,#1d4ed8);display:flex;align-items:center;justify-content:center}
.mv-audio-cover i{font-size:72px;color:#fff}
.mv-audio-name{font-size:15px;margin-bottom:24px;color:#e4e6ea}
.mv-audio-wrap audio{width:100%}
.mv-doc-wrap{text-align:center;max-width:520px}
.mv-doc-icon{width:120px;height:120px;margin:0 auto 20px;border-radius:12px;background:#2a2c2f;display:flex;align-items:center;justify-content:center}
.mv-doc-icon i{font-size:56px;color:#9aa0a8}
.mv-doc-name{font-size:16px;color:#e4e6ea;margin-bottom:10px;word-break:break-all}
.mv-doc-meta{color:#8a8f98;font-size:11px;margin-bottom:16px}
.mv-doc-tip{color:#767c85;font-size:11px;margin-bottom:24px}
.mv-dl.big{padding:9px 26px;font-size:13px}
</style>
