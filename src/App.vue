<script setup lang="ts">
import { computed, defineAsyncComponent, nextTick, onMounted, ref, shallowRef } from 'vue'
import { gsap } from 'gsap'
import { CalendarDays, Check, ChevronDown, ChevronLeft, CircleHelp, Clover, Copy, Heart, LockKeyhole,
  RefreshCw, Sparkles, Trash2, X, Palette, CalendarHeart, Pin, ImageDown, Download, ChartNoAxesCombined } from 'lucide-vue-next'
import { games, modes, pad, zones, format, initialPlan, isMulti, signs, themes } from './model'
import { TicketCheck, ChartSpline } from 'lucide-vue-next'
import { useTracking } from './review'
import './review.css'
import type { Game, Mode, Zone, Ticket, Query, Result, Favorite, Plan, Theme } from './model'
import { makePoster } from './poster'
import PlanControls from './PlanControls.vue'
import LuckyCalendar from './LuckyCalendar.vue'
import FixedEditor from './FixedEditor.vue'
import { methods, type Setup } from './stats'

const DataCenter=defineAsyncComponent(()=>import('./DataCenter.vue'))
const CheckCenter=defineAsyncComponent(()=>import('./CheckCenter.vue'))
const Backtest=defineAsyncComponent(()=>import('./Backtest.vue'))
const drafts=ref({dlt:'',ssq:''})
const selected=ref<Favorite>()
const center=ref('')
const historyGame=ref<Game>()
function openData(tab:string,g?:Game){
  if(center.value && !['手动对奖','对奖中心','策略回测'].includes(center.value))refresh()
  historyGame.value=g
  center.value=tab
  window.scrollTo(0,0)
}
function useStrategy(gameKey:Game,setup:Setup){
  const current=gameKey===query.value.lottery
  configure({...cleared,...setup,lottery:gameKey,algorithm:'stats',plan:current?plan.value:
    {...initialPlan(gameKey),singles:plan.value.singles,multiples:plan.value.multiples}})
}

const today = () => new Intl.DateTimeFormat('sv-SE', { timeZone: 'Asia/Shanghai' }).format(new Date())
const query = ref<Query>({ lottery: 'dlt', algorithm: 'daily', plan: initialPlan('dlt'), date: today(),
  round: 1, front: [], back: [], keep_date: false })
const game = computed(() => games[query.value.lottery])
const analysisQuery=computed(()=>historyGame.value && historyGame.value!==query.value.lottery
  ? {...query.value,lottery:historyGame.value,front:[],back:[],strategy:undefined} : query.value)
const result = shallowRef<Result>()
const loading = ref(false)
const error = ref('')
const history: { query: Query, result: Result }[] = []
const canBack = ref(false)
const ticketArea = ref<HTMLElement>()
const dateInput = ref<HTMLInputElement>()
const modal = ref<HTMLDialogElement>()
const panels = { birthday:'生日密码', wish:'心愿选号', pair:'缘分选号', zodiac:'星座幸运',
  saved:'我的收藏', help:'玩法说明', theme:'切换主题', calendar:'幸运日历', fixed:'固定单式', poster:'分享海报' }
const panel = ref<keyof typeof panels>('help')
const draft = ref('')
const partner = ref('')
const poster = ref('')
const theme = ref<Theme>('sunshine')
const plan = computed(()=>query.value.plan)
const count = computed(()=>plan.value.singles+plan.value.multiples)
const capacity = computed(()=>plan.value.singles ? game.value.size : plan.value.sizes)
function setTheme(key:Theme,save=true){
  theme.value=key
  document.documentElement.dataset.theme=key
  if(save) {
    try {localStorage.setItem('seven-theme',key)} catch {toast('本次主题仅在当前页面生效')}
  }
}
try {
  const stored=localStorage.getItem('seven-theme')
  if(stored && Object.hasOwn(themes,stored)) setTheme(stored as Theme,false)
} catch {}
const notice = ref('')
const saved = ref<Favorite[]>([])
let toastTimer: ReturnType<typeof setTimeout>
function toast(text: string) {
  clearTimeout(toastTimer)
  notice.value = text
  toastTimer = setTimeout(() => notice.value = '', text.length>18?4500:2200)
}
const {read,wins,notice:trackingNotice,refresh,latest}=useTracking(saved,today)
try { read() } catch { toast('无法读取本机收藏，请检查浏览器存储设置') }
function review(f?:Favorite,manual=false){
  modal.value?.close()
  selected.value=f
  if(manual && result.value) drafts.value[query.value.lottery]=result.value.tickets.map(format).join('\n')
  openData(manual?'手动对奖':'对奖中心')
}

