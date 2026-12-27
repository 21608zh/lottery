<script setup lang="ts">
import { ref, onMounted, onBeforeUnmount, watch } from 'vue'
import { init, use, type EChartsCoreOption } from 'echarts/core'
import { CanvasRenderer } from 'echarts/renderers'
import { BarChart, LineChart, HeatmapChart } from 'echarts/charts'
import { DataZoomComponent, GridComponent, TooltipComponent, VisualMapComponent, MarkLineComponent } from 'echarts/components'

use([CanvasRenderer,LineChart,BarChart,HeatmapChart,DataZoomComponent,GridComponent,TooltipComponent,VisualMapComponent,MarkLineComponent])
const props=defineProps<{options:EChartsCoreOption}>()
const emit=defineEmits<{pick:[index:number]}>()
const host=ref<HTMLElement>()
let chart:ReturnType<typeof init>|undefined
const observer=new ResizeObserver(()=>chart?.resize())
function refresh(){
  chart?.setOption({animation:false,textStyle:{fontFamily:'Microsoft YaHei, sans-serif'},...props.options},true)
}
onMounted(()=>{
  chart=init(host.value!)
  observer.observe(host.value!)
  chart.on('click',e=>emit('pick',Array.isArray(e.value)?Number(e.value[0]):e.dataIndex))
  refresh()
})
watch(()=>props.options,refresh)
onBeforeUnmount(()=>{observer.disconnect();chart?.dispose()})
</script>
<template><div ref="host" class="vchart"></div></template>
