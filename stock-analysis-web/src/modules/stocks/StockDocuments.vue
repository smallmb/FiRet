<script setup lang="ts">
import { computed, ref } from 'vue'
import { Primitive, ToggleGroupItem, ToggleGroupRoot } from 'reka-ui'
import { ArrowUpRight, FileText } from '@lucide/vue'
import type { FinancialReport } from './stock-page-api'
import { useStockResearch } from './useStockResearch'

const props = defineProps<{ symbol: string; reports: FinancialReport[] }>()
const { result, busy, error, load } = useStockResearch(() => props.symbol, 'filings')
const view = ref('all')
const labels: Record<string,string> = {
  quarter_ytd: '季度报告', interim_ytd: '半年度报告', annual: '年度报告', annual_ytd: '年度报告',
}
// 报告期与公告日期分别显示，数据库没有文件链接时提供财务报表入口。
const showReports = computed(() => view.value === 'reports' || !result.value?.items?.length)
const statements = computed(() => '/symbols/' + props.symbol.replace(':','-') + '/financials-income-statement/')
</script>

<template>
  <section class="text-subtle" :aria-busy="busy">
    <h2 class="text-2xl font-semibold md:text-[28px]">申报文件</h2>
    <ToggleGroupRoot v-if="result?.items?.length" v-model="view" type="single" aria-label="文件类型" class="my-6 flex gap-2">
      <ToggleGroupItem v-for="[key,label] in [['all','公司公告'],['reports','定期报告']] as const" :key="key" :value="key"
        class="rounded-full border-0 bg-transparent px-4 py-1.5 font-sans text-base text-subtle hover:bg-hovered data-[state=on]:bg-ink data-[state=on]:text-surface">
        {{ label }}
      </ToggleGroupItem>
    </ToggleGroupRoot>
    <p v-if="busy" class="py-4" role="status">正在读取公司公告…</p>
    <p v-else-if="error" class="py-4" role="alert">公告来源暂不可用
      <Primitive as="button" class="rounded-lg border-0 bg-transparent p-2 text-focus hover:bg-hovered" @click="load">重试</Primitive>
    </p>
    <p v-else-if="result?.status==='unsupported'" class="py-4">港股目前只展示已收录的定期报告</p>
    <p v-else-if="!result?.items?.length" class="py-4">当前未查询到公司公告</p>
    <template v-if="!showReports">
      <a v-for="item in result?.items" :key="item.url" :href="item.url" target="_blank" rel="noopener noreferrer"
        class="detail-list-row grid grid-cols-[auto_1fr_auto] items-center gap-4 py-5">
        <FileText :size="20"/>
        <span class="grid gap-1">
          <span class="text-sm text-subtle">{{ item.date }} · {{ item.category || '公告' }}</span>
          <span class="text-base font-medium text-ink">{{ item.title }}</span>
        </span>
        <ArrowUpRight :size="18"/>
      </a>
    </template>
    <template v-else>
      <div v-for="{report} in reports" :key="report.report_period+report.report_type"
        class="detail-list-row flex flex-wrap items-center justify-between gap-3 py-5">
        <span class="grid gap-1">
          <span class="text-sm">报告期 {{ report.report_period }} <span v-if="report.disclosure_date"> · 披露于 {{ report.disclosure_date }}</span></span>
          <span class="text-base font-medium text-ink">{{ labels[report.report_type] || report.report_type }}</span>
        </span>
        <a v-if="/^https?:\/\//.test(report.source_url||'')" :href="report.source_url!" target="_blank" rel="noopener noreferrer"
          class="inline-flex items-center gap-1 text-focus">原文 <ArrowUpRight :size="16"/></a>
      </div>
      <RouterLink v-if="reports.length" :to="statements" class="mt-5 inline-block text-focus">查看财务报表</RouterLink>
      <p v-else-if="!busy">暂无定期报告</p>
    </template>
  </section>
</template>
