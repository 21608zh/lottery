<script setup lang="ts">
import { computed } from 'vue'
import { Dices, Pin } from 'lucide-vue-next'
import { games, units, type Plan, type Game } from './model'

const props = defineProps<{game:Game, plan:Plan}>()
const emit = defineEmits<{ change:[plan:Plan], manual:[] }>()
const rules = computed(()=>games[props.game])
const kind = computed(()=>props.plan.multiples ? (props.plan.singles ? 2 : 1) : 0)
function select(i:number) {
  if(i===kind.value) return
  const p = props.plan
  emit('change',{...p,singles:i===1 ? 0 : i===2 && p.singles<=1 ? 3 : p.singles || 1,
    multiples:i===0 ? 0 : p.multiples || 1, fixed:i===2 ? p.fixed : []})
}
function update(key:'singles'|'multiples', n:number) {
  emit('change',{...props.plan,[key]:n})
}
function changeSize(i:number,n:number) {
  const sizes = [...props.plan.sizes]
  sizes[i]=n
  if (units(props.game,sizes)===1) sizes[1-i]++
  if (units(props.game,sizes)>10000) sizes[1-i] = rules.value.size[1-i]
  emit('change',{...props.plan,sizes})
}
function options(i:number) {
  const sizes=[...rules.value.size]
  const list=[]
  for (let n=sizes[i];n<=rules.value.max[i];n++) {
    sizes[i]=n
    if (units(props.game,sizes)<=10000) list.push(n)
  }
  return list
}
function randomize() {
  const [a,b]=rules.value.size
  const choices = [[a+1,b],[a,b+1],[a+1,b+1],[a,b+2],[a+2,b]]
    .filter(s=>s.join()!==props.plan.sizes.join())
  emit('change',{...props.plan,sizes:choices[Math.floor(Math.random()*choices.length)]})
}
</script>
<template>
  <div class="planner">
    <div class="types" role="group" aria-label="号码类型">
      <button v-for="(label,i) in ['单式','复式','单式 + 复式']" :key="i" :aria-pressed="i===kind" @click="select(i)">{{label}}</button>
    </div>
    <div v-if="kind===0" class="count flex items-center">
      <h2>生成注数</h2>
      <button v-for="n in [1,5,10]" :key="n" :aria-pressed="plan.singles===n" @click="update('singles', n)">{{n}} 注</button>
      <select aria-label="自定义单式注数" :value="[1,5,10].includes(plan.singles)?0:plan.singles" @change="update('singles',Number(($event.target as HTMLSelectElement).value))">
        <option disabled :value="0">更多</option>
        <option v-for="n in [2,3,4,6,7,8,9]" :key="n" :value="n">{{n}} 注</option>
      </select>
    </div>
    <template v-else>
      <div class="planLine">
        <label v-if="kind===2">单式
          <select aria-label="单式注数" :value="plan.singles" @change="update('singles',Number(($event.target as HTMLSelectElement).value))">
            <option v-for="n in 10" :key="n" :value="n" :disabled="n<plan.fixed.length">{{n}} 注</option>
          </select>
        </label>
        <label>复式
          <select aria-label="复式组数" :value="plan.multiples" @change="update('multiples',Number(($event.target as HTMLSelectElement).value))">
            <option v-for="n in 5" :key="n" :value="n">{{n}} 组</option>
          </select>
        </label>
        <button v-if="kind===1" @click="randomize"><Dices/>随机规格</button>
      </div>
      <div class="planLine">
        <label v-for="(name,i) in rules.names" :key="name">{{name}}
          <select :aria-label="name+'球数'" :value="plan.sizes[i]" @change="changeSize(i,Number(($event.target as HTMLSelectElement).value))">
            <option v-for="n in options(i)" :key="n" :value="n">{{n}} 个</option>
          </select>
        </label>
      </div>
      <div class="planLine smallLine">
        <span>复式 {{plan.sizes.join('+')}} · 每组 {{units(game, plan.sizes)}} 注</span>
        <button v-if="kind===2" @click="emit('manual')"><Pin/>固定单式{{plan.fixed.length||''}}</button>
      </div>
    </template>
  </div>
</template>
