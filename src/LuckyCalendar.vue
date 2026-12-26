<script setup lang="ts">
import { ref, watch, computed } from 'vue'
import { ChevronLeft, ChevronRight } from 'lucide-vue-next'
import { pad, type Result } from './model'
const props=defineProps<{date:string}>()
const emit=defineEmits<{select:[date:string]}>()
const month=ref(props.date.slice(0,7))
const days=ref<Result['fortune'][]>([])
const selected=ref(+props.date.slice(-2))
const pick=computed(()=>days.value[selected.value-1])
const weekday=computed(()=>(new Date(month.value+'-01').getUTCDay()+6)%7)
const error=ref(false)
function shift(n:number){
  const d=new Date(month.value+'-01')
  d.setUTCMonth(d.getUTCMonth()+n)
  month.value=d.toISOString().slice(0,7)
}
watch(month,async (value,_,cleanup)=>{
  const controller=new AbortController()
  cleanup(()=>controller.abort())
  days.value=[]
  error.value=false
  selected.value=value===props.date.slice(0,7) ? +props.date.slice(-2) : 1
  try {
    const [y,m]=value.split('-')
    const res=await fetch('/api/v1/calendar?year='+y+'&month='+m,{signal:controller.signal})
    if(!res.ok) throw Error()
    days.value=await res.json()
  } catch {
    if(!controller.signal.aborted) error.value=true
  }
},{immediate:true})
</script>
<template>
  <section class="luckyCal">
    <div class="flex justify-between items-center">
      <button aria-label="上个月" :disabled="month==='1900-01'" @click="shift(-1)"><ChevronLeft/></button>
      <strong>{{month.replace('-',' 年 ')}} 月</strong>
      <button aria-label="下个月" :disabled="month==='2100-12'" @click="shift(1)"><ChevronRight/></button>
    </div>
    <div class="monthGrid">
      <span v-for="s in '一二三四五六日'" :key="s">{{s}}</span>
      <button v-for="(f,i) in days" :key="i" :style="{gridColumnStart:i===0?weekday+1:undefined}"
        :aria-label="(i+1)+'日 幸运数字'+f.number" :aria-pressed="selected===i+1" @click="selected=i+1">
        {{i+1}}<small>{{pad(f.number)}}</small>
      </button>
    </div>
    <template v-if="pick">
      <p>{{selected}} 日 · {{pick.title}}　幸运数字 {{pad(pick.number)}}</p>
      <p class="muted">{{pick.text}}</p>
      <button class="primary w-full" @click="emit('select',month+'-'+pad(selected))">用这一天选号</button>
    </template>
    <p v-else>{{error?'加载失败，请重新打开日历':'读取中…'}}</p>
  </section>
</template>
