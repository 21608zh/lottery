<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { Bookmark, Check, Trash2, SlidersHorizontal, Sparkles } from 'lucide-vue-next'
import { games, zones, pad, type Game, type Query } from './model'
import { methods, type Method, type Strategy, type Filter, type Setup } from './stats'

const props=defineProps<{game:Game,query:Query,window:number,start:string,end:string,locks:Record<'front'|'back',number[]>,loading:boolean}>()
const emit=defineEmits<{apply:[plan:Setup],range:[s:Strategy]}>()
const same=props.query.lottery===props.game
const cfg=same?props.query.strategy:undefined
const method=ref<Method>(cfg?.method||'hot')
const weights=ref(cfg?.weights.slice()||[30,20,15,20,15])
const fields:Record<Filter,string>={odd:'奇数个数',small:'小号个数',min_sum:'最小和值',max_sum:'最大和值',adjacent:'最多连号对',repeat:'最多重号',hot:'热号个数',cold:'冷号个数'}
const filters=ref<Partial<Record<Filter,number|string>>>({})
const excluded=ref({front:cfg?.exclude_front.slice()||[],back:cfg?.exclude_back.slice()||[]})
const thirds=ref(cfg?.thirds?.join(' ')||'')
const selected=ref({front:props.locks.front.slice(),back:props.locks.back.slice()})
watch(()=>props.locks,locks=>{
  selected.value={front:[...locks.front],back:[...locks.back]}
  for(const z of zones) excluded.value[z]=excluded.value[z].filter(n=>!locks[z].includes(n))
},{deep:true})
const rule=computed(()=>games[props.game])
const entry=ref('')
const msg=ref('')
const key='lottery-strategy-'+props.game
const saved=ref<{name:string,plan:Setup}[]>([])
try {const data=JSON.parse(localStorage.getItem(key)||'[]');if(Array.isArray(data))saved.value=data.filter(d=>d?.plan?.strategy && Object.hasOwn(methods,d.plan.strategy.method))} catch {msg.value='无法读取本机策略'}
function setFilters(s?:Strategy){
  filters.value={}
  if(s) for(const name of Object.keys(fields) as Filter[]) if(s[name]!=null) filters.value[name]=s[name]
}
setFilters(cfg)
function select(z:'front'|'back',n:number){
  const yes=selected.value[z],no=excluded.value[z]
  if(yes.includes(n)){yes.splice(yes.indexOf(n),1);no.push(n)}
  else if(no.includes(n)) no.splice(no.indexOf(n),1)
  else yes.push(n)
}
function assemble():Setup|null{
  msg.value=''
  const s:Strategy={method:method.value,window:props.window,weights:[...weights.value],
    exclude_front:excluded.value.front.slice(),exclude_back:excluded.value.back.slice()}
  if(!props.window){s.start=props.start||undefined;s.end=props.end||undefined}
  for (const k of Object.keys(fields) as Filter[]){
    if((k==='cold'||k==='hot') && method.value!=='mix')continue
    const num=filters.value[k]
    if(num!=null && num!=='') s[k]=Number(num)
  }
  if(thirds.value.trim()){
    if(!/^\d{1,2}[\s,:，]+\d{1,2}[\s,:，]+\d{1,2}$/.test(thirds.value.trim())){
      msg.value='分区需输入三个数，例如 2 2 1';return null
    }
    s.thirds=thirds.value.trim().split(/[\s,:，]+/).map(Number)
  }
  return {strategy:s,front:selected.value.front.slice(),back:selected.value.back.slice()}
}
function persist(){
  try{localStorage.setItem(key,JSON.stringify(saved.value));msg.value='已更新本机策略'}
  catch{msg.value='浏览器不允许保存，请检查存储权限'}
}
function save(){
  const setup=assemble(),name=entry.value.trim()
  if(!name||!setup)return
  saved.value=[{name,plan:setup},...saved.value.filter(d=>d.name!==name)]
  persist()
}
function load(index:number){
  const item=saved.value[index]
  const plan=item.plan,s=plan.strategy
  method.value=s.method
  weights.value=[...s.weights]
  setFilters(s)
  thirds.value=s.thirds?.join(' ')||''
  excluded.value={front:s.exclude_front.slice(),back:s.exclude_back.slice()}
  selected.value={front:plan.front.slice(),back:plan.back.slice()}
  entry.value=item.name
  emit('range',s)
  msg.value='已载入 '+item.name
}
function reset(){
  selected.value={front:[],back:[]}
  excluded.value={front:[],back:[]}
  thirds.value=''
  filters.value={}
  msg.value=''
}
function apply(){
  const plan=assemble()
  if(plan) emit('apply',plan)
}
</script>
<template>
  <form class="labGrid" @submit.prevent="apply">
    <section class="paper pane">
      <h2><SlidersHorizontal/>选号偏好</h2>
      <div class="methodGrid">
        <button type="button" v-for="(m,id) in methods" :key="id" :aria-pressed="method===id" @click="method=id">{{m[0]}}</button>
      </div>
      <p class="explain">{{ methods[method][1] }}</p>
      <div v-if="method==='custom'" class="weights">
        <label v-for="(name,i) in ['热号','冷号','遗漏','趋势','随机']" :key="i">{{name}}
          <input type="range" min="0" max="100" v-model.number="weights[i]"><b>{{weights[i]}}</b>
        </label>
      </div>
      <h3 class="sectionSpace">我的策略</h3>
      <div class="saveLine">
        <input v-model="entry" maxlength="24" placeholder="策略名称 · 同名覆盖" aria-label="策略名称">
        <button type="button" :disabled="!entry.trim()" @click="save"><Bookmark/>保存</button>
      </div>
      <div v-for="(s,i) in saved" :key="s.name" class="strategyRow">
        <button type="button" @click="load(i)">{{s.name}} · {{methods[s.plan.strategy.method][0]}}</button>
        <button type="button" :aria-label="'删除'+s.name" @click="saved.splice(i,1);persist()"><Trash2/></button>
      </div>
      <p class="fine">按彩种存入本浏览器，包含区间、权重、条件和指定号码。</p>
    </section>
    <section class="paper pane">
      <div class="between"><h2>选号条件</h2><button type="button" class="asLink" @click="reset">清除条件</button></div>
      <p class="fine">留空表示不限。条件按每行{{rule.names[0]}}号码池计算，不更改固定单式。小号为 01–{{Math.floor(rule.max[0]/2)}}，重号与样本末期比较。三区分别为 {{game==='dlt'?'01–12、13–24、25–35':'01–11、12–22、23–33'}}。</p>
      <div class="filterGrid">
        <template v-for="(name,k) in fields" :key="k">
          <label v-if="method==='mix'||(k!=='hot'&&k!=='cold')">{{name}}
            <input type="number" min="0" :max="k.includes('sum')?630:35" v-model.number="filters[k]" placeholder="不限">
          </label>
        </template>
        <label class="division">三区球数<input v-model="thirds" :placeholder="game==='dlt'?'例 2 2 1':'例 2 2 2'"></label>
      </div>
      <p class="fine">点号码切换　<b class="asLink">必选</b> → <b class="danger">排除</b> → 不限</p>
      <div v-for="(z,i) in zones" :key="z" class="pickGroup">
        <h3>{{rule.names[i]}} · 必选 {{selected[z].length}}　排除 {{excluded[z].length}}</h3>
        <div class="pickGrid"><button type="button" v-for="n in rule.max[i]" :key="n"
          :aria-label="rule.names[i]+pad(n)" :class="{yes:selected[z].includes(n),no:excluded[z].includes(n)}"
          @click="select(z,n)">{{pad(n)}}<Check v-if="selected[z].includes(n)"/></button></div>
      </div>
      <p v-if="msg" role="status">{{msg}}</p>
      <button class="primary w-full" :disabled="loading"><Sparkles/>应用策略并选号</button>
      <p class="fine">沿用当前票面规格。限定过多时可能无法组成足够的号码。</p>
    </section>
  </form>
</template>
