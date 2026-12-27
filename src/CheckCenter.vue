<script setup lang="ts">
import { computed, ref, shallowRef, watch, onBeforeUnmount } from 'vue'
import { Download, RefreshCw, TicketCheck } from 'lucide-vue-next'
import { format, games, pad, zones, type Favorite, type Game, type Ticket } from './model'
import { csv, parseTickets, post, sizeOf, summary, type Check, type Draw, type Match } from './review'
import IssuePicker from './IssuePicker.vue'
const props=defineProps<{initial:Game,saved:Favorite[],selected?:Favorite,manual:boolean,
  latest:Record<string,{draw:Draw,match:Match}>,drafts:Record<Game,string>}>()
const emit=defineEmits<{refresh:[],home:[],sync:[game:Game]}>()
const game=ref(props.selected?.lottery || (!props.manual && !props.saved.some(f=>f.lottery===props.initial) && props.saved[0]?.lottery) || props.initial)
const manual=ref(props.manual || !props.saved.length)
const favorites=computed(()=>props.saved.filter(f=>f.lottery===game.value))
const choice=ref(props.selected?format(props.selected.ticket):'')
const current=computed(()=>favorites.value.find(f=>format(f.ticket)===choice.value) || favorites.value[0])
const draft=computed({get:()=>props.drafts[game.value],set:v=>{props.drafts[game.value]=v}})
const issue=ref(''), scope=ref(100), page=ref(0), mode=ref('全部记录'), winOnly=ref(false)
const message=ref(''), busy=ref(false), revision=ref(0)
type Line={draw:Draw,ticket:Ticket,match:Match,kind:string,index:number}
const lines=shallowRef<Line[]>([])
const latestIssue=computed(()=>{
  const f=current.value
  if(!f)return ''
  const l=props.latest[game.value+format(f.ticket)]
  return l?JSON.stringify(l):''
})
let controller:AbortController|undefined
function clear(){
  controller?.abort()
  lines.value=[]
  message.value=''
  busy.value=false
  page.value=0
}
onBeforeUnmount(clear)
async function run(){
  clear()
  const f=current.value
  if(!manual.value && !f)return
  const active=controller=new AbortController()
  busy.value=true
  try{
    const tickets=manual.value?parseTickets(game.value,draft.value):[f.ticket]
    const checks=await post<Check[]>(game.value+'/check',{tickets,issue:issue.value||null,
      window:manual.value?1:scope.value},active.signal)
    if(active.signal.aborted)return
    lines.value=checks.flatMap(({draw,results})=>results.map((match,index)=>({
      draw,ticket:tickets[index],match,index,
      kind:manual.value?'手动对奖':f.savedOn && draw.date>f.savedOn?'自动对奖':'历史模拟'
    })))
  }catch(e){if(!active.signal.aborted)message.value=(e as Error).message}
  finally{if(!active.signal.aborted)busy.value=false}
}
watch(game,()=>{choice.value=''; issue.value=''})
watch([game,manual,choice],()=>{mode.value='全部记录';winOnly.value=false})
watch([mode,winOnly],()=>page.value=0)
watch([manual,game,current,scope,issue,latestIssue,draft],()=>{
  clear()
  if(!manual.value && (!issue.value||issue.value.length=== (game.value==='dlt'?5:7)))run()
},{immediate:true})
const shown=computed(()=>lines.value.filter(l=>(manual.value||mode.value==='全部记录'||l.kind===mode.value)
  && (!winOnly.value||l.match.wins>0)))