const dateLabel = computed(() => new Intl.DateTimeFormat('zh-CN', {
  year: 'numeric', month: 'long', day: 'numeric', weekday: 'short', timeZone: 'UTC'
}).format(new Date(query.value.date)))
const locks = computed(() => query.value.front.length + query.value.back.length)
const full = computed(() => locks.value + (query.value.keep_date ? 2 : 0) === capacity.value[0]+capacity.value[1])
const isAnchor = (z: Zone, n: number) => query.value.keep_date && n === Number(query.value.date.split('-')[z === 'front' ? 2 : 1])
const locked = (z: Zone, n: number) => isAnchor(z, n) || query.value[z].includes(n)
function toggleLock(z: Zone, n: number) {
  if (isAnchor(z, n)) return toast('关闭「保留月日」即可解锁日期号码')
  const list = query.value[z]
  if (list.includes(n)) list.splice(list.indexOf(n), 1)
  else if (list.length + Number(query.value.keep_date) >= capacity.value[zones.indexOf(z)]) toast('本区已锁满，先解锁一个号码吧')
  else if(count.value>1 && locks.value + (query.value.keep_date?2:0)+1===capacity.value[0]+capacity.value[1]) toast('请留出一个号码用于批量生成')
  else list.push(n)
}
function clearLocks() {
  query.value.front = []
  query.value.back = []
}
function resetSeries() {
  history.length = 0
  canBack.value = false
  query.value.round = 1
}
async function animate() {
  await nextTick()
  if (!ticketArea.value || matchMedia('(prefers-reduced-motion: reduce)').matches) return
  const balls = ticketArea.value.querySelectorAll('.rowOfBalls:not(.pinned) .ball:not(.locked)')
  if (balls.length) gsap.fromTo(balls, { y: -13, rotation: -95, scale: 0.72, opacity: 0.25 },
    { y: 0, rotation: 0, scale: 1, opacity: 1, stagger: { amount: 0.24 }, duration: 0.48,
      ease: 'back.out(1.8)', overwrite: true, clearProps: 'transform,opacity' })
}
async function draw(advance = false, next?: Query) {
  if (loading.value) return
  const q = next || query.value
  const prev = result.value
  const request = { ...q, round: q.round + Number(advance) }
  loading.value = true
  error.value = ''
  try {
    const response = await fetch('/api/v1/generate', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(request), signal: AbortSignal.timeout(10000)
    })
    if (!response.ok) {
      const body = await response.json().catch(() => ({}))
      throw Error(body.detail || '服务暂时不可用，请稍后重试')
    }
    const data: Result = await response.json()
    if (advance && prev) {
      history.push({ query: { ...q, front: [...q.front], back: [...q.back] }, result: prev })
      if (history.length > 30) history.shift()
      canBack.value = true
    }
    if(next) {
      query.value=next
      resetSeries()
    }
    query.value.round = request.round
    result.value = data
    if(next?.algorithm==='stats' && center.value) openData('')
    animate()
  } catch (e) {
    const reason = e instanceof Error && e.constructor === Error ? e.message : '暂时无法连接选号服务，请重试'
    if (prev || center.value) {
      toast(reason)
      if(dateInput.value) dateInput.value.value=query.value.date
    }
    else error.value = reason
  } finally { loading.value = false }
}
function previous() {
  const item = history.pop()
  if (!item) return
  query.value = item.query
  result.value = item.result
  canBack.value = history.length > 0
  animate()
}
function configure(changes: Partial<Query>, unlock = false) {
  if (loading.value) return
  const next = {...query.value,...changes,round:1}
  if (unlock) {next.front=[];next.back=[]}
  const p = next.plan
  const cap=p.singles ? games[next.lottery].size : p.sizes
  const sizes=zones.map(z=>next[z].length+Number(next.keep_date))
  if(sizes.some((n,i)=>n>cap[i]) || (p.singles+p.multiples>1 && sizes.every((n,i)=>n===cap[i]))) {
    return toast('当前锁号过多，请先解锁后再调整')
  }
  draw(false,next)
}
function applyPlan(p:Plan){
  if(p.fixed.length>p.singles) return toast('请先减少固定单式')
  configure({plan:p})
}
const pinned=(ticket:Ticket)=>plan.value.fixed.some(t=>format(t)===format(ticket))
function pin(ticket:Ticket){
  const p=plan.value
  p.fixed=pinned(ticket)?p.fixed.filter(t=>format(t)!==format(ticket)):[...p.fixed,ticket]
  history.length=0
  canBack.value=false
  toast(pinned(ticket)?'已固定这注单式，换批时保留':'已取消固定')
}
function saveFixed(fixed:Ticket[]){
  modal.value?.close()
  applyPlan({...plan.value,fixed})
}
function addMultiple(){
  if(!result.value) return
  configure({plan:{...plan.value,multiples:1,fixed:result.value.tickets}}, true)
}
function calendarDay(date:string) {
  modal.value?.close()
  if(center.value) openData('')
  configure({date},query.value.keep_date)
}
function changeDate() {
  const field = dateInput.value!
  if (!field.validity.valid) {
    field.value = query.value.date
    return toast('请选择 1900 至 2100 年间的日期')
  }
  configure({ date: field.value }, query.value.keep_date)
}
function selectGame(lottery: Game) {
  if (query.value.lottery !== lottery) configure({ lottery,
    ...(query.value.strategy?{algorithm:'daily' as const,strategy:undefined}:{}),
    plan:{...initialPlan(lottery),singles:plan.value.singles,multiples:plan.value.multiples} }, true)
}
async function openPanel(type: typeof panel.value) {
  if(type==='poster' && result.value){
    try {poster.value=await makePoster(query.value,result.value,theme.value)}
    catch {return toast('海报生成失败，请重试')}
  }
  panel.value = type
  const q=query.value
  draft.value = ({birthday:q.birthday,wish:q.wish,pair:q.names?.[0],zodiac:q.zodiac} as Record<string,string|undefined>)[type] || ''
  partner.value=q.names?.[1]||''
  nextTick(() => modal.value?.showModal())
}
const cleared = { wish:undefined, birthday:undefined, zodiac:undefined, names:undefined, keep_date:false,strategy:undefined }
function selectMode(algorithm: Mode) {
  if(algorithm==='stats')return openData('策略实验室')
  if (algorithm === 'birthday' || algorithm === 'wish' || algorithm==='pair' || algorithm==='zodiac') return openPanel(algorithm)
  if (algorithm !== query.value.algorithm) configure({ ...cleared,algorithm })
}
function submitPersonal() {
  if (!draft.value.trim()) return
  const algorithm=panel.value as Mode
  const value=draft.value.trim()
  configure({...cleared,algorithm,...(algorithm==='pair'?{names:[value,partner.value.trim()]}:{[algorithm]:value})})
  modal.value?.close()
  draft.value = ''
}
function toggleDate() {
  const keep_date = !query.value.keep_date
  const q = query.value
  const fixed = zones.map((z, i) => q[z].filter(n => n !== Number(q.date.split('-')[2 - i])))
  configure({ keep_date, front: fixed[0], back: fixed[1] })
}
function matchSaved(lottery: Game, ticket: Ticket) {
  return saved.value.findIndex(f => f.lottery === lottery && format(f.ticket) === format(ticket))
}
function toggleSaved(ticket: Ticket, lottery: Game = query.value.lottery) {
  const idx = matchSaved(lottery, ticket)
  const list = saved.value.slice()
  if (idx >= 0) list.splice(idx, 1)
    else list.unshift({ lottery, ticket, date: query.value.date, savedOn:today() })
  try {
    localStorage.setItem('seven-v1', JSON.stringify(list))
    saved.value = list
    toast(idx >= 0 ? '已取消收藏' : '已加入我的收藏')
  } catch { toast('浏览器存储不可用，收藏未更新') }
}
async function copy(tickets: Ticket[]) {
  const text = tickets.map(format).join('\n')
  try { await navigator.clipboard.writeText(text) }
  catch {
    const field = document.createElement('textarea')
    field.value = text
    field.style.position = 'fixed'
    field.style.opacity = '0'
    const parent = modal.value?.open ? modal.value : document.body
    parent.append(field)
    field.select()
    try {
      if (!document.execCommand('copy')) throw Error()
    } catch { return toast('复制失败，请允许访问剪贴板') }
    finally { field.remove() }
  }
  toast('已复制 ' + tickets.length + ' 组号码')
}
onMounted(() => draw())
</script>

