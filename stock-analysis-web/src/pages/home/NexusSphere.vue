<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import {
  fetchNexusSignals,
  getDefaultNexusSignals,
  type NexusSignalNode,
} from './nexus-signals'

const props = defineProps<{
  theme: 'light' | 'dark'
  reducedMotion: boolean
}>()

const router = useRouter()
const containerRef = ref<HTMLDivElement | null>(null)
const canvasRef = ref<HTMLCanvasElement | null>(null)

// 7 个均匀分布在球面不同象限的锚点坐标（保证任意时刻正半球仅温和呈现 3~4 个标签，疏密得当）
const ANCHOR_COORDS: [number, number, number][] = [
  [-0.08, -0.34, 0.93],  // 0: 核心指数（正前上方）
  [-0.84, 0.14, 0.52],   // 1: 市场广度（左中）
  [0.72, -0.28, 0.63],   // 2: 领涨板块 1（右上）
  [0.54, 0.64, 0.54],    // 3: 板块 1 成分公司（右下）
  [-0.68, -0.44, -0.58], // 4: 领涨板块 2（后左上）
  [-0.38, 0.72, -0.58],  // 5: 板块 2 成分公司（后左下）
  [0.14, 0.12, -0.98],   // 6: 实时快讯脉冲（正背）
]

interface ClusterNode {
  x: number
  y: number
  z: number
  radius: number
  tone: 'coral' | 'soft' | 'deep'
  clusterIdx: number // 0..6 表示所属信号聚落，-1 表示球壳散落边缘珠子
  phase: number
  pullX: number
  pullY: number
}

interface CurvedEdge {
  a: number
  b: number
  weight: number
  relationPair?: [number, number] // 若属于真实业务关联跨聚落连线，记录两端信号索引
}

interface OuterGrain {
  x: number
  y: number
  z: number
  size: number
  baseAlpha: number
  shell: number
  heat: number // 鼠标悬停球体边缘或外围时触发的局部点亮能量 0..1
  offX: number
  offY: number
  driftPhase: number
}

interface AmbientGrain {
  nx: number // 0..1 全屏水平归一化坐标
  ny: number // 0..1 全屏垂直归一化坐标
  size: number // 极细微粒半径，严格小于中心球体节点
  baseAlpha: number
  heat: number
  offX: number
  offY: number
  driftPhase: number
  driftSpeed: number
}

interface SignalPulse {
  edgeIdx: number
  t: number
  speed: number
  direction: 1 | -1
}

interface ProjectedLabel {
  idx: number
  signal: NexusSignalNode
  x: number
  y: number
  scale: number
  opacity: number
  z: number
}

