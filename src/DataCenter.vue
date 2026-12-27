<script setup lang="ts">
import { computed, ref, shallowRef, onUnmounted, watch } from 'vue'
import { ArrowLeft, ChartNoAxesCombined, Database, Download, RefreshCw, Upload } from 'lucide-vue-next'
import { games, zones, type Query, type Game, type Zone, type Ticket } from './model'
import { api, type Status, type DataSet, type Setup, type Strategy } from './stats'
import Analysis from './Analysis.vue'
import StrategyLab from './StrategyLab.vue'
import './center.css'

const props=defineProps<{query:Query,loading:boolean,initial:string}>()
const emit=defineEmits<{close:[],apply:[game:Game,s:Setup]}>()
const game=ref(props.query.lottery)
const rule=computed(()=>games[game.value])
const tab=ref(props.initial)
const lab='策略实验室'
const tabs=['冷热分析','遗漏排行','号码走势','形态分析','关联分析','历史开奖',lab]
const zone=ref<Zone>('front')
const focus=ref(1)
const status=ref<Status>()
const data=shallowRef<DataSet>()
const error=ref('')
const note=ref('')
const syncing=ref(false)
const refreshing=ref(false)
const windowSize=ref(props.query.strategy?.window??100)
const start=ref(props.query.strategy?.start||'')
const end=ref(props.query.strategy?.end||'')
const locked=ref<Ticket>({front:[...props.query.front],back:[...props.query.back]})
const input=ref<HTMLInputElement>()
const range=computed(()=>{
  const params=new URLSearchParams({window:String(windowSize.value),focus:String(focus.value),zone:zone.value})
  if(windowSize.value===0){
    if(start.value)params.set('start',start.value)
    if(end.value)params.set('end',end.value)
  }
  return params.toString()
})
let timer:number|undefined
let serial=0
let active=true
onUnmounted(()=>{active=false;clearTimeout(timer);serial++})
function time(value?:string|null){return value?.slice(0,16).replace('T',' ')||'尚无记录'}
function setRange(s:Strategy){
  windowSize.value=s.window
  start.value=s.start||''
  end.value=s.end||''
}
function selectGame(g:Game){
  if(game.value===g)return
  game.value=g
  zone.value='front'
  focus.value=1
  locked.value={front:[],back:[]}
  status.value=undefined
  note.value=''
}
function toggle(){
  const list=locked.value[zone.value]
  const i=list.indexOf(focus.value)
  if(i<0)list.push(focus.value)
  else list.splice(i,1)
}
async function refresh(){
  const id=++serial
  clearTimeout(timer)
  error.value=''
  refreshing.value=true
  try{
    const result=await api<Status>(game.value+'/status')
    if(id!==serial)return
    status.value=result
    if(active) timer=window.setTimeout(refresh,result.busy||(!result.count&&!result.checked)?3000:1800000)
    if(!result.count){data.value=undefined;return}
    const stats=await api<DataSet>(game.value+'/analysis?'+range.value)
    if(id===serial)data.value=stats
  }catch(e){
    if(id===serial){error.value=(e as Error).message;data.value=undefined}
  }finally{if(id===serial)refreshing.value=false}
}
watch([game,range],()=>{data.value=undefined;refresh()},{immediate:true})
watch(()=>props.initial,t=>tab.value=t)
async function sync(deep=false){
  if(syncing.value)return
  syncing.value=true;note.value=''
  try{
    const res=await api<Status>(game.value+'/sync?deep='+deep,{method:'POST'})
    note.value=res.note||'检查完成，已收录 '+res.count+' 期'
  }catch(e){note.value=(e as Error).message}
  finally{syncing.value=false;if(active)refresh()}
}
async function upload(){
  const f=input.value?.files?.[0]
  if(!f)return
  syncing.value=true
  try{
    const res=await api<{added:number,duplicates:number}>(game.value+'/csv',{method:'POST',body:f})
    note.value='导入 '+res.added+' 期，忽略重复 '+res.duplicates+' 期'
  }catch(e){note.value=(e as Error).message}
  finally{if(input.value)input.value.value='';syncing.value=false;if(active)refresh()}
}
</script>
<template>
  <section class="center">
    <div class="centerTitle between">
      <h1><ChartNoAxesCombined/>数据分析</h1><button class="asLink" @click="emit('close')"><ArrowLeft/>返回选号</button>
    </div>
    <section class="paper pane controls">
      <div class="between">
        <div class="games flex"><button v-for="(g,key) in games" :key="key" :disabled="syncing" :aria-pressed="game===key" @click="selectGame(key)">{{g.title}}</button></div>
        <div class="ranges">
          <button v-for="n in [10,30,50,100,300,0]" :key="n" :aria-pressed="windowSize===n" @click="windowSize=n">{{n?'近 '+n+' 期':'自定义'}}</button>
        </div>
      </div>
      <div class="dates" v-if="windowSize===0">
        <input type="date" v-model="start" aria-label="开始日期">至<input type="date" v-model="end" aria-label="结束日期">
        <button @click="start='';end=''">全部历史</button>
      </div>
      <div class="dataStatus between">
        <span><Database/>{{status?'本机 SQLite · '+status.count+' 期':'读取本机数据库…'}}
          <template v-if="status?.latest">　截至 {{status.latest.issue}} 期 · {{status.latest.date}}</template></span>
        <button class="asLink" :disabled="syncing||status?.busy" @click="sync()"><RefreshCw :class="{'animate-spin':syncing||status?.busy}"/>{{syncing||status?.busy?'同步中':'同步最新'}}</button>
      </div>
      <details>
        <summary>数据管理与来源{{status?.gap_count?' · 存在缺期':''}}</summary>
        <div v-if="status" class="fine">
          <p>数据来源　{{status.sources.join('、')||'尚未入库'}}　最早期号 {{status.first||'—'}}</p>
          <p>北京时间　上次检查 {{time(status.checked)}}　上次写入 {{time(status.updated)}}</p>
          <p>{{status.gap_count?'发现 '+status.gap_count+' 个年内缺期或空缺年份，如 '+status.missing.join('、'):'暂未发现年内缺期'}}。每 30 分钟检查一次，完整同步会逐页核对。</p>
        </div>
        <div class="manage">
          <button :disabled="syncing||status?.busy" @click="sync(true)">完整同步</button>
          <a :href="'/api/v1/history/'+game+'/csv'" download><Download/>导出全部 CSV</a>
          <input type="file" ref="input" accept=".csv" hidden @change="upload">
          <button :disabled="syncing||status?.busy" @click="input?.click()"><Upload/>导入 CSV</button>
        </div>
        <p class="fine">UTF-8，最多 4 MB。表头 lottery,issue,date,front,back，号码以空格分隔。可按导出文件填写。重复忽略，冲突则整份取消。</p>
      </details>
      <p v-if="note||status?.note" role="status" class="fine">{{note||status?.note}}</p>
    </section>
    <div class="tabs">
      <button v-for="t in tabs" :key="t" :aria-pressed="tab===t" @click="tab=t">{{t}}</button>
    </div>
    <div class="between subbar">
      <div class="zoneButtons" v-if="tab!==lab && tab!=='历史开奖'">
        <button v-for="(z,i) in zones" :key="z" :aria-pressed="z===zone" @click="zone=z;focus=1">{{rule.names[i]}}</button>
      </div>
      <p v-if="data" class="fine">样本 {{data.records.length}} 期　{{data.records.at(-1)?.date}} 至 {{data.records[0].date}}</p>
    </div>
    <p v-if="error" class="paper pane" role="alert">{{error}} <button @click="refresh">重试</button></p>
    <StrategyLab v-show="tab===lab" :key="game" :query="query" :game="game" :locks="locked"
      :window="windowSize" :start="start" :end="end" :loading="loading||!data||refreshing"
      @range="setRange" @apply="emit('apply',game,$event)"/>
    <Analysis v-if="tab!==lab && data" :game="game" :data="data" :tab="tab" :zone="zone" :focus="focus" :locked="locked[zone].includes(focus)"
      @select="focus=$event" @lock="toggle" @lab="tab=lab"/>
    <section v-if="!data&&!error" class="paper pane empty">{{refreshing?'分析中…':status?.busy?'正在初始化开奖数据…':'暂时没有历史数据，请同步最新或导入 CSV。'}}</section>
    <p class="fine caveat">历史统计仅描述所选样本。冷热与遗漏不改变公平独立开奖中各号码的理论概率。</p>
  </section>
</template>