<template>
  <header class="top">
    <div class="wrap flex items-center justify-between">
      <div class="brand flex items-center"><img src="/sun.svg" alt="">七颗日签</div>
      <nav class="flex items-center">
        <button aria-label="幸运日历" @click="openPanel('calendar')"><CalendarHeart/><span class="navLabel">幸运日历</span></button>
        <button aria-label="切换主题" @click="openPanel('theme')"><Palette/><span class="navLabel">主题</span></button>
        <button aria-label="玩法说明" @click="openPanel('help')"><CircleHelp/><span class="navLabel">玩法说明</span></button>
        <button aria-label="我的收藏" @click="openPanel('saved')"><Heart/>我的收藏<span v-if="saved.length">{{ saved.length }}</span></button>
      </nav>
    </div>
  </header>
  <main class="wrap">
    <div class="sections">
      <button :aria-pressed="!center" @click="openData('')"><Clover/>幸运选号</button>
      <button :aria-pressed="!!center && !['手动对奖','对奖中心','策略回测'].includes(center)" @click="openData('冷热分析')"><ChartNoAxesCombined/>数据分析</button>
      <button aria-label="对奖中心" :aria-pressed="['手动对奖','对奖中心'].includes(center)" @click="review()"><TicketCheck/>对奖中心<b v-if="wins" :title="'最新一期命中 '+wins+' 组收藏'">{{wins}}</b></button>
      <button :aria-pressed="center==='策略回测'" @click="openData('策略回测')"><ChartSpline/>策略回测</button>
    </div>
    <CheckCenter v-if="['对奖中心','手动对奖'].includes(center)" :key="center+(selected?format(selected.ticket):'')"
      :initial="selected?.lottery || query.lottery" :saved="saved" :selected="selected" :manual="center==='手动对奖'"
      :drafts="drafts" :latest="latest" @refresh="refresh" @sync="openData('历史开奖',$event)" @home="openData('')"/>
    <Backtest v-else-if="center==='策略回测'" :initial="query.lottery" @sync="openData('历史开奖',$event)"/>
    <DataCenter v-else-if="center" :initial="center" :loading="loading" :query="analysisQuery" @close="openData('')" @apply="useStrategy"/>
    <template v-else>
    <section class="hero">
      <div class="intro">
        <h1>今天也有<span>好彩头</span><i>!</i></h1>
        <div class="dayline flex items-center flex-wrap">
          <label class="date"><CalendarDays/>{{ dateLabel }}<ChevronDown/>
            <input ref="dateInput" type="date" aria-label="选号日期" :value="query.date" min="1900-01-01" max="2100-12-31"
              required :disabled="loading" @change="changeDate" @click="dateInput?.showPicker?.()">
          </label>
          <span v-if="result">{{ result.calendar.lunar }} {{ result.calendar.term }}</span>
          <button v-if="query.date !== today()" :disabled="loading" @click="configure({date: today()}, query.keep_date)">回到今天</button>
        </div>
      </div>
      <img class="mascot" src="/lucky.svg" alt="">
    </section>

    <div class="layout grid items-start">
      <fieldset class="choices paper" :disabled="loading">
        <div class="games flex" role="group" aria-label="彩种">
          <button v-for="(g,key) in games" :key="key" :aria-pressed="query.lottery === key" @click="selectGame(key)">{{ g.title }}</button>
        </div>
        <PlanControls :game="query.lottery" :plan="plan" @change="applyPlan" @manual="openPanel('fixed')"/>
        <h2>选号方式</h2>
        <div class="ways grid">
          <button v-for="(m,key) in modes" :key="key" :class="key" :aria-pressed="query.algorithm === key" @click="selectMode(key)">
            <component :is="m.icon" class="wayIcon"/>{{ m.title }}
          </button>
        </div>
      </fieldset>

      <div class="right grid">
        <section class="paper ticket" :aria-busy="loading">
          <div class="ticketHead flex items-center">
            <h2 class="flex items-center"><Clover/>幸运号码</h2>
            <span class="tag">{{ game.title }} · {{ modes[query.algorithm].title }}</span>
            <span class="serial ml-auto">NO. {{ String(query.round).padStart(3, '0') }}</span>
            <button v-if="result" aria-label="分享海报" class="share" @click="openPanel('poster')"><ImageDown/><span>海报</span></button>
          </div>
          <div v-if="error" class="empty" role="alert">{{ error }}<button @click="draw()">重新尝试</button></div>
          <template v-else-if="result">
            <button v-if="result.sample && query.strategy" class="elementsInfo" @click="openData('策略实验室')">
              {{methods[query.strategy.method][0]}} · {{result.sample.count}} 期样本 · 截至 {{result.sample.issue}} 期　编辑策略
            </button>
            <div v-if="query.algorithm === 'elements'" class="elementsInfo">{{ result.calendar.ganzhi }}日 · 五行{{ result.calendar.elements }} · {{ result.calendar.trigram }}卦</div>
            <div v-if="query.algorithm==='moon'" class="elementsInfo">{{result.calendar.lunar}} · 月相「{{result.calendar.phase}}」</div>
            <div v-if="query.algorithm==='zodiac'" class="elementsInfo">{{query.zodiac}} · {{query.date}}</div>
            <div ref="ticketArea" class="numbers" :class="{batch:count>1, expanded:plan.multiples}" aria-live="polite">
              <div v-for="(ticket,t) in result.tickets" :key="t" class="rowOfBalls flex items-center" :class="{multi:isMulti(ticket),pinned:pinned(ticket)}">
                <div v-if="plan.multiples" class="rowType">{{ isMulti(ticket)?'复式 '+plan.sizes.join('+')+' · '+result.units+' 注':(pinned(ticket)?'已固定':'单式 '+pad(t+1)) }}</div>
                <div class="rack flex">
                  <div v-for="(z,i) in zones" :key="z" class="zone" :class="z" :style="{ '--size': ticket[z].length }">
                    <small v-if="isMulti(ticket)">{{game.names[i]}}</small>
                    <div class="balls flex">
                      <button v-for="n in ticket[z]" :key="n" class="ball" :class="{locked:!pinned(ticket)&&locked(z,n)}"
                        :aria-label="game.names[i]+pad(n)" :aria-pressed="!pinned(ticket)&&locked(z,n)" :disabled="loading||pinned(ticket)" @click="toggleLock(z,n)">
                        {{ pad(n) }}<span v-if="!pinned(ticket)&&locked(z,n)"><LockKeyhole/></span>
                      </button>
                    </div>
                    <div v-if="t === 0 && !plan.multiples" class="zoneLabel">{{ game.names[i] }}</div>
                  </div>
                </div>
                <div v-if="count > 1" class="rowActions flex">
                  <button v-if="plan.multiples && !isMulti(ticket)" :aria-label="(pinned(ticket)?'取消固定':'固定')+'第'+(t+1)+'注'" :aria-pressed="pinned(ticket)" :disabled="loading" @click="pin(ticket)"><Pin/></button>
                  <button :aria-label="'复制第'+(t+1)+'注'" @click="copy([ticket])"><Copy/></button>
                  <button :aria-label="'收藏第'+(t+1)+'注'" :aria-pressed="matchSaved(query.lottery,ticket)>=0" @click="toggleSaved(ticket)"><Heart/></button>
                </div>
              </div>
            </div>
            <div class="hint flex items-center justify-center flex-wrap">
              <span><LockKeyhole/>{{ locks ? '已手动锁定 '+locks+' 个' : (plan.multiples && plan.singles ? '点击图钉固定单式，点击球锁号' : '点击号码可锁定') }}</span>
              <button v-if="locks" class="unlock" @click="clearLocks" :disabled="loading">{{ query.keep_date ? '清除手动锁号' : '全部解锁' }}</button>
              <button v-if="query.algorithm==='daily'" role="switch" :aria-checked="query.keep_date" :disabled="loading" @click="toggleDate">
                <i></i>保留月日</button>
            </div>
            <div class="perforation"></div>
            <div class="summary">
              <span>{{plan.singles ? plan.singles+' 注单式' : ''}}{{plan.multiples && plan.singles ? ' + ' : ''}}{{plan.multiples ? plan.multiples+' 组复式' : ''}}</span>
              <button v-if="!plan.multiples" :disabled="loading" @click="addMultiple"><Pin/>固定并加复式</button>
              <button :disabled="loading" @click="review(undefined,true)"><TicketCheck/>用这组对奖</button>
              <strong>共 {{result.bets}} 注　{{result.amount}} 元</strong>
            </div>
            <div class="actions flex">
              <button v-if="canBack" class="backBtn" aria-label="上一组" title="上一组" @click="previous" :disabled="loading"><ChevronLeft/></button>
              <button @click="copy(result.tickets)"><Copy/>{{ count > 1 ? '复制全部' : '复制' }}</button>
              <button v-if="count===1" :aria-pressed="matchSaved(query.lottery,result.tickets[0])>=0" @click="toggleSaved(result.tickets[0])">
                <Heart/>{{matchSaved(query.lottery,result.tickets[0])>=0 ? '已收藏' : '收藏'}}
              </button>
              <button class="primary" :disabled="loading || full" @click="draw(true)">
                <RefreshCw :class="{'animate-spin':loading}"/>{{ loading ? '选号中' : (count===1 ? '换一组' : '换一批') }}
              </button>
            </div>
          </template>
          <div v-else class="empty" role="status"><RefreshCw class="animate-spin"/>正在抽取幸运号码…</div>
        </section>
        <aside v-if="result" class="fortune flex items-center">
          <img src="/letter.svg" alt="">
          <div>
            <h2>{{ query.date===today() ? '今日签文' : '当日签文' }}<span>·</span>{{ result.fortune.title }}</h2>
            <p>{{ result.fortune.text }}</p>
            <div class="extras flex items-center flex-wrap">
              <span>幸运数字 <b>{{ pad(result.fortune.number) }}</b></span>
              <span>幸运色 <i :style="{background:result.fortune.hex}"></i>{{ result.fortune.color }}</span>
              <span>宜 <b>{{ result.fortune.activity }}</b></span>
            </div>
          </div>
          <Sparkles class="accent"/>
        </aside>
      </div>
    </div>
    </template>
    <footer>仅供娱乐，选号方式不会提高中奖概率。请理性购彩，未成年人请勿购彩。</footer>
  </main>

  <dialog ref="modal" aria-labelledby="panel-title" @click.self="modal?.close()" @close="draft='';partner='';poster='';panel='help'">
    <div class="panel">
      <div class="panelHead flex items-center justify-between">
        <h2 id="panel-title">{{panels[panel]}}</h2>
        <button aria-label="关闭" @click="modal?.close()"><X/></button>
      </div>
      <LuckyCalendar v-if="panel==='calendar'" :date="query.date" @select="calendarDay"/>
      <FixedEditor v-else-if="panel==='fixed'" :game="query.lottery" :fixed="plan.fixed" :limit="plan.singles" @save="saveFixed"/>
      <section v-else-if="panel==='theme'" class="themes">
        <button v-for="(v,key) in themes" :key="key" :style="{background:v[2],color:v[1]}" :aria-pressed="key===theme" @click="setTheme(key)">
          <Palette/>{{v[0]}}<Check v-if="key===theme" class="ml-auto"/>
        </button>
      </section>
      <section v-else-if="panel==='poster'" class="poster">
        <a class="primary" :href="poster" :download="'七颗日签-'+game.title+'-'+query.date+'.png'"><Download/>保存 PNG 海报</a>
        <img :src="poster" alt="本批号码分享海报">
      </section>
      <section v-else-if="panel==='help'" class="help">
        <p>大乐透从 01–35 选 5 个前区号码，从 01–12 选 2 个后区号码。双色球从 01–33 选 6 个红球，从 01–16 选 1 个蓝球。</p>
        <p>复式至少一个区多选一个球。注数为两区组合数相乘，金额按每注 2 元计算，不含追加或倍投。选择「随缘机选」每次随机抽号，「随机规格」会改变复式球数。</p>
        <p>混合模式中可通过「固定单式」手动录入，或点图钉保留整行。固定的单式不参与锁号。切换彩种或退出混合模式会清除固定行。</p>
        <p v-for="m in modes" :key="m.title"><b>{{m.title}}</b>{{ m.desc }}</p>
        <p>点击首页日期可选纪念日。除随缘机选与数据选号外，同一天使用相同设置与组号可以重现结果。每日签文按北京时间更新。</p>
        <p>点击球可锁定或解锁，换组时每注都会保留锁号。切换彩种会清空锁号。收藏仅保存在当前浏览器。</p>
      </section>
      <section v-else-if="panel==='saved'">
        <p v-if="!saved.length" class="empty"><Heart/>还没有收藏，点击爱心留住喜欢的号码吧。</p>
        <template v-else>
          <p class="muted">仅保存在当前浏览器 · 共 {{ saved.length }} 组</p>
          <div v-for="(item,i) in saved" :key="item.lottery+format(item.ticket)" class="savedRow flex items-center">
            <div class="mr-auto"><small>{{ games[item.lottery].title }} · {{isMulti(item.ticket)?'复式':'单式'}} · {{ item.date }}</small>
              <p>{{item.ticket.front.map(pad).join(' ')}} <span> + {{item.ticket.back.map(pad).join(' ')}}</span></p>
                <button class="reviewLink" :aria-label="'对奖记录'+(i+1)" @click="review(item)">{{trackingNotice(item)}} ›</button>
            </div>
            <button :aria-label="'复制收藏'+(i+1)" @click="copy([item.ticket])"><Copy/></button>
            <button :aria-label="'移除收藏'+(i+1)" @click="toggleSaved(item.ticket,item.lottery)"><Trash2/></button>
          </div>
        </template>
      </section>
      <form v-else @submit.prevent="submitPersonal">
        <label v-if="panel==='birthday'">你的生日<input required type="date" v-model="draft" min="1900-01-01" :max="today()"></label>
        <label v-else-if="panel==='zodiac'">选择星座<select v-model="draft" required>
          <option value="" disabled>请选择</option><option v-for="name in signs" :key="name">{{name}}</option>
        </select></label>
        <template v-else-if="panel==='pair'">
          <label>你的昵称<input required v-model="draft" maxlength="30"></label>
          <label>对方的昵称<input required v-model="partner" maxlength="30"></label>
        </template>
        <label v-else>写下你的心愿<textarea required v-model="draft" maxlength="80" placeholder="比如，去看一次海上日出" rows="3"></textarea></label>
        <p class="muted">仅用于本次选号，服务器不保存输入内容。</p>
        <button class="primary w-full" :disabled="!draft.trim() || (panel==='pair' && !partner.trim()) || loading">生成幸运号码</button>
      </form>
    </div>
    <div v-if="notice" role="status" class="toast">{{ notice }}</div>
  </dialog>
  <div v-if="notice && !modal?.open" role="status" class="toast">{{ notice }}</div>
</template>