function mulberry32(seed: number) {
  let a = seed >>> 0
  return () => {
    a |= 0
    a = (a + 0x6d2b79f5) | 0
    let t = Math.imul(a ^ (a >>> 15), 1 | a)
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}

function normalize3(x: number, y: number, z: number): [number, number, number] {
  const len = Math.hypot(x, y, z) || 1
  return [x / len, y / len, z / len]
}

const signals = ref<NexusSignalNode[]>(getDefaultNexusSignals())
const hoveredSignalIdx = ref<number | null>(null)
const hoveredIdSet = computed(() => {
  const idx = hoveredSignalIdx.value
  if (idx == null) return null
  const current = signals.value[idx]
  if (!current) return null
  const set = new Set<string>([current.id, ...current.relatedIds])
  return set
})

const projectedLabels = ref<ProjectedLabel[]>(
  signals.value.map((signal, idx) => ({
    idx,
    signal,
    x: 0,
    y: 0,
    scale: 1,
    opacity: 0,
    z: 0,
  })),
)

watch(signals, (next) => {
  next.forEach((sig, idx) => {
    if (projectedLabels.value[idx]) {
      projectedLabels.value[idx]!.signal = sig
    }
  })
})

function buildSceneGeometry(signalList: NexusSignalNode[]) {
  const rng = mulberry32(20261231)
  const nodes: ClusterNode[] = []

  // 1. 7 个信号锚点节点（索引 0..6）
  for (let i = 0; i < ANCHOR_COORDS.length; i++) {
    const [ax, ay, az] = normalize3(...ANCHOR_COORDS[i]!)
    nodes.push({
      x: ax * 0.96,
      y: ay * 0.96,
      z: az * 0.96,
      radius: 3.1,
      tone: 'coral',
      clusterIdx: i,
      phase: rng() * Math.PI * 2,
      pullX: 0,
      pullY: 0,
    })
  }

  // 2. 每个信号锚点周围形成有机聚落点群（14 颗珊瑚红/浅珊瑚 + 2~3 颗深酒褐，复刻 incident.io 的疏密聚落感）
  for (let c = 0; c < ANCHOR_COORDS.length; c++) {
    const anchor = nodes[c]!
    const count = 15
    for (let k = 0; k < count; k++) {
      const spread = 0.12 + rng() * 0.25
      const ox = (rng() - 0.5) * 2 * spread
      const oy = (rng() - 0.5) * 2 * spread
      const oz = (rng() - 0.5) * 2 * spread
      const [nx, ny, nz] = normalize3(anchor.x + ox, anchor.y + oy, anchor.z + oz)
      const radial = 0.84 + rng() * 0.18
      const toneRoll = rng()
      const tone: ClusterNode['tone'] = toneRoll < 0.16 ? 'deep' : toneRoll < 0.68 ? 'coral' : 'soft'
      nodes.push({
        x: nx * radial,
        y: ny * radial,
        z: nz * radial,
        radius: tone === 'deep' ? 2.0 + rng() * 1.1 : tone === 'coral' ? 2.2 + rng() * 2.1 : 1.5 + rng() * 1.6,
        tone,
        clusterIdx: c,
        phase: rng() * Math.PI * 2,
        pullX: 0,
        pullY: 0,
      })
    }
  }

  // 3. 球壳边缘散落珠子（52 颗贴合外轮廓的珊瑚/浅粉点，构成优雅球形边界）
  const goldenAngle = Math.PI * (3 - Math.sqrt(5))
  for (let i = 0; i < 52; i++) {
    const y = 1 - (i / 51) * 2
    const r = Math.sqrt(Math.max(0, 1 - y * y))
    const theta = goldenAngle * i + rng() * 0.35
    const shell = 0.94 + rng() * 0.08
    const toneRoll = rng()
    nodes.push({
      x: Math.cos(theta) * r * shell,
      y: y * shell,
      z: Math.sin(theta) * r * shell,
      radius: 1.5 + rng() * 1.7,
      tone: toneRoll < 0.1 ? 'deep' : toneRoll < 0.45 ? 'coral' : 'soft',
      clusterIdx: -1,
      phase: rng() * Math.PI * 2,
      pullX: 0,
      pullY: 0,
    })
  }

  // 4. 构造两类球面弧线：
  //    a) 真实业务关联跨聚落弧线（指数 ↔ 广度/板块 ↔ 成分公司 ↔ 新闻）
  //    b) 聚落内部的纤细关联微网
  const edges: CurvedEdge[] = []
  const edgeKeys = new Set<string>()
  const addEdge = (a: number, b: number, weight: number, relationPair?: [number, number]) => {
    const lo = Math.min(a, b)
    const hi = Math.max(a, b)
    const key = `${lo}:${hi}`
    if (edgeKeys.has(key) || lo === hi) return
    edgeKeys.add(key)
    edges.push({ a: lo, b: hi, weight, relationPair })
  }

  const idToIdx = new Map(signalList.map((s, idx) => [s.id, idx]))
  for (let i = 0; i < signalList.length; i++) {
    const sig = signalList[i]!
    for (const relId of sig.relatedIds) {
      const j = idToIdx.get(relId)
      if (j != null && j > i) {
        addEdge(i, j, 0.95, [i, j])
        // 同时在两个关联聚落的卫星点之间补 2 条柔和辅弧线，让关联带更有张力
        const satA = 7 + i * 15 + ((i * 3) % 10)
        const satB = 7 + j * 15 + ((j * 5) % 10)
        if (satA < nodes.length && satB < nodes.length) {
          addEdge(satA, satB, 0.48, [i, j])
        }
      }
    }
  }

  // 聚落内与邻近珠子的细腻微网
  for (let i = 0; i < nodes.length; i++) {
    const a = nodes[i]!
    let deg = 0
    for (let j = i + 1; j < nodes.length && deg < 2; j++) {
      const b = nodes[j]!
      if (a.clusterIdx >= 0 && b.clusterIdx === a.clusterIdx) {
        const dist = Math.hypot(a.x - b.x, a.y - b.y, a.z - b.z)
        if (dist > 0.08 && dist < 0.38) {
          addEdge(i, j, 0.36)
          deg++
        }
      } else if (a.clusterIdx === -1 && b.clusterIdx === -1) {
        const dist = Math.hypot(a.x - b.x, a.y - b.y, a.z - b.z)
        if (dist < 0.56) {
          addEdge(i, j, 0.28)
          deg++
        }
      }
    }
  }

  // 5. 外围环带细颗粒点云（1,320 颗细腻微粒，覆盖 0.99R ~ 1.54R；粒径严格小于中心球体节点）
  const grains: OuterGrain[] = []
  for (let i = 0; i < 1320; i++) {
    const u = rng() * 2 - 1
    const phi = rng() * Math.PI * 2
    const sr = Math.sqrt(Math.max(0, 1 - u * u))
    // 幂次分布：球缘外侧（1.00~1.18R）最丰富，向外自然羽化消散至 1.54R
    const bandRoll = rng()
    const shell =
      bandRoll < 0.56
        ? 0.99 + Math.pow(rng(), 1.35) * 0.2
        : bandRoll < 0.86
          ? 1.15 + Math.pow(rng(), 1.65) * 0.25
          : 1.32 + rng() * 0.22
    // 越靠外颗粒越细，最大不超过 ~1.05px，远小于中心聚落点（2.2~4.2px）
    const radialShrink = Math.max(0.55, 1.12 - (shell - 0.99) * 0.85)
    grains.push({
      x: sr * Math.cos(phi) * shell,
      y: u * shell,
      z: sr * Math.sin(phi) * shell,
      size: (0.46 + rng() * 0.56) * radialShrink,
      baseAlpha: shell < 1.18 ? 0.14 + rng() * 0.26 : 0.08 + rng() * 0.16,
      shell,
      heat: 0,
      offX: 0,
      offY: 0,
      driftPhase: rng() * Math.PI * 2,
    })
  }

  // 6. 全屏铺满的极细星尘颗粒场（1,360 颗，从球体四周自然延展至整个屏幕角落，半径仅 0.38~0.82px）
  const ambientGrains: AmbientGrain[] = []
  for (let i = 0; i < 1360; i++) {
    const nx = rng()
    const ny = rng()
    ambientGrains.push({
      nx,
      ny,
      size: 0.38 + rng() * 0.44,
      baseAlpha: 0.14 + rng() * 0.24,
      heat: 0,
      offX: 0,
      offY: 0,
      driftPhase: rng() * Math.PI * 2,
      driftSpeed: 0.45 + rng() * 0.55,
    })
  }

  const relationEdgeIndices = edges
    .map((e, idx) => (e.relationPair ? idx : -1))
    .filter(idx => idx >= 0)

  const pulses: SignalPulse[] = Array.from({ length: 8 }, (_, idx) => ({
    edgeIdx: relationEdgeIndices[idx % Math.max(1, relationEdgeIndices.length)] ?? 0,
    t: rng(),
    speed: 0.18 + rng() * 0.22,
    direction: idx % 2 === 0 ? 1 : -1,
  }))

  return { nodes, edges, grains, ambientGrains, pulses }
}

let geometry = buildSceneGeometry(signals.value)

let rafId = 0
let resizeObserver: ResizeObserver | undefined
let abortController: AbortController | undefined
let width = 1280
let height = 820
let dpr = 1
let rotY = 0.06
let rotX = 0.06
let velY = 0.00145
let velX = 0
let isDragging = false
let lastPointerX = 0
let lastPointerY = 0
let lastFrameTime = 0

// 指针状态：区分「空白区」「球体内部」「球体边缘/外围颗粒带」三种悬停场
const pointer = {
  active: false,
  x: 0,
  y: 0,
  zone: 'outside' as 'outside' | 'interior' | 'edge',
}
let parallaxX = 0
let parallaxY = 0

const glowStyle = ref<Record<string, string>>({})

function projectPoint(
  x: number,
  y: number,
  z: number,
  cx: number,
  cy: number,
  radiusPx: number,
  cosY: number,
  sinY: number,
  cosX: number,
  sinX: number,
) {
  const x1 = x * cosY + z * sinY
  const z1 = -x * sinY + z * cosY
  const y2 = y * cosX - z1 * sinX
  const z2 = y * sinX + z1 * cosX

  const focal = 3.2
  const scale = focal / (focal - z2)
  return {
    sx: cx + x1 * radiusPx * scale,
    sy: cy + y2 * radiusPx * scale,
    z: z2,
    scale,
  }
}

function drawFrame(now: number) {
  const canvas = canvasRef.value
  if (!canvas) return
  const ctx = canvas.getContext('2d')
  if (!ctx) return

  const dt = lastFrameTime ? Math.min(0.05, (now - lastFrameTime) / 1000) : 0.016
  lastFrameTime = now

  const cx = width * 0.5 + parallaxX * 10
  const cy = height * 0.575 + parallaxY * 8
  const sphereR = Math.min(width * 0.33, height * 0.36, 318)

  // 更新指针所在的区域（球体内部 vs 边缘与全屏外围颗粒场）
  if (pointer.active) {
    const distNorm = Math.hypot(pointer.x - cx, pointer.y - cy) / Math.max(1, sphereR)
    pointer.zone = distNorm < 0.78 ? 'interior' : 'edge'
  } else {
    pointer.zone = 'outside'
  }

  // 根据悬停区域调节旋转节奏：悬停球体内部或标签时轻缓减速，便于细看与点击关联数据
  const targetAutoSpeed =
    hoveredSignalIdx.value != null
      ? 0.00028
      : pointer.zone === 'interior'
        ? 0.00052
        : 0.00145

  if (!props.reducedMotion) {
    if (!isDragging) {
      // 松手后保留丝滑拖拽惯性并逐渐阻尼回归舒缓自转
      velY += (targetAutoSpeed - velY) * Math.min(1, dt * 2.2)
      velX *= Math.pow(0.14, dt)
      rotY += velY * (dt * 60)
      rotX = Math.max(-0.58, Math.min(0.58, rotX + velX * (dt * 60)))
      rotX += (0.06 - rotX) * Math.min(1, dt * 0.38)
    }
    const targetPX = pointer.active ? (pointer.x / Math.max(1, width) - 0.5) * 2 : 0
    const targetPY = pointer.active ? (pointer.y / Math.max(1, height) - 0.5) * 2 : 0
    parallaxX += (targetPX - parallaxX) * Math.min(1, dt * 3.5)
    parallaxY += (targetPY - parallaxY) * Math.min(1, dt * 3.5)
  }

  // 同步底层环境辉光位置与大小
  const glowDiameter = sphereR * 1.98
  glowStyle.value = {
    width: `${glowDiameter.toFixed(1)}px`,
    height: `${glowDiameter.toFixed(1)}px`,
    transform: `translate3d(${(cx - glowDiameter / 2).toFixed(1)}px, ${(cy - glowDiameter / 2).toFixed(1)}px, 0)`,
  }

  const isLight = props.theme === 'light'
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
  ctx.clearRect(0, 0, width, height)

  const cosY = Math.cos(rotY)
  const sinY = Math.sin(rotY)
  const cosX = Math.cos(rotX + parallaxY * 0.04)
  const sinX = Math.sin(rotX + parallaxY * 0.04)

  // 1a. 全屏铺满的极细星尘背景颗粒（越远离球心越细微轻柔；光标滑过边缘与屏幕四周时同步点亮为深珊瑚红）
  const edgeActive = pointer.active && pointer.zone === 'edge'
  const edgeRadiusPx = Math.max(96, sphereR * 0.36)
  const tSec = now * 0.001
  const maxCornerDist = Math.hypot(width * 0.5, height * 0.5) || 1

  for (let i = 0; i < geometry.ambientGrains.length; i++) {
    const ag = geometry.ambientGrains[i]!
    const driftX = props.reducedMotion ? 0 : Math.sin(tSec * ag.driftSpeed + ag.driftPhase) * 2.2
    const driftY = props.reducedMotion ? 0 : Math.cos(tSec * ag.driftSpeed * 0.85 + ag.driftPhase) * 1.8
    let gx = ag.nx * width + parallaxX * 5 + driftX
    let gy = ag.ny * height + parallaxY * 4 + driftY

    const distFromCenter = Math.hypot(gx - cx, gy - cy)
    // 跳过球心高密度核心，避免与中心大粒子重叠杂乱
    if (distFromCenter < sphereR * 0.88) continue

    let targetHeat = 0
    let targetOffX = 0
    let targetOffY = 0
    if (edgeActive) {
      const dx = gx - pointer.x
      const dy = gy - pointer.y
      const dist = Math.hypot(dx, dy)
      if (dist < edgeRadiusPx) {
        const proximity = 1 - dist / edgeRadiusPx
        targetHeat = proximity * proximity * 1.15
        if (!props.reducedMotion && dist > 0.5) {
          const push = proximity * 8.5
          targetOffX = (dx / dist) * push - (dy / dist) * push * 0.22
          targetOffY = (dy / dist) * push + (dx / dist) * push * 0.22
        }
      }
    }

    const heatLerp = targetHeat > ag.heat ? Math.min(1, dt * 14) : Math.min(1, dt * 4.5)
    ag.heat += (Math.min(1, targetHeat) - ag.heat) * heatLerp
    const offLerp = Math.min(1, dt * 7.5)
    ag.offX += (targetOffX - ag.offX) * offLerp
    ag.offY += (targetOffY - ag.offY) * offLerp

    gx += ag.offX
    gy += ag.offY

    // 距离球心越远，颗粒略微更小且更柔和，确保四周细密但不喧宾夺主
    const distRatio = Math.min(1, Math.max(0, (distFromCenter - sphereR * 0.9) / Math.max(1, maxCornerDist - sphereR * 0.8)))
    const size = Math.min(1.15, ag.size * (1 - distRatio * 0.25) * (1 + ag.heat * 0.28))
    const baseA = ag.baseAlpha * (1 - distRatio * 0.24)
    const alpha = Math.min(0.92, baseA + ag.heat * (isLight ? 0.72 : 0.78))

    const rCol = isLight ? Math.round(238 + (242 - 238) * ag.heat) : Math.round(244 + (255 - 244) * ag.heat)
    const gCol = isLight ? Math.round(146 + (85 - 146) * ag.heat) : Math.round(146 + (102 - 146) * ag.heat)
    const bCol = isLight ? Math.round(124 + (51 - 124) * ag.heat) : Math.round(124 + (72 - 124) * ag.heat)

    ctx.fillStyle = `rgba(${rCol}, ${gCol}, ${bCol}, ${alpha.toFixed(3)})`
    ctx.beginPath()
    ctx.arc(gx, gy, size, 0, Math.PI * 2)
    ctx.fill()
  }

  // 1b. 紧邻球缘的 3D 散射细颗粒带（悬停球体边缘时：光标周边微粒瞬间点亮为深珊瑚红 #f25533 并带轻柔涟漪扰动）
  for (let i = 0; i < geometry.grains.length; i++) {
    const g = geometry.grains[i]!
    const p = projectPoint(g.x, g.y, g.z, cx, cy, sphereR, cosY, sinY, cosX, sinX)
    const drift = props.reducedMotion ? 0 : Math.sin(tSec * 0.9 + g.driftPhase) * 1.4
    let gx = p.sx + drift
    let gy = p.sy + Math.cos(tSec * 0.8 + g.driftPhase) * 1.2

    // 计算边缘悬停交互能量（仅当光标落于边缘/外围带时触发强烈点亮与外推涟漪）
    let targetHeat = 0
    let targetOffX = 0
    let targetOffY = 0
    if (edgeActive) {
      const dx = gx - pointer.x
      const dy = gy - pointer.y
      const dist = Math.hypot(dx, dy)
      if (dist < edgeRadiusPx) {
        const proximity = 1 - dist / edgeRadiusPx
        targetHeat = proximity * proximity * 1.15
        if (!props.reducedMotion && dist > 0.5) {
          const push = proximity * 9.5
          // 轻微径向外扩 + 微切向旋动，仿佛手指拂过细沙星尘
          targetOffX = (dx / dist) * push - (dy / dist) * push * 0.24
          targetOffY = (dy / dist) * push + (dx / dist) * push * 0.24
        }
      }
    }

    const heatLerp = targetHeat > g.heat ? Math.min(1, dt * 14) : Math.min(1, dt * 4.5)
    g.heat += (Math.min(1, targetHeat) - g.heat) * heatLerp
    const offLerp = Math.min(1, dt * 7.5)
    g.offX += (targetOffX - g.offX) * offLerp
    g.offY += (targetOffY - g.offY) * offLerp

    gx += g.offX
    gy += g.offY

    const depthFade = Math.max(0.18, (p.z + 1.4) / 2.6)
    const alpha = Math.min(0.95, g.baseAlpha * depthFade + g.heat * (isLight ? 0.78 : 0.84))
    // 严格限制外围微粒上限（<= 1.35px），保证明显小于中心球体主节点
    const size = Math.min(1.35, g.size * (0.86 + p.scale * 0.14) * (1 + g.heat * 0.28))

    // 静息时为浅暖珊瑚尘，悬停点亮后过渡到 incident.io 标志性的饱和珊瑚红 #f25533
    const rCol = isLight ? Math.round(240 + (242 - 240) * g.heat) : Math.round(246 + (255 - 246) * g.heat)
    const gCol = isLight ? Math.round(148 + (85 - 148) * g.heat) : Math.round(148 + (102 - 148) * g.heat)
    const bCol = isLight ? Math.round(126 + (51 - 126) * g.heat) : Math.round(124 + (72 - 124) * g.heat)

    ctx.fillStyle = `rgba(${rCol}, ${gCol}, ${bCol}, ${alpha.toFixed(3)})`
    ctx.beginPath()
    ctx.arc(gx, gy, size, 0, Math.PI * 2)
    ctx.fill()
  }

  // 2. 投影所有聚落节点与球壳珠子（悬停球体内部时，光标附近节点产生柔和引力聚拢与微光）
  const interiorActive = pointer.active && pointer.zone === 'interior'
  const interiorRadiusPx = Math.max(115, sphereR * 0.42)
  const projected = geometry.nodes.map((node, index) => {
    const base = projectPoint(node.x, node.y, node.z, cx, cy, sphereR, cosY, sinY, cosX, sinX)
    let targetPullX = 0
    let targetPullY = 0
    let localLens = 0
    if (interiorActive && base.z > -0.15) {
      const dx = pointer.x - base.sx
      const dy = pointer.y - base.sy
      const dist = Math.hypot(dx, dy)
      if (dist < interiorRadiusPx && dist > 1) {
        const proximity = 1 - dist / interiorRadiusPx
        localLens = proximity * proximity
        if (!props.reducedMotion) {
          const pull = proximity * 6.5 * Math.max(0.3, (base.z + 0.3) / 1.3)
          targetPullX = (dx / dist) * pull
          targetPullY = (dy / dist) * pull
        }
      }
    }
    const lerp = Math.min(1, dt * 7)
    node.pullX += (targetPullX - node.pullX) * lerp
    node.pullY += (targetPullY - node.pullY) * lerp
    return {
      index,
      node,
      sx: base.sx + node.pullX,
      sy: base.sy + node.pullY,
      z: base.z,
      scale: base.scale,
      localLens,
    }
  })

  // 3. 绘制柔和球面弧线（二次贝塞尔曲线沿球面微弯；悬停标签或球内时对应关联弧线明亮浮现）
  const activeHoverIdx = hoveredSignalIdx.value
  const activeRelIds = hoveredIdSet.value

  for (let i = 0; i < geometry.edges.length; i++) {
    const edge = geometry.edges[i]!
    const a = projected[edge.a]!
    const b = projected[edge.b]!
    const avgZ = (a.z + b.z) * 0.5
    const depth = Math.max(0, (avgZ + 1.05) / 2.05)

    let isRelationHighlighted = false
    if (activeHoverIdx != null && edge.relationPair) {
      const [u, v] = edge.relationPair
      if (u === activeHoverIdx || v === activeHoverIdx) {
        isRelationHighlighted = true
      }
    }

    const lensBoost = Math.max(a.localLens, b.localLens) * (isLight ? 0.24 : 0.28)
    let alpha = edge.weight * depth * (isLight ? 0.22 : 0.25) + lensBoost
    if (isRelationHighlighted) {
      alpha = Math.min(0.88, Math.max(0.42, alpha * 2.4 + 0.34))
    } else if (activeHoverIdx != null) {
      alpha *= 0.45
    }
    if (alpha < 0.014) continue

    // 计算沿球面外凸的控制点，使连线呈现 incident.io 风格的柔和弧度
    const midX = (a.sx + b.sx) * 0.5
    const midY = (a.sy + b.sy) * 0.5
    const vx = midX - cx
    const vy = midY - cy
    const vLen = Math.hypot(vx, vy) || 1
    const chord = Math.hypot(b.sx - a.sx, b.sy - a.sy)
    const bow = Math.min(44, chord * 0.16)
    const ctrlX = midX + (vx / vLen) * bow
    const ctrlY = midY + (vy / vLen) * bow

    ctx.lineWidth = isRelationHighlighted ? 1.35 : 0.75
    ctx.strokeStyle = isRelationHighlighted
      ? isLight
        ? `rgba(242, 85, 51, ${alpha.toFixed(3)})`
        : `rgba(255, 130, 96, ${alpha.toFixed(3)})`
      : isLight
        ? `rgba(232, 114, 88, ${alpha.toFixed(3)})`
        : `rgba(246, 128, 102, ${alpha.toFixed(3)})`

    ctx.beginPath()
    ctx.moveTo(a.sx, a.sy)
    ctx.quadraticCurveTo(ctrlX, ctrlY, b.sx, b.sy)
    ctx.stroke()
  }

  // 4. 沿真实业务关联弧线滑动的微弱数据脉冲
  if (!props.reducedMotion) {
    for (let i = 0; i < geometry.pulses.length; i++) {
      const pulse = geometry.pulses[i]!
      pulse.t += pulse.speed * dt * pulse.direction
      if (pulse.t > 1 || pulse.t < 0) {
        pulse.t = pulse.direction > 0 ? 0 : 1
      }
      const edge = geometry.edges[pulse.edgeIdx]
      if (!edge) continue
      const a = projected[edge.a]!
      const b = projected[edge.b]!
      const pz = a.z + (b.z - a.z) * pulse.t
      if (pz < -0.1) continue

      const midX = (a.sx + b.sx) * 0.5
      const midY = (a.sy + b.sy) * 0.5
      const vx = midX - cx
      const vy = midY - cy
      const vLen = Math.hypot(vx, vy) || 1
      const bow = Math.min(44, Math.hypot(b.sx - a.sx, b.sy - a.sy) * 0.16)
      const ctrlX = midX + (vx / vLen) * bow
      const ctrlY = midY + (vy / vLen) * bow

      const omt = 1 - pulse.t
      const px = omt * omt * a.sx + 2 * omt * pulse.t * ctrlX + pulse.t * pulse.t * b.sx
      const py = omt * omt * a.sy + 2 * omt * pulse.t * ctrlY + pulse.t * pulse.t * b.sy
      const alpha = Math.sin(pulse.t * Math.PI) * Math.min(1, (pz + 0.4) / 1.1) * 0.85

      ctx.fillStyle = isLight
        ? `rgba(242, 85, 51, ${alpha.toFixed(3)})`
        : `rgba(255, 168, 138, ${alpha.toFixed(3)})`
      ctx.beginPath()
      ctx.arc(px, py, 2.0, 0, Math.PI * 2)
      ctx.fill()
    }
  }

  // 5. 按景深由远及近绘制聚落节点与球壳珠子（无生硬大圆光环，保持原版利落红点 + 深褐点缀）
  const sorted = [...projected].sort((u, v) => u.z - v.z)
  const breath = props.reducedMotion ? 0 : now * 0.0017

  for (let i = 0; i < sorted.length; i++) {
    const { node, sx, sy, z, scale, localLens } = sorted[i]!
    const depth = Math.max(0.14, Math.min(1, (z + 1.15) / 2.05))
    const sig = node.clusterIdx >= 0 ? signals.value[node.clusterIdx] : undefined
    const isClusterFocus = Boolean(activeRelIds && sig && activeRelIds.has(sig.id))
    const isClusterDimmed = Boolean(activeRelIds && !isClusterFocus)

    const pulseBoost = node.clusterIdx >= 0 ? 1 + Math.sin(breath + node.phase) * 0.08 : 1
    const r = node.radius * scale * pulseBoost * (1 + localLens * 0.25 + (isClusterFocus ? 0.18 : 0))
    const focusMul = isClusterFocus ? 1.15 : isClusterDimmed ? 0.42 : 1

    let fill: string
    if (node.tone === 'deep') {
      fill = isLight
        ? `rgba(106, 62, 68, ${Math.min(0.95, depth * 0.88 * focusMul).toFixed(3)})`
        : `rgba(255, 212, 194, ${Math.min(0.9, depth * 0.74 * focusMul).toFixed(3)})`
    } else if (node.tone === 'coral') {
      fill = isLight
        ? `rgba(242, 92, 60, ${Math.min(0.98, (depth * 0.9 + localLens * 0.2) * focusMul).toFixed(3)})`
        : `rgba(250, 112, 80, ${Math.min(0.98, (depth * 0.92 + localLens * 0.2) * focusMul).toFixed(3)})`
    } else {
      fill = isLight
        ? `rgba(246, 152, 130, ${Math.min(0.9, (depth * 0.64 + localLens * 0.25) * focusMul).toFixed(3)})`
        : `rgba(244, 144, 120, ${Math.min(0.86, (depth * 0.54 + localLens * 0.25) * focusMul).toFixed(3)})`
    }

    ctx.fillStyle = fill
    ctx.beginPath()
    ctx.arc(sx, sy, r, 0, Math.PI * 2)
    ctx.fill()
  }

  // 6. 同步 7 个关联市场信号标签的 3D 投影位置、景深渐显与安全区防遮挡
  const nextLabels = projectedLabels.value
  for (let i = 0; i < ANCHOR_COORDS.length; i++) {
    const p = projected[i]!
    const target = nextLabels[i]!
    const rawVis = (p.z - 0.04) / 0.54
    let opacity = Math.max(0, Math.min(1, rawVis))

    // 悬停某节点时，强化它自身与关联节点可见度，柔和退隐无关节点
    if (activeRelIds) {
      const sig = signals.value[i]
      if (sig && activeRelIds.has(sig.id)) {
        opacity = Math.max(opacity, Math.max(0, (p.z + 0.35) / 0.9))
      } else {
        opacity *= 0.35
      }
    }

    // 顶部 CTA 区域与底部场景切换器安全区渐隐，避免文字重叠遮挡
    const dxCenter = Math.abs(p.sx - width * 0.5)
    if (dxCenter < 225 && p.sy < 306) {
      const topClear = Math.max((dxCenter - 155) / 70, (p.sy - 258) / 48)
      opacity *= Math.max(0, Math.min(1, topClear))
    }
    if (dxCenter < 165 && p.sy > height - 98) {
      const bottomClear = Math.max((dxCenter - 115) / 50, (height - 62 - p.sy) / 36)
      opacity *= Math.max(0, Math.min(1, bottomClear))
    }

    target.x = p.sx
    target.y = p.sy
    target.scale = 0.86 + Math.max(0, Math.min(1, (p.z + 0.5) / 1.5)) * 0.18
    target.opacity = opacity
    target.z = p.z
  }
}

function loop(now: number) {
  if (!document.hidden) {
    drawFrame(now)
  } else {
    lastFrameTime = now
  }
  if (!props.reducedMotion) {
    rafId = requestAnimationFrame(loop)
  }
}

function startLoop() {
  cancelAnimationFrame(rafId)
  lastFrameTime = 0
  if (props.reducedMotion) {
    drawFrame(performance.now())
  } else {
    rafId = requestAnimationFrame(loop)
  }
}

function updateCanvasSize() {
  const container = containerRef.value
  const canvas = canvasRef.value
  if (!container || !canvas) return
  const rect = container.getBoundingClientRect()
  width = Math.max(320, rect.width)
  height = Math.max(320, rect.height)
  dpr = Math.min(window.devicePixelRatio || 1, 2)
  canvas.width = Math.round(width * dpr)
  canvas.height = Math.round(height * dpr)
  if (props.reducedMotion) {
    drawFrame(performance.now())
  }
}

function onPointerDown(e: PointerEvent) {
  if ((e.target as HTMLElement | null)?.closest('.nexus-label')) return
  isDragging = true
  lastPointerX = e.clientX
  lastPointerY = e.clientY
  velY = 0
  velX = 0
  containerRef.value?.setPointerCapture(e.pointerId)
}

function onPointerMove(e: PointerEvent) {
  const container = containerRef.value
  if (!container) return
  const rect = container.getBoundingClientRect()
  pointer.active = true
  pointer.x = e.clientX - rect.left
  pointer.y = e.clientY - rect.top

  if (isDragging) {
    const dx = e.clientX - lastPointerX
    const dy = e.clientY - lastPointerY
    lastPointerX = e.clientX
    lastPointerY = e.clientY
    const dRotY = dx * 0.0056
    const dRotX = -dy * 0.0046
    rotY += dRotY
    rotX = Math.max(-0.58, Math.min(0.58, rotX + dRotX))
    velY = dRotY * 0.82
    velX = dRotX * 0.82
    if (props.reducedMotion) {
      drawFrame(performance.now())
    }
  }
}

function onPointerUp(e: PointerEvent) {
  if (!isDragging) return
  isDragging = false
  if (containerRef.value?.hasPointerCapture(e.pointerId)) {
    containerRef.value.releasePointerCapture(e.pointerId)
  }
}

function onPointerLeave() {
  pointer.active = false
  pointer.zone = 'outside'
  if (isDragging) isDragging = false
}

function navigateLabel(to: string) {
  router.push(to)
}

function isSignalHighlighted(sigId: string): boolean {
  return Boolean(hoveredIdSet.value?.has(sigId))
}

onMounted(() => {
  updateCanvasSize()
  if (containerRef.value && typeof ResizeObserver !== 'undefined') {
    resizeObserver = new ResizeObserver(updateCanvasSize)
    resizeObserver.observe(containerRef.value)
  }
  startLoop()

  // 静默拉取 FiReT 实时关联市场信号（指数 ↔ 广度 ↔ 板块 ↔ 成分公司 ↔ 快讯）
  abortController = new AbortController()
  fetchNexusSignals(abortController.signal)
    .then((liveSignals) => {
      signals.value = liveSignals
      geometry = buildSceneGeometry(liveSignals)
      if (props.reducedMotion) {
        drawFrame(performance.now())
      }
    })
    .catch(() => {
      // 网络或后端暂不可用时静默保留默认关联信号，不阻断首页呈现
    })
})

watch(() => props.reducedMotion, () => {
  startLoop()
})

watch(() => props.theme, () => {
  if (props.reducedMotion) {
    drawFrame(performance.now())
  }
})

onBeforeUnmount(() => {
  cancelAnimationFrame(rafId)
  resizeObserver?.disconnect()
  abortController?.abort()
})
</script>

<template>
  <div
    ref="containerRef"
    class="nexus-stage"
    :class="{ 'is-light': theme === 'light', 'is-dragging': isDragging }"
    @pointerdown="onPointerDown"
    @pointermove="onPointerMove"
    @pointerup="onPointerUp"
    @pointercancel="onPointerUp"
    @pointerleave="onPointerLeave"
  >
    <!-- 底层非对称暖金-珊瑚橙环境辉光（复刻 incident.io 立体球体漫射质感） -->
    <div class="nexus-ambient-glow" :style="glowStyle" aria-hidden="true" />

    <canvas ref="canvasRef" class="nexus-canvas" aria-hidden="true" />

    <div class="nexus-labels" aria-label="实时关联市场信号">
      <button
        v-for="item in projectedLabels"
        :key="item.signal.id"
        type="button"
        class="nexus-label"
        :class="{
          'is-hovered': hoveredSignalIdx === item.idx,
          'is-related': hoveredSignalIdx !== item.idx && isSignalHighlighted(item.signal.id),
        }"
        :style="{
          transform: `translate3d(${item.x.toFixed(1)}px, ${item.y.toFixed(1)}px, 0) translate(-50%, -50%) scale(${item.scale.toFixed(3)})`,
          opacity: item.opacity.toFixed(3),
          pointerEvents: item.opacity > 0.32 ? 'auto' : 'none',
          zIndex: hoveredSignalIdx === item.idx ? 60 : Math.round((item.z + 2) * 10),
        }"
        :tabindex="item.opacity > 0.32 ? 0 : -1"
        @mouseenter="hoveredSignalIdx = item.idx"
        @mouseleave="hoveredSignalIdx = null"
        @focus="hoveredSignalIdx = item.idx"
        @blur="hoveredSignalIdx = null"
        @click="navigateLabel(item.signal.to)"
      >
        <span class="nexus-label-l1">{{ item.signal.line1 }}</span>
        <span class="nexus-label-l2" :class="`dir-${item.signal.direction}`">{{ item.signal.line2 }}</span>
        <span v-if="hoveredSignalIdx === item.idx" class="nexus-label-rel">
          {{ item.signal.relationHint }}
        </span>
      </button>
    </div>
  </div>
