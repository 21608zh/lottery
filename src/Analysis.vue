<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { ChevronLeft, ChevronRight, LockKeyhole, ArrowRight, Search } from 'lucide-vue-next'
import { games, pad, type Game, type Zone } from './model'
import { colors, heat, type DataSet, type Stat } from './stats'
import Chart from './Chart.vue'

const props=defineProps<{game:Game,zone:Zone,focus:number,tab:string,data:DataSet,locked:boolean}>()
const emit=defineEmits<{select:[n:number],lock:[],lab:[]}>()
const rule=computed(()=>games[props.game])
const nStat=computed(()=>props.data.numbers[props.focus-1])
const rows=computed(()=>props.data.records)
const windows=computed(()=>[10,30,100,300].filter(n=>n<rows.value.length))
const recent=computed(()=>windows.value.map(n=>rows.value.slice(0,n).reduce((counts,row)=>{
  for(const ball of row[props.zone])counts[ball]++
  return counts
},Array(props.data.numbers.length+1).fill(0) as number[])))
const axis={axisLine:{show:false},axisTick:{show:false},axisLabel:{color:'#6d7b75',fontSize:11}}
const lineGrid={left:40,right:16,top:18,bottom:48}
const sort=ref<'count'|'gap'|'max_gap'|'n'|'longest'>('count')
const search=ref('')
const page=ref(0)
const metric=ref('total')
const features:Record<string,string>={total:'和值',span:'跨度',odd:'奇数个数',small:'小号个数',adjacent:'连号对',repeat:'重号',tails:'同尾重复数',thirds:'分区',mod:'012 路',prime:'质 / 合 / 1',ac:'AC 值'}
watch(()=>props.tab,tab=>{sort.value=tab==='遗漏排行'?'gap':'count';search.value='';page.value=0},{immediate:true})
watch([search,rows],()=>page.value=0)
const filtered=computed(()=>rows.value.filter(r=>r.issue.includes(search.value)||r.date.includes(search.value)))
const ordered=computed(()=>[...props.data.numbers].sort((a,b)=>sort.value==='n'?a.n-b.n:b[sort.value]-a[sort.value]||a.n-b.n))
function sign(s:Stat){return heat[s.heat+2]}
const freq=computed(()=>({
  grid:{...lineGrid,bottom:30},tooltip:{trigger:'axis',confine:true},
  xAxis:{...axis,type:'category',data:props.data.numbers.map(x=>pad(x.n))},
  yAxis:{...axis,type:'value',minInterval:1,splitLine:{lineStyle:{color:'#edf0e9'}}},
  series:[{type:'bar',name:'出现次数',barMaxWidth:22,
    data:props.data.numbers.map(s=>({value:s.count,itemStyle:{color:colors[s.heat+2],borderRadius:[5,5,0,0]}})),
    markLine:{symbol:'none',lineStyle:{color:'#274a3c'},label:{position:'insideEndTop',formatter:'理论 '+props.data.expected.toFixed(1)},data:[{yAxis:props.data.expected}]}}]
}))
const chronological=computed(()=>[...rows.value].reverse())
const trend=computed(()=>{
  const series=chronological.value
  const hit=series.map(r=>Number(r[props.zone].includes(props.focus)))
  let sum=0
  return {
    grid:lineGrid,tooltip:{trigger:'axis',confine:true},
    dataZoom:[{type:'slider',height:16,bottom:3,showDetail:false}],
    xAxis:{...axis,type:'category',data:series.map(x=>x.issue)},
    yAxis:{...axis,type:'value',minInterval:1},
    series:[{name:'当期出现',type:'bar',itemStyle:{color:'#ffae43'},data:hit},
      {name:'近 10 期出现次数（窗口内）',type:'line',showSymbol:false,itemStyle:{color:'#16735a'},
      data:hit.map((n,i)=>sum+=n-(hit[i-10]||0))}]
  }
})
const dist=computed(()=>{
  const bins:Record<string,number>={}
  for(const r of rows.value){
    const value=r.shape[metric.value]
    if(value==null)continue
    const key=Array.isArray(value)?value.join(':'):String(value)
    bins[key]=(bins[key]||0)+1
  }
  return Object.entries(bins).sort((a,b)=>b[1]-a[1])
})
const shapeChart=computed(()=>{
  const values=chronological.value.map(r=>r.shape[metric.value])
  const isArray=Array.isArray(values[0])
  return {grid:lineGrid,tooltip:{trigger:'axis',confine:true},
    xAxis:{...axis,type:'category',data:isArray?dist.value.map(d=>d[0]):chronological.value.map(r=>r.issue)},
    yAxis:{...axis,type:'value',minInterval:1},dataZoom:[{type:'slider',height:16,bottom:3,showDetail:false}],
    series:[{type:isArray?'bar':'line',showSymbol:values.length<40,name:isArray?'出现次数':features[metric.value],
      data:isArray?dist.value.map(d=>d[1]):values,itemStyle:{color:'#19785d'}}]}
})
const matrix=computed(()=>{
  const labels=props.data.numbers.map(n=>pad(n.n))
  const data=props.data.matrix.flatMap((row,i)=>row.map((v,j)=>[i,j,v]))
  return {grid:{left:27,right:10,top:10,bottom:72},tooltip:{confine:true,formatter:({value:v}:{value:number[]})=>
    v[0]===v[1]?'同一号码':labels[v[0]]+' 与 '+labels[v[1]]+' 同期出现 '+v[2]+' 次'},
    xAxis:{...axis,type:'category',data:labels},yAxis:{...axis,type:'category',data:labels,inverse:true},
    visualMap:{min:0,max:Math.max(1,...data.map(d=>d[2])),orient:'horizontal',bottom:0,left:'center',inRange:{color:['#f5f4df','#ffcc60','#e24f36']}},
    series:[{type:'heatmap',data}]}
})
const links=computed(()=>props.data.numbers.map((s,i)=>({n:s.n,same:props.data.matrix[props.focus-1][i],next:props.data.next_counts[i]})))
const section=computed(()=>props.zone==='front'?0:1)
const info=computed(()=>{
  const max=rule.value.max[section.value]
  return '小号 01–'+Math.floor(max/2)+' · 三区以 '+Math.ceil(max/3)+'、'+Math.ceil(2*max/3)+' 为前两区上界'
})
</script>
<template>
  <section v-if="tab==='历史开奖'" class="paper pane">
    <div class="between"><h2>历史开奖 · {{filtered.length}} 期</h2><label class="find"><Search/><input v-model.trim="search" placeholder="搜索期号 / 日期" aria-label="搜索历史开奖"></label></div>
    <div class="scrollTable"><table>
      <thead><tr><th>期号</th><th>开奖日期</th><th>{{rule.names[0]}}</th><th>{{rule.names[1]}}</th><th>数据来源</th></tr></thead>
      <tbody><tr v-for="r in filtered.slice(page*15,page*15+15)" :key="r.issue">
        <td>{{r.issue}}</td><td>{{r.date}}</td><td class="danger">{{r.front.map(pad).join('　')}}</td>
        <td class="blue">{{r.back.map(pad).join('　')}}</td><td>{{r.source}}</td>
      </tr></tbody>
    </table></div>
    <div class="pagination"><button :disabled="page===0" @click="page--"><ChevronLeft/>上一页</button>
      {{page+1}} / {{Math.max(1,Math.ceil(filtered.length/15))}}
      <button :disabled="(page+1)*15>=filtered.length" @click="page++">下一页<ChevronRight/></button></div>
  </section>
  <template v-else>
    <section v-if="tab!=='形态分析'" class="paper pane pickPane">
      <div class="between">
        <h2>号码分布 <small>{{rows.length}} 期 · {{rule.names[section]}}</small></h2>
        <div class="legend"><span v-for="(h,i) in heat" :key="h" :style="{'--c':colors[i]}">{{h}}</span></div>
      </div>
      <div class="mapGrid">
        <button v-for="s in data.numbers" :key="s.n" :style="{'--c':colors[s.heat+2]}" :aria-pressed="s.n===focus"
          :aria-label="pad(s.n)+' '+sign(s)+' 开出'+s.count+'次'" @click="emit('select',s.n)">
          <b>{{pad(s.n)}}</b><small>{{tab==='遗漏排行'?'漏 '+s.gap:s.count+' 次'}}</small>
        </button>
      </div>
      <div class="spot">
        <strong>{{pad(focus)}} · {{sign(nStat)}}</strong>
        <span>开出 {{nStat.count}} 次 · 遗漏 {{nStat.last?'':'≥'}}{{nStat.gap}} 期 · 最近 {{nStat.last||'窗口内未出现'}}</span>
        <button @click="emit('lock')"><LockKeyhole/>{{locked?'解除锁定':'锁定此号'}}</button>
        <button @click="emit('lab')">去选号<ArrowRight/></button>
      </div>
    </section>
    <section v-if="tab==='冷热分析'||tab==='号码走势'" class="paper pane">
      <h2>{{tab==='冷热分析'?'出现次数与理论均值':pad(focus)+' 号 · 逐期走势'}}</h2>
      <Chart v-if="tab==='冷热分析'" :options="freq" @pick="emit('select',$event+1)"/>
      <Chart v-else :options="trend"/>
      <p class="fine" v-if="tab==='冷热分析'">按出现次数的标准化偏差 Z 分为五档，以 ±0.5、±1.5 为界。以当前窗口计算，未出现号码的遗漏仅表示下限。</p>
      <p class="fine" v-else>橙柱表示当期出现，绿线表示样本内最近 10 期的出现次数。横轴从旧到新，可拖动下方滑块缩放。</p>
    </section>
    <section v-if="tab==='冷热分析'||tab==='遗漏排行'" class="paper pane">
      <div class="between"><h2>{{tab==='冷热分析'?'号码明细':'遗漏排行'}}</h2>
        <select aria-label="排名方式" v-model="sort"><option value="count">出现次数</option><option value="gap">当前遗漏</option>
          <option value="max_gap">最大遗漏</option><option value="longest">最长连出</option><option value="n">号码顺序</option></select></div>
      <div class="scrollTable"><table>
        <thead><tr><th>号码</th><th>冷热</th><th>次数</th><th>频率</th><th>Z 值</th><th>当前遗漏</th><th>最大遗漏</th><th>平均遗漏</th><th>连出</th><th>最长连出</th><th>最近开出</th><th v-for="n in windows" :key="n">近{{n}}期</th></tr></thead>
        <tbody><tr v-for="s in ordered" :key="s.n" :class="{highlight:s.n===focus}" @click="emit('select',s.n)">
          <td><button>{{pad(s.n)}}</button></td><td>{{sign(s)}}</td><td>{{s.count}}</td><td>{{(s.freq*100).toFixed(1)}}%</td><td>{{s.z}}</td>
          <td>{{s.last?'':'≥'}}{{s.gap}}</td><td>{{s.max_gap}}</td><td>{{s.mean_gap??'—'}}</td><td>{{s.streak}}</td><td>{{s.longest}}</td><td>{{s.last||'—'}}</td>
          <td v-for="(counts,i) in recent" :key="i">{{counts[s.n]}} 次</td>
        </tr></tbody>
      </table></div>
      <p class="fine">仅按窗口内已收录的期次计算，平均遗漏只取两次出现间的完整间隔。最大遗漏包含窗口首尾。</p>
    </section>
    <section v-if="tab==='形态分析'" class="paper pane">
      <h2>形态分析 <small>{{rule.names[section]}} · {{info}}</small></h2>
      <div class="featureList"><button v-for="(name,k) in features" :key="k" :aria-pressed="k===metric" @click="metric=k">{{name}}</button></div>
      <Chart :options="shapeChart"/>
      <p class="fine">数值指标按期展示，比例指标按组合计数。重号比较连续两期，同尾按多出的同尾球数统计，AC 值为不同正差值个数减球数再加 1。</p>
      <h3>样本内最常见的{{features[metric]}}</h3>
      <div class="featureList"><span v-for="[s,n] in dist.slice(0,10)" :key="s"><b>{{s}}</b> · {{n}} 次</span></div>
    </section>
    <template v-if="tab==='关联分析'">
      <section class="paper pane">
        <h2>{{pad(focus)}} 号 · 共现与下期分布</h2>
        <p class="fine">同区任意一对号码理论共现 {{data.pair_expected.toFixed(2)}} 次。下期统计取 {{data.next_sample}} 对有效连续期，单号基准 {{(100*rule.size[section]/rule.max[section]).toFixed(1)}}%。</p>
        <div class="scrollTable"><table><thead><tr><th>号码</th><th>同期次数</th><th>与理论差</th><th>下期次数</th><th>下期频率</th></tr></thead>
        <tbody><tr v-for="r in [...links].sort((a,b)=>b.same-a.same||b.next-a.next)" :key="r.n"><td>{{pad(r.n)}}</td>
          <td>{{r.n===focus?'—':r.same}}</td><td>{{r.n===focus?'—':(r.same-data.pair_expected).toFixed(2)}}</td><td>{{r.next}}</td>
          <td>{{data.next_sample?(100*r.next/data.next_sample).toFixed(1)+'%':'—'}}</td></tr></tbody></table></div>
      </section>
      <section v-if="rule.size[section]>1" class="paper pane">
        <h2>同区共现热力图</h2>
        <Chart class="matrix" :options="matrix" @pick="emit('select',$event+1)"/>
        <template v-for="(entries,i) in [data.pairs,data.triples]" :key="i">
          <template v-if="entries.length"><h3>{{i?'三':'两'}}数组合 · 前十</h3>
            <div class="featureList"><span v-for="([p,v],j) in entries" :key="j"><b>{{p.map(pad).join(' ')}}</b> · {{v}} 次</span></div>
          </template>
        </template>
      </section>
      <p v-else class="fine">蓝球每期仅开出一颗，没有同区共现组合。</p>
    </template>
  </template>
</template>
