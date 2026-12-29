<script setup lang="ts">
import ModelSettings from './ModelSettings.vue'
import MarketRecoverySwitch from './MarketRecoverySwitch.vue'
import CopilotDisplaySettings from './CopilotDisplaySettings.vue'
import { ref, onMounted, onBeforeUnmount } from 'vue'
import { useRouter } from 'vue-router'
type Task = {capability:string; status:string; tasks:number; rows_written:number; last_success_at:string|null}
const router=useRouter()
// 从应用内进入设置时恢复上一条路由及其滚动位置，直接访问时回到首页。
function goBack() {
 const previous = router.options.history.state.back
 if (typeof previous === 'string' && previous.startsWith('/') && router.resolve(previous).name !== 'data-source-settings') {
  router.back()
 } else {
  void router.replace('/')
 }
}
const key=ref('')
const visible=ref(false)
const configured=ref(false)
const loading=ref(false)
const error=ref('')
const notice=ref('')
const tasks=ref<Task[]>([])
const names:Record<string,string>={industry:'行业及概念',valuation:'最新估值',news:'个股新闻',history:'历史日线',income:'利润表',balance:'资产负债表',cashflow:'现金流量表'}
const states:Record<string,string>={pending:'待采集',done:'已处理',partial:'继续分页',empty:'暂无数据',retry:'等待重试',deferred:'暂缓'}
let timer:ReturnType<typeof setInterval>|undefined
async function call(method='GET',body?:object) {
 const r=await fetch('/api/v1/settings/fuyao',{method,headers:{'Content-Type':'application/json','X-FiReT-Settings':'1'},body:body?JSON.stringify(body):undefined,cache:'no-store',signal:AbortSignal.timeout(30000)})
 const d=await r.json()
 if(!r.ok)throw Error(typeof d.detail==='string'?d.detail:'请求失败')
 return d
}
async function refresh(){try{const d=await call();configured.value=d.configured;tasks.value=d.tasks||[];if(d.error)error.value=d.error}catch{error.value='无法读取数据源状态，请检查本地后端。'}}
async function save(){
 if(!key.value.trim()||loading.value)return
 loading.value=true;error.value='';notice.value=''
 try{await call('PUT',{api_key:key.value.trim()});key.value='';visible.value=false;notice.value='连接验证成功。已保存到本机加密凭证；后台采集器将自动检查并开始补采。';await refresh()}catch(e){error.value=e instanceof Error?e.message:'保存失败'}finally{loading.value=false}
}
async function disconnect(){
 if(loading.value||!window.confirm('停用同花顺数据源？已采集数据会保留。'))return
 loading.value=true;error.value='';notice.value=''
 try{await call('DELETE');key.value='';notice.value='已移除本机凭证，下一轮停止同花顺采集。';await refresh()}catch{error.value='停用失败'}finally{loading.value=false}
}
onMounted(()=>{void refresh();timer=setInterval(refresh,15000)})
onBeforeUnmount(()=>{if(timer)clearInterval(timer);key.value=''})
</script>
<template>
  <main class="settings-page">
    <div class="settings-shell">
      <header class="settings-header"><button class="back" @click="goBack">‹ 返回上一页</button><span>FiReT / 设置</span></header>
      <h1>设置</h1><p class="muted">管理新闻分析模型、金融数据源与采集任务。</p>
      <section class="provider"><CopilotDisplaySettings /></section>
      <section class="provider"><ModelSettings /></section>
      <section class="provider"><MarketRecoverySwitch /></section>
      <section class="provider">
        <div class="provider-head"><div><h2>同花顺 · 扶摇金融数据</h2><p class="muted">REST API · A 股历史行情、财务、行业及个股新闻</p></div><span :class="['state',configured?'on':'']">{{configured?'已配置':'未配置'}}</span></div>
        <form @submit.prevent="save" autocomplete="off">
          <label for="fuyao-key">API Key</label>
          <div class="key-row"><input id="fuyao-key" v-model="key" :type="visible?'text':'password'" autocomplete="new-password" spellcheck="false" :placeholder="configured?'输入新的 API Key 替换凭证':'粘贴扶摇 API Key'" maxlength="512"><button type="button" class="secondary" @click="visible=!visible">{{visible?'隐藏':'显示'}}</button></div>
          <p class="muted small">凭证由 Windows DPAPI 加密，仅保存在本机后端。不会写入浏览器存储、代码仓库或接口返回值。</p>
          <div class="actions"><button class="primary" :disabled="loading||!key.trim()" type="submit">{{loading?'处理中…':'验证并启用'}}</button><button v-if="configured" class="secondary" type="button" :disabled="loading" @click="disconnect">停用</button><a href="https://fuyao.aicubes.cn/admin/" target="_blank" rel="noopener noreferrer">获取 API Key ↗</a></div>
          <p v-if="error" class="error" role="alert">{{error}}</p><p v-if="notice" class="notice" role="status">{{notice}}</p>
        </form>
      </section>
      <section class="provider"><div class="provider-head"><div><h2>补采任务</h2><p class="muted">未配置时不请求外部接口。权限不足的能力自动暂缓，已有来源不受影响。</p></div><button class="secondary" @click="refresh">刷新</button></div>
        <div class="table-wrap"><table><thead><tr><th>数据类型</th><th>状态</th><th>证券任务数</th><th>累计写入</th><th>最近成功</th></tr></thead><tbody><tr v-for="t in tasks" :key="t.capability+t.status"><td>{{names[t.capability]||t.capability}}</td><td>{{states[t.status]||t.status}}</td><td>{{t.tasks.toLocaleString()}}</td><td>{{Number(t.rows_written||0).toLocaleString()}}</td><td>{{t.last_success_at?new Date(t.last_success_at).toLocaleString('zh-CN'):'—'}}</td></tr><tr v-if="!tasks.length"><td colspan="5" class="empty">尚无采集任务，验证 API Key 后自动生成。</td></tr></tbody></table></div>
        <p class="small muted">历史行情仅补缺，不替换现有日线；估值快照及同花顺概念数据单独保存，不冒充历史日估值或 FactSet 分类。未授权接口不会绕过权限。</p>
      </section>
    </div>
  </main>