</template>

<style scoped>
.nexus-stage {
  position: absolute;
  inset: 0;
  z-index: 0;
  overflow: hidden;
  cursor: grab;
  user-select: none;
}

.nexus-stage.is-dragging {
  cursor: grabbing;
}

.nexus-ambient-glow {
  position: absolute;
  top: 0;
  left: 0;
  border-radius: 9999px;
  pointer-events: none;
  filter: blur(36px);
  opacity: 0.28;
  background: radial-gradient(
    98.54% 85.36% at 46.23% 18.66%,
    rgba(241, 205, 152, 0.24) 10%,
    rgba(242, 85, 51, 0.38) 68%,
    rgba(242, 85, 51, 0.72) 100%
  );
  will-change: transform;
}

.nexus-stage.is-light .nexus-ambient-glow {
  mix-blend-mode: multiply;
  opacity: 0.24;
  background: radial-gradient(
    98.54% 85.36% at 46.23% 18.66%,
    rgba(241, 205, 152, 0.32) 10%,
    rgba(242, 85, 51, 0.42) 70%,
    #f25533 100%
  );
}

.nexus-canvas {
  position: relative;
  z-index: 1;
  display: block;
  width: 100%;
  height: 100%;
  pointer-events: none;
}

.nexus-labels {
  position: absolute;
  inset: 0;
  z-index: 2;
  pointer-events: none;
}

