// 清理上游源码中的英文注释，并生成符合项目约定的中文文件说明。
import fs from 'node:fs/promises';
import path from 'node:path';
import ts from 'typescript';

const sourceDirectory = path.resolve('vendor/ascii-sharks');
const files = {
  'engine.ts': '连接鲨鱼运动模拟与逐格渲染器，并管理动画循环和指针交互。',
  'index.ts': '统一导出鲨鱼运动模拟、渲染器和世界模型。',
  'math.ts': '提供鱼群和鲨鱼运动模拟使用的基础数学函数。',
  'renderer.ts': '将鲨鱼脊柱、尾部行波和鱼群逐格绘制为 ASCII 海洋画面。',
  'species.ts': '定义不同鱼群的行为参数与外观配置。',
  'world.ts': '模拟鱼群行为和鲨鱼转向游动，尾拍相位驱动身体行波。',
};

for (const [fileName, description] of Object.entries(files)) {
  const filePath = path.join(sourceDirectory, fileName);
  const sourceText = await fs.readFile(filePath, 'utf8');
  const sourceFile = ts.createSourceFile(filePath, sourceText, ts.ScriptTarget.Latest, true, ts.ScriptKind.TS);
  const normalized = ts.createPrinter({ newLine: ts.NewLineKind.LineFeed, removeComments: true })
    .printFile(sourceFile)
    .replaceAll('from "./engine"', 'from "./engine.js"')
    .replaceAll('from "./renderer"', 'from "./renderer.js"')
    .replaceAll('from "./world"', 'from "./world.js"')
    .replaceAll('from "./math"', 'from "./math.js"')
    .replaceAll('from "./species"', 'from "./species.js"');
  await fs.writeFile(filePath, `// ${description}\n${normalized}`, 'utf8');
}
