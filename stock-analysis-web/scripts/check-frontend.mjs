import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

// 模板目录与手写 Vue 页面共同提供兼容路由，public 只保留数据、图片和供应商资源。
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const publicDir = path.join(root, 'public');
const templateDir = path.join(root, 'src/pages/templates');
function walk(directory) {
  return fs.readdirSync(directory, { withFileTypes: true }).flatMap(entry => {
    const file = path.join(directory, entry.name);
    return entry.isDirectory() ? walk(file) : [file];
  });
}

const files = walk(publicDir);
// public 中的脚本不会经过 Vite 转译，因此显式检查全部脚本的语法。
for (const file of files.filter(file => file.endsWith('.js'))) {
  execFileSync(process.execPath, ['--check', file], { stdio: 'pipe' });
}
const pages = fs.existsSync(templateDir) ? walk(templateDir).filter(file => file.endsWith('.html')) : [];
const nativeRoutes = JSON.parse(fs.readFileSync(path.join(root, 'src/pages/native-routes.json'), 'utf8'));
const routes = [...new Set(['/404.html', ...nativeRoutes, ...pages.filter(file => path.basename(file) === 'index.html')
  .map(file => `/${path.relative(templateDir, path.dirname(file)).split(path.sep).join('/')}/`)])].sort();
const manifest = path.join(publicDir, 'replica-routes.json');
if (process.argv.includes('--write')) {
  fs.writeFileSync(manifest, `${JSON.stringify(routes, null, 2)}\n`);
} else {
  assert.deepEqual(JSON.parse(fs.readFileSync(manifest, 'utf8')), routes, '路由清单与页面目录不一致，请执行 npm run sync:routes');
}

// 验证 HTML 直接加载的本地脚本、样式和图片，链接中的查询参数不参与文件判断。
const missing = [];
const knownRoutes = new Set(['/', ...routes]);
function checkPageLinks(html, file) {
  // 动态证券详情由共用模板承载；其他站内目录链接必须有真实页面。
  for (const [, address] of html.matchAll(/href=["'](\/[^"'#?\s]*\/)(?:[?#][^"']*)?["']/g)) {
    if (address.startsWith('//') || knownRoutes.has(address) || /^\/symbols\/[A-Za-z0-9._!-]+\/(?:[a-z0-9-]+\/)*$/.test(address)) continue;
    missing.push(`${path.relative(root, file)} → ${address}`);
  }
}
for (const page of pages) {
  const html = fs.readFileSync(page, 'utf8');
  checkPageLinks(html, page);
  for (const [, address] of html.matchAll(/(?:src|href)=["'](\/[^"'#?\s]+)(?:[?#][^"']*)?["']/g)) {
    if (!address.startsWith('/assets/') && !/\.(?:js|css|svg|png|webp|jpe?g|woff2?|ico|webm|avif)$/.test(address)) continue;
    const localFile = path.resolve(publicDir, `.${decodeURIComponent(address)}`);
    if (!localFile.startsWith(publicDir + path.sep) || !fs.existsSync(localFile)) {
      missing.push(`${path.relative(root, page)} → ${address}`);
    }
  }
}
// 动态加载的新闻标识、模块和数据也属于运行依赖，不能只验证 HTML 标签。
for (const file of [...files.filter(file => /\.(?:js|css|json)$/.test(file)), ...walk(path.join(root, 'src')).filter(file => /\.(?:ts|vue|json)$/.test(file))]) {
  const source = fs.readFileSync(file, 'utf8');
  // 导航文件只包含 JSON 模板，解析后检查所有悬停变体中的页面地址。
  if (/nav-(?:base|variants)\.js$/.test(file)) {
    const data = JSON.parse(source.slice(source.indexOf('=') + 1).trim().replace(/;$/, ''));
    const visit = value => {
      if (typeof value === 'string') checkPageLinks(value, file);
      else if (value && typeof value === 'object') Object.values(value).forEach(visit);
    };
    visit(data);
  }
  const addresses = [...source.matchAll(/["'`](\/(?:assets|static)\/[^"'`\s${}<>]+)["'`]/g)].map(match => match[1]);
  for (const address of addresses) {
    const pathname = address.split(/[?#]/, 1)[0];
    if (pathname.endsWith('/') || !/\.[A-Za-z0-9]+$/.test(pathname)) continue;
    if (!fs.existsSync(path.resolve(publicDir, `.${pathname}`))) missing.push(`${path.relative(root, file)} → ${pathname}`);
  }
}
assert.equal(missing.length, 0, `页面存在缺失资源：\n${missing.join('\n')}`);
console.log(`前端目录检查通过：${routes.length} 条兼容地址，${pages.length} 份 Vue 模板，本地资源引用完整。`);