.nexus-label {
  position: absolute;
  top: 0;
  left: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 1px;
  padding: 5px 10px;
  border: 0;
  border-radius: 10px;
  background: transparent;
  color: #f8fafc;
  font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Microsoft YaHei", sans-serif;
  text-align: center;
  line-height: 1.24;
  white-space: nowrap;
  cursor: pointer;
  user-select: none;
  will-change: transform, opacity;
  transition: background-color 160ms ease, color 160ms ease;
}

.nexus-label-l1 {
  font-size: 13.5px;
  font-weight: 650;
  letter-spacing: -0.01em;
}

.nexus-label-l2 {
  font-size: 12px;
  font-weight: 550;
  font-variant-numeric: tabular-nums;
  color: rgba(248, 250, 252, 0.78);
}

.nexus-label-l2.dir-up {
  color: var(--color-up, #f23645);
}

.nexus-label-l2.dir-down {
  color: var(--color-down, #089981);
}

.nexus-label-rel {
  margin-top: 3px;
  padding: 2px 8px;
  border-radius: 999px;
  background: rgba(20, 20, 24, 0.78);
  border: 1px solid rgba(255, 255, 255, 0.14);
  color: rgba(255, 255, 255, 0.88);
  font-size: 11px;
  font-weight: 500;
  backdrop-filter: blur(8px);
}

.nexus-label.is-hovered {
  background: rgba(242, 85, 51, 0.14);
}

.nexus-label.is-related .nexus-label-l1 {
  color: #ff9c82;
}

.nexus-stage.is-light .nexus-label {
  color: #1c1917;
  text-shadow: 0 1px 10px rgba(255, 255, 255, 0.92);
}

.nexus-stage.is-light .nexus-label-l2 {
  color: #57534e;
}

.nexus-stage.is-light .nexus-label-l2.dir-up {
  color: var(--color-up, #e11d48);
}

.nexus-stage.is-light .nexus-label-l2.dir-down {
  color: var(--color-down, #059669);
}

.nexus-stage.is-light .nexus-label-rel {
  background: rgba(255, 255, 255, 0.9);
  border: 1px solid rgba(242, 85, 51, 0.22);
  color: #9a3412;
  box-shadow: 0 4px 12px rgba(242, 85, 51, 0.1);
}

.nexus-stage.is-light .nexus-label.is-hovered {
  background: rgba(242, 85, 51, 0.08);
}

.nexus-stage.is-light .nexus-label.is-related .nexus-label-l1 {
  color: #c2410c;
}

@media (max-width: 640px) {
  .nexus-label-l1 {
    font-size: 12px;
  }
  .nexus-label-l2 {
    font-size: 11px;
  }
}
</style>
