import { CakeSlice, Dices, Orbit, Sparkles, Sun, Moon, Stars, HeartHandshake, Waypoints, ChartNoAxesCombined } from 'lucide-vue-next'
import type { Strategy } from './stats'

export const games = {
  dlt: { title: '大乐透', names: ['前区', '后区'], size: [5, 2], max: [35, 12] },
  ssq: { title: '双色球', names: ['红球', '蓝球'], size: [6, 1], max: [33, 16] },
}
export const modes = {
  daily: { title: '今日运势', icon: Sun, desc: '按日期和星期抽取，可把日、月分别保留在两个区。' },
  birthday: { title: '生日密码', icon: CakeSlice, desc: '用生日、所选日期与当时的周岁数生成专属号码。' },
  elements: { title: '五行八卦', icon: Orbit, desc: '把农历年月日之和映射到八卦，再结合日柱干支和五行选号。' },
  wish: { title: '心愿选号', icon: Sparkles, desc: '把一句心愿和所选日期转换成稳定的数字种子。' },
  moon: { title: '月相选号', icon: Moon, desc: '根据农历日序和传统月相名称选号，月相仅作日历参考。' },
  zodiac: { title: '星座幸运', icon: Stars, desc: '用所选星座的序号和日期生成号码。' },
  pair: { title: '缘分选号', icon: HeartHandshake, desc: '输入两个昵称，交换先后次序会得到相同结果。' },
  chaos: { title: '混沌选号', icon: Waypoints, desc: '用日期和组号选取初值，经过 64 次 Logistic 映射生成种子。' },
  random: { title: '随缘机选', icon: Dices, desc: '使用系统随机源，每次点击都重新抽取。' },
  stats: { title:'数据选号',icon:ChartNoAxesCombined,desc:'在策略实验室设置历史窗口、统计偏好和指定号码。数据选号每次重新抽取，按历史样本计算，不使用票面日期。' },
}
export type Game = keyof typeof games
export type Mode = keyof typeof modes
export const zones = ['front', 'back'] as const
export type Zone = typeof zones[number]
export type Ticket = Record<Zone, number[]>
export interface Plan {
  singles: number
  multiples: number
  sizes: number[]
  fixed: Ticket[]
}
export const isMulti = (t: Ticket) => t.front.length + t.back.length > 7
export const initialPlan = (g: Game): Plan => ({
  singles:1, multiples:0, sizes:[games[g].size[0]+1, games[g].size[1]], fixed:[]
})
export const signs = '白羊座 金牛座 双子座 巨蟹座 狮子座 处女座 天秤座 天蝎座 射手座 摩羯座 水瓶座 双鱼座'.split(' ')
export const themes = {
  sunshine: ['暖阳绿','#117457','#fff8df'],
  blossom: ['樱花粉','#b03d60','#ffe6ea'],
  ocean: ['海盐蓝','#245d9c','#e1f4ff'],
}
export type Theme = keyof typeof themes

function choose(n:number, k:number) {
  let v = 1
  for (let i=1;i<=k;i++) v = v*(n-i+1)/i
  return v
}
export function units(game:Game, sizes:number[]) {
  return games[game].size.reduce((u,n,i)=>u*choose(sizes[i],n),1)
}
export interface Query extends Ticket {
  strategy?:Strategy
  lottery: Game
  algorithm: Mode
  date: string
  plan: Plan
  round: number
  keep_date: boolean
  birthday?: string
  wish?: string
  names?: string[]
  zodiac?: string
}
export interface Result {
  sample?:{issue:string,count:number}
  date: string
  tickets: Ticket[]
  combinations: number
  bets: number
  amount: number
  units: number
  calendar: { lunar: string, term: string, elements: string, ganzhi: string, trigram: string, phase: string, moon_day:number }
  fortune: { title: string, text: string, activity: string, color: string, hex: string, number: number }
}
export interface Favorite { lottery: Game, date: string, savedOn?:string, ticket: Ticket }
export const pad = (n: number) => String(n).padStart(2, '0')
export const format = (ticket: Ticket) => zones.map(z => ticket[z].map(pad).join(' ')).join(' + ')

export function readFavorites(): Favorite[] {
  const value = JSON.parse(localStorage.getItem('seven-v1') || '[]')
  if (!Array.isArray(value)) throw Error()
  return value.filter(f => {
    if (!f || !Object.hasOwn(games, f.lottery) || typeof f.date !== 'string') return false
    const game = games[f.lottery as Game]
    return zones.every((z, i) => {
      const list = f.ticket?.[z]
      return Array.isArray(list) && list.length >= game.size[i] && list.length <= game.max[i] &&
        new Set(list).size === list.length && list.every(n => Number.isInteger(n) && n >= 1 && n <= game.max[i])
    })
  })
}
