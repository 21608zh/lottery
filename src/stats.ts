import type { Ticket } from './model'
export const methods = {
  hot:['热号选号','按出现次数相对理论值的偏差加权。'],
  cold:['冷号选号','提高样本内较少出现号码的抽取权重。'],
  mix:['冷热搭配','主区按热、温、冷分层，留空则尽量均分；指定热冷数量后剩余取温号。'],
  gap:['遗漏选号','按窗口内距上次出现的期数加权。'],
  ema:['近期趋势','采用 10 期指数移动平均，近期记录占比更大。'],
  balanced:['均衡选号','从候选中偏好奇偶、大小、三区数量和和值较均衡的主区。'],
  link:['关联选号','按同区锁号的历史共现次数加权。未锁号时参考最近一期该区最小号。'],
  shape:['历史形态','抽取历史样本，按比例匹配主区的奇偶、大小、分区与和值。'],
  monte:['蒙特卡洛','每轮模拟 100 个候选，比较均衡度以及历史样本的跨度、连号数。'],
  custom:['综合选号','按相对权重混合五种偏好，系统自动归一化。']
}
export type Method=keyof typeof methods
export type Filter='odd'|'small'|'min_sum'|'max_sum'|'adjacent'|'repeat'|'hot'|'cold'
export type Strategy = {
  method:Method, window:number, start?:string, end?:string, weights:number[],
  exclude_front:number[],exclude_back:number[],thirds?:number[]
} & Partial<Record<Filter,number>>
export type Setup = Ticket & {strategy:Strategy}
export const heat=['极冷','偏冷','温号','偏热','极热']
export const colors=['#3263be','#69abe0','#71b597','#f79c59','#de5246']
export interface Stat {
  n:number, count:number, freq:number, z:number, heat:number, gap:number, max_gap:number,
  mean_gap:number|null, last:string|null, streak:number,longest:number, ema:number
}
export interface RecordRow extends Ticket {
  issue:string, date:string, source:string, shape:Record<string,number|number[]|null>
}
export interface DataSet {
  numbers:Stat[], records:RecordRow[], matrix:number[][], next_counts:number[], next_sample:number,
  expected:number, pair_expected:number, pairs:[number[],number][], triples:[number[],number][]
}
export interface Status {
  count:number,latest:RecordRow|null,first:string,checked:string|null,updated:string|null,note:string,
  busy:boolean,missing:string[],gap_count:number,sources:string[]
}
export async function api<T>(path:string,options?:RequestInit):Promise<T>{
  const r=await fetch('/api/v1/history/'+path,options)
  if(!r.ok) throw Error((await r.json().catch(()=>({}))).detail||'历史数据服务暂不可用')
  return r.json()
}
