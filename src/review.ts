import { computed, onBeforeUnmount, onMounted, shallowRef, watch, type Ref } from 'vue'
import { format, games, readFavorites, units, zones, type Favorite, type Game, type Ticket } from './model'
import { api } from './stats'

export type Issue = {issue:string,date:string}
export type Draw = Ticket & Issue & {source:string}
export type Match = {hits:number[],prizes:Record<string,number>,wins:number,pending:number}
export type Check = {draw:Draw, results:Match[]}
export const sizeOf = (g:Game,t:Ticket)=>units(g,[t.front.length,t.back.length])
export const summary = (m:Match)=>[
  ...Object.entries(m.prizes).map(([name,n])=>name+' × '+n),
  ...(m.pending?['福运奖待核 × '+m.pending]:[])
].join(' · ') || '未中奖'
export const post = <T>(path:string, body:unknown, signal?:AbortSignal)=>api<T>(path,{
  method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body),signal
})
export function parseTickets(game:Game,text:string):Ticket[]{
  const lines=text.split(/\r?\n/)
  const tickets:Ticket[]=[]
  const rule=games[game]
  lines.forEach((line,i)=>{
    if(!line.trim()) return
    const fail=(msg:string)=>{throw Error('第 '+(i+1)+' 行 · '+msg)}
    const parts=line.trim().replace(/＋/g,'+').split('+').map(s=>s.trim().split(/[\s,，、]+/))
    if(parts.length===1 && parts[0].length===7) parts.push(parts[0].splice(rule.size[0]))
    if(parts.length!==2) fail('请用 + 分隔两区，复式号码必须分区')
    const t:Ticket={front:[],back:[]}
    zones.forEach((z,j)=>{
      const nums=parts[j].map(Number)
      if(parts[j].some(v=>!/^\d{1,2}$/.test(v)) || nums.some(n=>n<1 || n>rule.max[j]))
        fail(rule.names[j]+'范围为 01 至 '+rule.max[j])
      if(nums.length<rule.size[j]) fail(rule.names[j]+'至少需要 '+rule.size[j]+' 个号码')
      if(new Set(nums).size!==nums.length) fail(rule.names[j]+'号码重复')
      t[z]=nums.sort((a,b)=>a-b)
    })
    if(sizeOf(game,t)>10000) fail('一组最多 10000 注')
    tickets.push(t)
  })
  if(!tickets.length || tickets.length>100) throw Error('请输入 1 至 100 组号码')
  return tickets
}

export function csv(name:string, rows:(number|string)[][]){
  const encode=(x:number|string)=>{
    const s=String(x)
    return '"'+(/^\s*[=+\-@]/.test(s)?"'":'')+s.replaceAll('"','""')+'"'
  }
  const file=new Blob(['\ufeff',rows.map(row=>row.map(encode).join(',')).join('\r\n')],{type:'text/csv;charset=utf-8'})
  const a=document.createElement('a')
  a.href=URL.createObjectURL(file)
  a.download=name+'.csv'
  a.click()
  setTimeout(()=>URL.revokeObjectURL(a.href),5000)
}

export function useTracking(saved:Ref<Favorite[]>,today:()=>string){
  type Latest={draw:Draw,match:Match}
  const latest=shallowRef<Record<string,Latest>>({})
  const key=(f:Favorite)=>f.lottery+format(f.ticket)
  function read(){
    const list=readFavorites()
    let changed=false
    for(const f of list){
      if(typeof f.savedOn!=='string'|| !/^\d{4}-\d\d-\d\d$/.test(f.savedOn)){
        f.savedOn=today()
        changed=true
      }
    }
    saved.value=list
    if(changed) localStorage.setItem('seven-v1',JSON.stringify(list))
  }
  let version=0
  async function refresh(){
    const id=++version
    const result:Record<string,Latest>={}
    await Promise.all((['dlt','ssq'] as Game[]).map(async game=>{
      const group=saved.value.filter(f=>f.lottery===game)
      for(let i=0;i<group.length;i+=100){
        const batch=group.slice(i,i+100)
        try{
          const [r]=await post<Check[]>(game+'/check',{tickets:batch.map(f=>f.ticket)})
          batch.forEach((f,j)=>{result[key(f)]={draw:r.draw,match:r.results[j]}})
        }catch{break}
      }
    }))
    if(id===version)latest.value=result
  }
  const wins=computed(()=>saved.value.filter(f=>{
    const l=latest.value[key(f)]
    return l?.match.wins && f.savedOn && l.draw.date>f.savedOn
  }).length)
  const notice=(f:Favorite)=>{
    const l=latest.value[key(f)]
    if(!l)return '等待本机开奖数据'
    return (f.savedOn && l.draw.date>f.savedOn?'自动对奖':'历史模拟')+' · '+l.draw.issue+' 期 · '+l.match.hits.join('+')+' · '+summary(l.match)
  }
  const storage=(e:StorageEvent)=>{
    if(e.key===null||e.key==='seven-v1')try{read()}catch{saved.value=[]}
  }
  watch(saved,refresh)
  let timer:number
  onMounted(()=>{
    window.addEventListener('storage',storage)
    window.addEventListener('focus',refresh)
    timer=window.setInterval(()=>{if(!document.hidden)refresh()},60000)
  })
  onBeforeUnmount(()=>{
    clearInterval(timer)
    window.removeEventListener('storage',storage)
    window.removeEventListener('focus',refresh)
  })
  return {read,wins,notice,refresh,latest}
}
