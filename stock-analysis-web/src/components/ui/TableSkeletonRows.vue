<script setup lang="ts">
import SkeletonBlock from './SkeletonBlock.vue'

withDefaults(defineProps<{
  columns: number
  rows?: number
  lead?: 'ticker' | 'text'
  aligns?: ('left' | 'right')[]
  rowClass?: string
  cellClass?: string
  firstCellClass?: string
  label?: string
}>(), {
  rows: 10,
  lead: 'ticker',
  aligns: () => [],
  rowClass: '',
  cellClass: '',
  firstCellClass: '',
  label: '正在加载数据',
})

// 不同行与列使用自然错落的占位宽度，使加载表格接近真实数据密度。
const nameWidths = ['86px', '104px', '74px', '96px', '82px', '110px', '78px', '92px', '100px', '84px', '90px', '76px']
const cellWidths = ['64px', '56px', '72px', '60px', '78px', '52px', '68px']

function cellWidth(rowIndex: number, colIndex: number): string {
  return cellWidths[(rowIndex * 3 + colIndex * 2) % cellWidths.length]!
}
</script>

<template>
  <tr
    v-for="rowIndex in rows"
    :key="`skel-row-${rowIndex}`"
    class="firet-skel-row"
    :class="rowClass"
    :aria-label="rowIndex === 1 ? label : undefined"
    :aria-hidden="rowIndex === 1 ? undefined : 'true'"
  >
    <td :class="[cellClass, firstCellClass]">
      <div v-if="lead === 'ticker'" class="firet-skel-ticker">
        <SkeletonBlock circle width="24px" />
        <SkeletonBlock width="52px" height="20px" radius="6px" />
        <SkeletonBlock :width="nameWidths[(rowIndex - 1) % nameWidths.length]" height="14px" radius="4px" />
      </div>
      <div v-else class="firet-skel-text">
        <SkeletonBlock :width="nameWidths[(rowIndex - 1) % nameWidths.length]" height="15px" radius="4px" />
      </div>
    </td>
    <td
      v-for="colIndex in Math.max(0, columns - 1)"
      :key="`skel-col-${colIndex}`"
      :class="[cellClass, aligns[colIndex] === 'left' ? 'firet-skel-cell--left' : 'firet-skel-cell--right']"
    >
      <div class="firet-skel-cell" :class="aligns[colIndex] === 'left' ? 'is-left' : 'is-right'">
        <SkeletonBlock :width="cellWidth(rowIndex - 1, colIndex - 1)" height="14px" radius="4px" />
      </div>
    </td>
  </tr>
</template>

<style scoped>
.firet-skel-row {
  pointer-events: none;
}
.firet-skel-ticker {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  vertical-align: middle;
}
.firet-skel-text {
  display: flex;
  align-items: center;
}
.firet-skel-cell {
  display: flex;
  align-items: center;
}
.firet-skel-cell.is-right {
  justify-content: flex-end;
}
.firet-skel-cell.is-left {
  justify-content: flex-start;
}
</style>
