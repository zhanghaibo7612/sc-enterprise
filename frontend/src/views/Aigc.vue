<template>
  <div>
    <div class="page-head"><div><h1>{{ $t('aigc') }}</h1><p class="subtitle">AI 生成任务 · 模型 {{ models.length }} 个</p></div><el-button type="primary" size="small" icon="el-icon-plus" @click="showCreate=true">新建生成</el-button></div>
    <el-row :gutter="14">
      <el-col :span="8" v-for="t in tasks" :key="t.id"><el-card shadow="hover" class="gen"><div class="gi" :style="{background:palette(t.seed)}"><i class="el-icon-magic-stick"></i><span class="mc">{{ t.model }}</span></div><div class="gb"><div class="gp">{{ t.prompt }}</div><div class="gm"><el-tag size="mini">{{ t.style }}</el-tag><span>{{ t.size }}</span><el-button type="text" size="mini" icon="el-icon-delete" style="float:right" @click="remove(t)"></el-button></div></div></el-card></el-col>
    </el-row>
    <el-dialog title="新建 AI 生成" :visible.sync="showCreate" width="500px">
      <el-form label-width="80px"><el-form-item label="提示词"><el-input type="textarea" v-model="form.prompt" :rows="3" placeholder="描述你想生成的画面…"/></el-form-item>
        <el-form-item label="模型"><el-select v-model="form.model"><el-option v-for="m in models" :key="m.name" :label="m.name" :value="m.name"/></el-select></el-form-item>
        <el-form-item label="风格"><el-select v-model="form.style"><el-option v-for="s in styles" :key="s" :label="s" :value="s"/></el-select></el-form-item>
        <el-form-item label="尺寸"><el-radio-group v-model="form.size"><el-radio-button label="1024x1024"/><el-radio-button label="1024x1536"/><el-radio-button label="1536x1024"/></el-radio-group></el-form-item>
      </el-form>
      <span slot="footer"><el-button size="small" @click="showCreate=false">取消</el-button><el-button size="small" type="primary" :loading="busy" @click="generate">生成</el-button></span>
    </el-dialog>
  </div>
</template>
<script>
import { mapState, mapActions } from 'vuex'
export default{
  name:'Aigc',data(){return{showCreate:false,busy:false,form:{prompt:'',model:'SDXL',style:'写实',size:'1024x1024'},styles:['写实','动漫','赛博朋克','水彩','3D 渲染']}},
  computed:{...mapState('ai',['tasks','models'])},
  created(){Promise.all([this.loadTasks(),this.loadModels()]).catch(e=>this.$message.error(e.message))},
  methods:{...mapActions('ai',['loadTasks','loadModels','deleteTask']),
    palette(seed){const p=[['#3b5bdb','#7048e8'],['#e64980','#f76707'],['#0ca678','#1098ad'],['#6741d9','#e64980']];const c=p[(seed||0)%p.length];return `linear-gradient(135deg,${c[0]},${c[1]})`},
    generate(){if(!this.form.prompt.trim())return this.$message.warning('请输入提示词');this.busy=true;this.$store.dispatch('ai/generate',this.form).then(()=>{this.$message.success('生成完成');this.showCreate=false;this.busy=false;this.form.prompt=''}).catch(e=>{this.$message.error(e.message);this.busy=false})},
    remove(t){this.$confirm('删除这条记录？').then(()=>this.deleteTask(t.id))}
  }
}
</script>
<style scoped>
.page-head{display:flex;justify-content:space-between;align-items:flex-start;margin-bottom:16px}.page-head h1{margin:0;font-size:22px;font-weight:800}.subtitle{margin:5px 0 0;font-size:12px;color:#86909c}
.gen{margin-bottom:14px}.gi{height:130px;border-radius:6px;display:flex;align-items:center;justify-content:center;color:#fff;font-size:44px;position:relative}
.mc{position:absolute;top:8px;left:8px;background:rgba(0,0,0,.4);font-size:10px;padding:2px 7px;border-radius:4px}
.gp{font-size:12px;font-weight:600;line-height:1.5;height:36px;overflow:hidden}.gm{margin-top:8px;font-size:11px;color:#86909c;display:flex;align-items:center;gap:8px}
</style>
