<script setup lang="ts">
import {computed} from 'vue'
import type {MacroMetric} from './economy-model'
import {formatValue} from './economy-model'
const props=defineProps<{code:string;name:string;metric?:MacroMetric;selected?:boolean;selectable?:boolean}>()
defineEmits<{select:[]}>()
// 摘要曲线只绘制真实观察值，不补造缺失日期或指标。
const line=computed(()=>{const data=props.metric?.points.slice(-80)||[];if(!data.length)return '';const values=data.map(p=>p.value),min=Math.min(...values),max=Math.max(...values);return data.map((p,i)=>`${i/(data.length-1||1)*240},${68-(p.value-min)/(max-min||1)*58}`).join(' ')})
</script>
<template><article class="metric-card" :class="{selected}"><RouterLink :to="`/symbols/ECONOMICS-${code}/`">{{name}}</RouterLink><button v-if="selectable" class="chart-select" :aria-pressed="selected" :aria-label="`显示${name}图表`" @click="$emit('select')">◉</button><small>最后一个</small><strong>{{formatValue(metric?.latest?.value)}}<span>{{metric?.unit||''}}</span></strong><svg viewBox="0 0 240 80" preserveAspectRatio="none" aria-hidden="true"><polyline v-if="line" :points="line" fill="none" stroke="#2962ff" stroke-width="2"/></svg><small>{{metric?.latest?.period_label||'10年'}}</small></article></template>
<style scoped>.metric-card{position:relative;border:1px solid var(--color-border,#787b8633);border-radius:12px;padding:20px;min-width:0}.metric-card.selected{border-color:#2962ff}.metric-card a{color:inherit;text-decoration:none;font-size:16px;font-weight:600;display:block;padding-right:10px}.metric-card small{display:block;color:var(--color-text-secondary);font-size:12px;margin-top:12px}.metric-card strong{display:block;font-size:26px;font-weight:600;line-height:34px}.metric-card strong span{font-size:14px;margin-left:5px;font-weight:400}.metric-card svg{width:100%;height:65px;margin-top:12px;display:block}.chart-select{position:absolute;right:8px;top:15px;color:var(--color-text-secondary);border:0;background:none;cursor:pointer}.chart-select[aria-pressed=true]{color:#2962ff}</style>
