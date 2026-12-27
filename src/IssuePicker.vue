<script setup lang="ts">
import { computed, ref, shallowRef, watch } from 'vue'
import type { Game } from './model'
import { api } from './stats'
import type { Issue } from './review'
const props=defineProps<{game:Game,label:string,revision?:number}>()
const value=defineModel<string>({required:true})
const rows=shallowRef<Issue[]>([])
const note=ref('')
watch(()=>[props.game,props.revision],async(_,__,cleanup)=>{
  let stale=false
  cleanup(()=>{stale=true})
  note.value='正在读取…'
  rows.value=[]
  try{
    const data=await api<Issue[]>(props.game+'/issues')
    if(stale)return
    rows.value=data
    note.value=data.length?'最新 '+data[0].issue+' 期':'本机暂无开奖数据'
  }catch{if(!stale)note.value='期号列表暂不可用'}
},{immediate:true})
const options=computed(()=>rows.value.filter(r=>r.issue.includes(value.value)).slice(0,50))
</script>
<template>
  <label>{{label}}
    <input type="search" list="issues" maxlength="7" inputmode="numeric" v-model.trim="value" :placeholder="note" autocomplete="off">
    <datalist id="issues"><option v-for="r in options" :key="r.issue" :value="r.issue">{{r.date}}</option></datalist>
  </label>
</template>
