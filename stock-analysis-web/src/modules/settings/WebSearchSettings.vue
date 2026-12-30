<script setup lang="ts">
import { onMounted, ref } from 'vue'

const address = ref('')
const saved = ref('')
const busy = ref(false)
const message = ref('')
const failed = ref(false)

async function request(method: string, test = false) {
  const response = await fetch('/api/v1/settings/web-search' + (test ? '/test' : ''), {
    method, headers: { 'Content-Type': 'application/json', 'X-FiReT-Settings': '1' },
    body: method === 'GET' ? undefined : JSON.stringify({ base_url: address.value.trim() }),
    cache: 'no-store', signal: AbortSignal.timeout(60000),
  })
  const data = await response.json()
  if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : '搜索配置请求失败。')
  return data
}

async function run(method: string, test = false) {
  busy.value = true
  message.value = ''
  failed.value = false
  try {
    const data = await request(method, test)
    if (test) message.value = '连接成功，返回 ' + data.count + ' 条搜索结果。' +
      (data.search_scope === 'web_fallback' ? ' 新闻引擎未返回结果，已通过网页搜索补查。' : '')
    else {
      saved.value = data.base_url
      address.value = data.base_url
      if (method === 'PUT') message.value = saved.value ? '搜索配置已保存。' : '联网搜索已停用。'
    }
  } catch (error) {
    failed.value = true
    message.value = error instanceof Error ? error.message : '搜索服务连接失败。'
  } finally {
    busy.value = false
  }
}

onMounted(() => void run('GET'))
</script>

<template>
  <div class="head">
    <div><h2>联网搜索</h2><p>通过 SearXNG 搜索公开网页，供研究助手补查新闻。</p></div>
    <span :class="{ active: !!saved }">{{ saved ? '已配置' : '未配置' }}</span>
  </div>
  <form @submit.prevent="run('PUT')">
    <label for="search-url">SearXNG 服务地址</label>
    <input id="search-url" v-model="address" type="url" placeholder="http://127.0.0.1:8080" maxlength="2048" />
    <p>填写服务根地址，并在 SearXNG 的 search.formats 中启用 json。留空保存可停用联网搜索。</p>
    <div class="actions">
      <button type="button" :disabled="busy || !address.trim()" @click="run('POST', true)">测试连接</button>
      <button class="save" type="submit" :disabled="busy || address.trim() === saved">保存配置</button>
      <a href="https://docs.searxng.org/dev/search_api.html" target="_blank" rel="noopener noreferrer">接口文档 ↗</a>
    </div>
    <p v-if="message" :class="{ error: failed }" role="status">{{ message }}</p>
  </form>
</template>

<style scoped>
.head, .actions { display:flex; align-items:center; gap:10px; flex-wrap:wrap }
.head { justify-content:space-between; align-items:flex-start; margin-bottom:20px }
h2 { font-size:18px; margin:0 0 4px }
p { color:var(--color-text-secondary,#787b86); margin:5px 0 12px }
.head span { color:var(--color-text-secondary,#787b86); font-size:13px }
.head .active { color:#089981 }
label { display:block; font-weight:600; margin-bottom:7px }
input { box-sizing:border-box; width:100%; height:42px; padding:0 12px; border:1px solid #787b8660; border-radius:7px; background:transparent; color:inherit; font:inherit }
button { border:1px solid #787b8660; border-radius:7px; padding:8px 16px; background:transparent; color:inherit; font:inherit; cursor:pointer }
button.save { background:#2962ff; color:white; border-color:#2962ff }
button:disabled { opacity:.5; cursor:not-allowed }
a { color:#2962ff; text-decoration:none; margin-left:auto }
.error { color:#d33047 }
</style>
