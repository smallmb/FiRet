<script setup lang="ts">
import { computed } from 'vue'
import { periods, sectorPath, type Sector } from './overview-model'
import { percent } from './market-site-api'

const props = defineProps<{ rows: Sector[] }>()
const visible = computed(() => props.rows.slice(0,10))
// 各周期分别计算色阶，避免长期累计收益淹没日内变化。无数据的格子不着色。
const scales = computed(() => periods.map(([key]) =>
  Math.max(0.01, ...visible.value.map(row => Math.abs(row[key] ?? 0)))))
function tint(value: number | undefined | null, column: number) {
  if (!value || !Number.isFinite(value)) return 'transparent'
  const strength = Math.round(Math.sqrt(Math.abs(value) / scales.value[column]!) * 90)
  return 'color-mix(in srgb, var(--region-' + (value>0?'rise':'fall') + ') ' + strength + '%, transparent)'
}
</script>
<template>
  <div v-if="visible.length" class="matrix">
    <table aria-label="板块分周期表现">
      <thead><tr><th scope="col">板块<small>{{ visible.length }}个板块</small></th>
        <th v-for="[key,label] in periods" :key="key" scope="col">{{ label }}</th>
      </tr></thead>
      <tbody>
        <tr v-for="row in visible" :key="row.name">
          <th scope="row"><RouterLink v-if="row.sector_id" :to="sectorPath(row.sector_id)">{{ row.name }}</RouterLink><template v-else>{{ row.name }}</template></th>
          <td v-for="([key,label],i) in periods" :key="key" :style="{background:tint(row[key],i)}"
            :data-cursor-hint="row.name+' · '+label+' '+percent(row[key])">{{ percent(row[key]) }}</td>
        </tr>
      </tbody>
    </table>
  </div>
  <p v-else>暂无板块表现数据</p>
</template>
<style scoped>
.matrix{overflow:hidden;border-radius:14px;border:1px solid var(--line)}
table{width:100%;border-spacing:0;text-align:center;font-size:16px;font-variant-numeric:tabular-nums}
th,td{height:57px;padding:0 12px;font-weight:500}
th{font-weight:600}
th:first-child{width:136px;text-align:left;padding-left:20px}
tr>*+*{border-left:1px solid var(--line)}
tbody tr>*{border-top:1px solid var(--line)}
/* 热图只突出名称，收益格的颜色不受悬停影响。 */
tbody tr:is(:hover,:focus-within) th{background:var(--control-hover);border-radius:8px}
th a:hover{color:var(--region-focus)}
small{display:block;color:var(--region-muted);font-size:11px}
</style>
