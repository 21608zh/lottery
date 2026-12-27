<script setup lang="ts">
import { computed, ref, shallowRef, watch, onBeforeUnmount } from 'vue'
import { ChartSpline, Download, Play } from 'lucide-vue-next'
import { format, games, type Game, type Ticket } from './model'
import { methods, type Method, type Setup } from './stats'
import { csv, post, type Draw } from './review'
import IssuePicker from './IssuePicker.vue'
import Chart from './Chart.vue'

interface RecordItem {ticket:Ticket,hits:number[],prize:string|null}
interface Group {wins:number,pending:number,hits:number[],prizes:Record<string,number>,records:RecordItem[]}
interface Report {
  groups:Group[],draws:Draw[],first_training:string,
  simulation:{mean:number,low:number,high:number,rounds:number,distribution:[number,number][]}
}
const props=defineProps<{initial:Game}>()
const emit=defineEmits<{sync:[game:Game]}>()
const game=ref(props.initial)
const periods=ref(30), lookback=ref(100), count=ref(1), seed=ref(2026), issue=ref('')
const choices=ref<string[]>(['hot','cold','mix'])
const saved=computed(()=>{
  try{
    const data=JSON.parse(localStorage.getItem('lottery-strategy-'+game.value)||'[]')
    if(Array.isArray(data))return data.filter(d=>d?.plan?.strategy && Object.hasOwn(methods,d.plan.strategy.method)) as {name:string,plan:Setup}[]
  }catch{ /* Built-in strategies remain available. */ }
  return []
})
const total=computed(()=>periods.value*count.value)
const report=shallowRef<Report>()
const names=ref<string[]>([])
const active=ref(1), page=ref(0)
const error=ref(''),busy=ref(false)
let controller:AbortController|undefined
function reset(){
  controller?.abort()
  busy.value=false
  report.value=undefined
  error.value=''
  page.value=0
  active.value=1
}
watch(game,()=>{choices.value=['hot','cold','mix'];issue.value=''})
watch([choices,game,issue,lookback,periods,count,seed],reset,{deep:true})
watch(active,()=>page.value=0)
onBeforeUnmount(reset)
async function run(){
  reset()
  if(!choices.value.length || choices.value.length>12){error.value='请选择 1 至 12 个策略';return}
  const task=controller=new AbortController()
  busy.value=true
  try{
    names.value=['均匀随机']
    const variants=choices.value.map(k=>{
      if(k.startsWith('saved')){
        const s=saved.value[Number(k.slice(5))]
        names.value.push('收藏 · '+s.name)
        return s.plan
      }
      names.value.push(methods[k as Method][0])
      return {strategy:{method:k},front:[],back:[]}
    })
    const data=await post<Report>(game.value+'/backtest',{variants,periods:periods.value,
      count:count.value,window:lookback.value,seed:seed.value,issue:issue.value||null},task.signal)
    if(!task.signal.aborted)report.value=data
  }catch(e){if(!task.signal.aborted)error.value=(e as Error).message}
  finally{if(!task.signal.aborted)busy.value=false}
}
const sim=computed(()=>report.value?.simulation)
const group=computed(()=>report.value?.groups[active.value])
const chart=computed(()=>{
  const r=report.value!
  return {
    color:['#8f9c98','#138468'],tooltip:{trigger:'axis',renderMode:'richText'},
    grid:{left:34,right:24,top:16,bottom:36},
    xAxis:{type:'category',data:r.draws.map(d=>d.issue),boundaryGap:false},
    yAxis:{type:'value',minInterval:1},
    series:[...new Set([0,active.value])].map(index=>{
      let hits=0
      const records=r.groups[index].records
      return {type:'line',name:names.value[index],step:'end',showSymbol:false,lineStyle:{width:2.5},
        data:r.draws.map((_,i)=>{
          for(const l of records.slice(i*count.value,(i+1)*count.value))
            if(l.prize && l.prize!=='福运奖待核')hits++
          return hits
        })}
    })
  }
})
const histogram=computed(()=>{
  const map=new Map(sim.value!.distribution)
  const first=sim.value!.distribution[0][0]
  const values=Array.from({length:sim.value!.distribution.at(-1)![0]-first+1},(_,i)=>i+first)
  return {
    tooltip:{trigger:'axis'},grid:{left:38,right:12,top:16,bottom:36},
    xAxis:{type:'category',data:values.map(n=>n+'注')},yAxis:{type:'value',minInterval:1},
    series:[{type:'bar',name:'模拟轮数',data:values.map(n=>map.get(n)||0),
      itemStyle:{color:'#dfa134',borderRadius:[4,4,0,0]},barMaxWidth:36}]
  }
})
function download(){
  const r=report.value!
  csv(game.value+'-backtest-'+r.draws.at(-1)!.issue,[
    ['彩种','策略','种子','训练期数','回测期数','每期注数','开奖期号','日期','开奖号码','模拟选号','主区命中','副区命中','奖级'],
    ...r.groups.flatMap((g,j)=>g.records.map((l,i)=>{
      const d=r.draws[Math.floor(i/count.value)]
      return [games[game.value].title,names.value[j],seed.value,lookback.value,periods.value,count.value,
        d.issue,d.date,format(d),format(l.ticket),...l.hits,l.prize||'未中奖']
    }))
  ])
}
</script>
<template>
<section class="review">
  <div class="rhead">
    <h2><ChartSpline/>策略回测</h2>
    <div class="games flex"><button v-for="(g,k) in games" :key="k" :aria-pressed="game===k" @click="game=k">{{g.title}}</button></div>
    <button class="rtext" @click="emit('sync',game)">管理开奖数据 ›</button>
  </div>
  <form class="rbox paper" @submit.prevent="run">
    <h3>滚动回测</h3>
    <p>每期用此前的 {{lookback}} 期开奖生成 {{count}} 注单式，再与当期开奖结果对照。每种策略共 {{total}} 注，另加一组均匀随机作为参照。</p>
    <div class="rfields">
      <IssuePicker label="截止期号（留空取最新）" :game="game" v-model="issue"/>
      <label>训练窗口<select v-model="lookback"><option v-for="n in [10,30,50,100,300]" :key="n" :value="n">{{n}} 期</option></select></label>
      <label>回测长度<select v-model="periods"><option v-for="n in [10,30,50,100,300]" :key="n" :value="n">{{n}} 期</option></select></label>
      <label>每期注数<select v-model="count"><option v-for="n in [1,3,5]" :key="n" :value="n">{{n}} 注</option></select></label>
      <label>随机种子<input required type="number" min="0" max="999999999" v-model.number="seed"></label>
    </div>
    <div class="rline">
      <button type="button" v-for="(m,k) in methods" :key="k" :title="m[1]" :aria-pressed="choices.includes(k)"
        @click="choices=choices.includes(k)?choices.filter(x=>x!==k):[...choices,k]">{{m[0]}}</button>
    </div>
    <div v-if="saved.length" class="rline">
      <b>已保存策略</b>
      <label v-for="(s,i) in saved" :key="i"><input type="checkbox" v-model="choices" :value="'saved'+i"> {{s.name}}</label>
      <small>保留锁号、排除号及约束，统一使用上面的滚动窗口，忽略原日期范围。</small>
    </div>
    <div class="rline spread">
      <small>固定数据、参数及种子可复现结果。历史表现无法预测未来开奖。</small>
      <button class="primary" :disabled="busy"><Play/>{{busy?'正在回测…':'开始回测'}}</button>
    </div>
    <p v-if="error" role="alert">{{error}}</p>
  </form>
  <template v-if="report && group && sim">
    <div class="paper rbox">
      <div class="rline spread">
        <h3>策略对比</h3><button @click="download"><Download/>导出回测 CSV</button>
      </div>
      <p>训练自 {{report.first_training}} 期开始 · 回测 {{report.draws[0].issue}} 至 {{report.draws.at(-1)?.issue}} 期 · 每项 {{total}} 注</p>
      <div class="rtable"><table>
        <thead><tr><th>点击策略查看明细</th><th>中奖注数</th><th>中奖占比</th><th v-for="n in games[game].names" :key="n">{{n}}平均命中</th><th>待核</th></tr></thead>
        <tbody><tr v-for="(g,i) in report.groups" :key="i" :class="{chosen:i===active}" @click="active=i">
          <td><button :aria-pressed="active===i">{{names[i]}}</button></td>
          <td>{{g.wins}}</td><td>{{(100*g.wins/total).toFixed(2)}}%</td>
          <td v-for="(n,j) in g.hits" :key="j">{{(n/total).toFixed(2)}}</td><td>{{g.pending}}</td>
        </tr></tbody>
      </table></div>
      <p v-if="report.groups.some(g=>g.pending)">福运奖状态不明的 3 + 0 组合暂不计入中奖，随机模拟采用相同口径。</p>
    </div>
    <div class="rplots">
      <div class="paper rbox">
        <h3>累计中奖注数</h3><p>灰线为均匀随机 <span v-if="active" class="won"> · 绿线为{{names[active]}}</span></p>
        <Chart :options="chart"/>
      </div>
      <div class="paper rbox">
        <h3>随机模拟 · {{sim.rounds}} 轮</h3>
        <p>同等注数下平均中奖 {{sim.mean}} 注，第 5 至 95 百分位为 {{sim.low}} 至 {{sim.high}} 注。柱高为轮数。</p>
        <Chart :options="histogram"/>
      </div>
    </div>
    <div class="paper rbox">
      <h3>{{names[active]}} · 逐期明细</h3>
      <p>{{Object.entries(group.prizes).map(([k,v])=>k+' × '+v).join(' · ')||'暂无确认中奖'}} · 仅统计基本奖级</p>
      <div class="rtable"><table>
        <thead><tr><th>期号</th><th>模拟选号</th><th>开奖号码</th><th>命中</th><th>奖级</th></tr></thead>
        <tbody><tr v-for="(l,i) in group.records.slice(page*15,page*15+15)" :key="i">
          <td>{{report.draws[Math.floor((page*15+i)/count)].issue}}</td>
          <td>{{format(l.ticket)}}</td><td>{{format(report.draws[Math.floor((page*15+i)/count)])}}</td>
          <td>{{l.hits.join('+')}}</td><td :class="{won:l.prize}">{{l.prize||'未中奖'}}</td>
        </tr></tbody>
      </table></div>
      <div v-if="total>15" class="rline"><button :disabled="!page" @click="page--">上一页</button>
        {{page+1}} / {{Math.ceil(total/15)}} <button :disabled="(page+1)*15>=total" @click="page++">下一页</button></div>
    </div>
  </template>
</section>
</template>
