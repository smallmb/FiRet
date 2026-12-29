// 首页背景的启动入口，使用 ascii-sharks 的实际游动模拟和画布渲染。
import { OceanEngine } from './ascii-sharks/index.js';

const canvas = document.querySelector<HTMLCanvasElement>('.replica-home-shark-ocean');

if (canvas && canvas.dataset.initialized !== 'true') {
  canvas.dataset.initialized = 'true';
  new OceanEngine(canvas);
}
