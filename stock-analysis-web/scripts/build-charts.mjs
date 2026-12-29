import { copyFile, mkdir } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';

// 静态快照不经过 Vite 打包，构建时从锁定的 npm 依赖复制独立模块及许可证。
const root = new URL('../', import.meta.url);
const output = new URL('public/vendor/', root);
await mkdir(output, { recursive: true });
await copyFile(new URL('node_modules/lightweight-charts/dist/lightweight-charts.standalone.production.mjs', root), new URL('lightweight-charts.js', output));
await copyFile(new URL('node_modules/lightweight-charts/LICENSE', root), new URL('lightweight-charts.LICENSE.txt', output));
console.log(`已准备行情图表模块：${fileURLToPath(output)}`);

await copyFile(new URL('node_modules/@antv/g2/dist/g2.min.js', root), new URL('g2.min.js', output));
await copyFile(new URL('node_modules/@antv/g2/LICENSE', root), new URL('g2.LICENSE.txt', output));