const matched=(kind:string)=>lines.value.filter(l=>l.kind===kind && l.match.wins).length
const total=(k:'wins'|'pending')=>lines.value.reduce((n,l)=>n+l.match[k],0)
function download(){
  csv(game.value+'-check-'+shown.value[0].draw.issue,[
    ['彩种','期号','开奖日期','来源','类型','组号','选号','注数','开奖号码','主区命中','副区命中','中奖注数','待核注数','奖级明细'],
    ...shown.value.map(l=>[games[game.value].title,l.draw.issue,l.draw.date,l.draw.source,l.kind,l.index+1,
      format(l.ticket),sizeOf(game.value,l.ticket),format(l.draw),...l.match.hits,l.match.wins,l.match.pending,summary(l.match)])
  ])
}
function refresh(){
  revision.value++
  emit('refresh')
  run()
}
</script>
<template>
<section class="review">
  <div class="rhead">
    <h2><TicketCheck/>对奖中心</h2>
    <div class="games flex"><button v-for="(g,k) in games" :key="k" :aria-pressed="game===k" @click="game=k">{{g.title}}</button></div>
    <button class="rtext" @click="emit('sync',game)">管理开奖数据 ›</button>
  </div>
  <div class="paper rbox">
    <div class="rline">
      <button :aria-pressed="!manual" @click="manual=false">收藏追踪</button>
      <button :aria-pressed="manual" @click="manual=true">手动对奖</button>
    </div>
    <div v-if="!manual && !favorites.length" class="rline">
      还没有收藏{{games[game].title}}号码，收藏后会自动对照后续开奖。
      <button @click="emit('home')">去选号</button>
    </div>
    <form v-else @submit.prevent="refresh">
      <template v-if="manual">
        <p>每行一组，支持单式和复式混合，最多 100 组。用 + 分隔{{games[game].names.join('和')}}，单式可直接填 7 个号码。</p>
        <textarea v-model="draft" rows="4" aria-label="批量号码" maxlength="20000" :placeholder="game==='dlt'?'01 02 03 04 05 + 06 07\n01 02 03 04 05 06 + 07 08':'01 02 03 04 05 06 + 07\n01 02 03 04 05 06 + 07 08'"></textarea>
      </template>
      <template v-else>
        <label>收藏号码<select :value="format(current.ticket)" @change="choice=($event.target as HTMLSelectElement).value">
          <option v-for="f in favorites" :key="format(f.ticket)" :value="format(f.ticket)">{{format(f.ticket)}} · {{sizeOf(game,f.ticket)}} 注</option>
        </select></label>
        <p>从 {{current.savedOn}} 的次日开始自动对奖，按北京时间计算。更早及当日开奖仅作历史模拟。</p>
      </template>
      <div class="rfields">
        <IssuePicker :label="manual?'开奖期号（留空取最新）':'截止期号（留空取最新）'" :game="game" v-model="issue" :revision="revision"/>
        <label v-if="!manual">历史范围<select v-model="scope"><option v-for="v in [1,30,100,300,0]" :key="v" :value="v">{{v?'最近 '+v+' 期':'全部历史'}}</option></select></label>
        <button class="primary" :disabled="busy"><RefreshCw v-if="!manual"/>{{busy?'正在核对…':manual?'开始对奖':'刷新记录'}}</button>
      </div>
    </form>
    <p v-if="message" role="alert">{{message}}</p>
  </div>
  <div v-if="lines.length" class="paper rbox">
    <div class="rline spread">
      <h3>{{manual?'第 '+lines[0].draw.issue+' 期 · '+lines[0].draw.date:'历史命中记录'}}</h3>
      <button @click="download" :disabled="!shown.length"><Download/>导出 CSV</button>
    </div>
    <div v-if="manual" class="rsummary">
      <div>开奖号码 <strong>{{format(lines[0].draw)}}</strong></div>
      <div>{{lines.length}} 组，共 {{lines.reduce((s,l)=>s+sizeOf(game,l.ticket),0)}} 注 · 中奖 <b>{{total('wins')}}</b> 注</div>
    </div>
    <div v-else class="rsummary">
      <div>核对 <b>{{lines.length}}</b> 期</div><div>自动对奖命中 <b>{{matched('自动对奖')}}</b> 期</div>
      <div>历史模拟命中 <b>{{matched('历史模拟')}}</b> 期</div>
    </div>
    <p v-if="total('pending')">有 {{total('pending')}} 注缺少福运奖启用信息，待核注数不计入中奖统计。可尝试完整同步。</p>
    <div class="rline">
      <select aria-label="记录类型" v-if="!manual" v-model="mode"><option>全部记录</option><option>自动对奖</option><option>历史模拟</option></select>
      <label><input type="checkbox" v-model="winOnly"> 只看中奖</label>
      <small>共 {{shown.length}} 条 · 导出包含筛选后的所有页</small>
    </div>
    <p v-if="!shown.length">当前筛选下暂无记录。</p>
    <article v-for="l in shown.slice(page*12,page*12+12)" :key="l.draw.issue+'-'+l.index" class="hitLine">
      <div><b>{{manual?'第 '+(l.index+1)+' 组 · '+sizeOf(game,l.ticket)+' 注':l.draw.issue+' 期'}}</b>
        <small>{{manual?l.draw.source:l.draw.date+' · '+l.kind}}</small></div>
      <div>
        <div class="hitBalls" :aria-label="format(l.ticket)">
          <template v-for="z in zones" :key="z">
            <span v-if="z==='back'">+</span>
            <i v-for="n in l.ticket[z]" :key="n" :class="l.draw[z].includes(n)?z:''">{{pad(n)}}</i>
          </template>
        </div>
        <small v-if="!manual">开奖 {{format(l.draw)}} · {{l.draw.source}}</small>
      </div>
      <div :class="{won:l.match.wins}"><b>命中 {{l.match.hits.join(' + ')}}</b><div>{{summary(l.match)}}</div></div>
    </article>
    <div v-if="shown.length>12" class="rline"><button :disabled="!page" @click="page--">上一页</button>
      {{page+1}} / {{Math.ceil(shown.length/12)}} <button :disabled="(page+1)*12>=shown.length" @click="page++">下一页</button></div>
    <p>高亮表示两区命中的号码，复式按展开后的单式统计。仅核对本机已有期次和基本奖级，未计追加、临时派奖或奖金。请以官方公告及实际票面为准。</p>
  </div>
</section>
</template>