</template>
<style scoped>
.settings-page{min-height:100vh;background:var(--settings-bg,#f7f8fa);color:#202430;font:14px/1.6 Arial,'Microsoft YaHei',sans-serif;padding:32px 24px 60px;box-sizing:border-box}.settings-shell{max-width:880px;margin:auto}.settings-header{display:flex;align-items:center;justify-content:space-between;margin-bottom:36px;color:#6b7280}.back{border:0;background:none;color:inherit;padding:0;cursor:pointer}h1{font-size:28px;letter-spacing:-.5px;margin:0 0 4px}h2{font-size:18px;margin:0 0 4px}.muted{color:#787b86;margin:0}.small{font-size:12px;margin-top:10px}.provider{background:#fff;border:1px solid #e1e4e9;border-radius:12px;padding:24px;margin-top:24px}.provider-head{display:flex;justify-content:space-between;align-items:flex-start;gap:12px;margin-bottom:24px}.state{border:1px solid #d1d5db;border-radius:20px;padding:3px 10px;white-space:nowrap;color:#666}.state.on{color:#089981;border-color:#089981}label{display:block;font-weight:600;margin-bottom:8px}.key-row{display:flex;gap:8px}.key-row input{flex:1;min-width:0;border:1px solid #ccd0d8;border-radius:7px;background:transparent;color:inherit;padding:10px 12px;font:inherit}.actions{display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin-top:20px}button{font:inherit;cursor:pointer}.primary,.secondary{border-radius:7px;padding:8px 16px;border:1px solid #ccd0d8;background:transparent;color:inherit}.primary{background:#2962ff;color:white;border-color:#2962ff}.primary:disabled,.secondary:disabled{opacity:.45;cursor:not-allowed}.actions a{color:#2962ff;text-decoration:none;margin-left:auto}.error{color:#d33047}.notice{color:#08866d}.table-wrap{overflow:auto}table{border-collapse:collapse;width:100%;text-align:left;white-space:nowrap}td,th{padding:11px 8px;border-bottom:1px solid #787b8630}th{font-weight:500;color:#787b86}.empty{text-align:center;color:#787b86;padding:25px}@media(prefers-color-scheme:dark){.settings-page{background:#131722;color:#d1d4dc}.provider{background:#1e222d;border-color:#363a45}.key-row input,.secondary{border-color:#363a45}}
/* 跟随应用主题，并为首屏返回入口预留悬浮页头的操作空间。 */
.settings-page{padding-top:calc(var(--site-header-height,64px) + 32px);background:var(--color-bg-primary,#f7f8fa);color:var(--color-text-primary,#202430)}
.provider{background:var(--color-bg-primary,#fff);border-color:var(--color-divider-primary,#787b8640)}
</style>
