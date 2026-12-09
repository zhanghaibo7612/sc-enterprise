<template>
  <div>
    <div class="page-head"><div><h1>{{ $t('databoard') }}</h1><p class="subtitle">运营数据与统计分析</p></div></div>
    <el-row :gutter="16">
      <el-col :span="12"><el-card shadow="never" header="素材类型分布"><div ref="pie" style="height:280px"></div></el-card></el-col>
      <el-col :span="12"><el-card shadow="never" header="上传趋势"><div ref="line" style="height:280px"></div></el-card></el-col>
    </el-row>
    <el-card shadow="never" header="活跃成员排行" style="margin-top:16px"><el-table :data="rank" size="small"><el-table-column type="index" label="#" width="50"></el-table-column><el-table-column label="成员" prop="name"></el-table-column><el-table-column label="操作数" prop="count"></el-table-column><el-table-column label="占比"><template slot-scope="s"><el-progress :percentage="s.row.pct"/></template></el-table-column></el-table></el-card>
  </div>
</template>
<script>
import * as echarts from 'echarts'
export default{name:'DataBoard',data(){return{rank:[{name:'沈知远',count:128,pct:100},{name:'李娜',count:96,pct:75},{name:'陈宇',count:74,pct:58},{name:'王芳',count:31,pct:24}]}},
  mounted(){this.$nextTick(()=>{
    const p=echarts.init(this.$refs.pie);p.setOption({tooltip:{trigger:'item'},series:[{type:'pie',radius:['40%','70%'],data:[{value:6,name:'图片'},{value:1,name:'视频'},{value:1,name:'音频'}]}]})
    const l=echarts.init(this.$refs.line);l.setOption({tooltip:{trigger:'axis'},xAxis:{type:'category',data:['11-06','11-12','11-18','11-23','11-28']},yAxis:{type:'value'},series:[{type:'line',smooth:true,data:[1,3,2,4,3],itemStyle:{color:'#5ac2f0'},areaStyle:{color:'#5ac2f0',opacity:.2}}]})
    window.addEventListener('resize',()=>{p.resize();l.resize()})
  })}
}
</script>
<style scoped>
.page-head{margin-bottom:16px}.page-head h1{margin:0;font-size:22px;font-weight:800}.subtitle{margin:5px 0 0;font-size:12px;color:#86909c}
</style>
