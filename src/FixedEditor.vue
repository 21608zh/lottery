<script setup lang="ts">
import { ref } from 'vue'
import { games, format, zones, type Game, type Ticket } from './model'
const props=defineProps<{game:Game, fixed:Ticket[], limit:number}>()
const emit=defineEmits<{save:[rows:Ticket[]]}>()
const raw=ref(props.fixed.map(format).join('\n'))
const error=ref('')
const g=games[props.game]
function submit(){
  const rows:Ticket[]=[]
  const lines=raw.value.trim().split(/\r?\n/).filter(line=>line.trim())
  if(lines.length>props.limit) {error.value='最多固定 '+props.limit+' 注，先调整单式注数';return}
  for(const line of lines){
    const parts=line.trim().split(/\s*[+＋]\s*/)
    const list=parts.map(part=>part.split(/[\s,，、]+/).map(n=>/^\d{1,2}$/.test(n)?Number(n):NaN).sort((a,b)=>a-b))
    if(parts.length!==2 || list.some((nums,i)=>nums.length!==g.size[i] || new Set(nums).size!==nums.length ||
      nums.some(n=>!(n>=1 && n<=g.max[i])))){
      error.value='请检查第 '+(rows.length+1)+' 行的球数、范围、重复号码和加号';return
    }
    const row={front:list[0],back:list[1]}
    if(rows.some(t=>format(row)===format(t))){error.value='第 '+(rows.length+1)+' 行与之前的号码重复';return}
    rows.push(row)
  }
  emit('save',rows)
}
</script>
<template>
  <form @submit.prevent="submit">
    <label>每行一注，两个区用 + 分隔
      <textarea v-model="raw" rows="5" maxlength="600" aria-label="固定单式号码" :placeholder="game==='dlt'?'01 03 08 16 22 + 02 09':'01 03 08 16 22 31 + 09'"></textarea>
    </label>
    <p class="muted"><span v-for="(_,i) in zones" :key="i">{{g.names[i]}}选 {{g.size[i]}} 个（1–{{g.max[i]}}）　</span></p>
    <p class="muted">最多固定 {{limit}} 注，留空可全部取消。固定行不随锁球和换批改变。</p>
    <p v-if="error" role="alert">{{error}}</p>
    <button class="primary w-full">应用固定号码</button>
  </form>
</template>
