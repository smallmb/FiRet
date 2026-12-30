// 连接鲨鱼运动模拟与逐格渲染器，并管理动画循环和指针交互。
import { AsciiRenderer } from "./renderer.js";
import { World, type SharkSpec } from "./world.js";
const STEP = 1 / 60;
const MAX_STEPS = 4;
export class OceanEngine {
    private world: World;
    private renderer: AsciiRenderer;
    private raf = 0;
    private last = 0;
    private acc = 0;
    private visible = true;
    private reducedMotion: MediaQueryList;
    private appReducedMotion = false;
    private resizeObserver: ResizeObserver;
    private intersectionObserver: IntersectionObserver;
    private disposed = false;
    constructor(private canvas: HTMLCanvasElement, sharks?: SharkSpec[]) {
        this.world = new World(sharks);
        const initialTheme = document.documentElement.dataset.theme === "light" ? "light" : "dark";
        this.appReducedMotion = document.documentElement.dataset.reducedMotion === "true";
        this.renderer = new AsciiRenderer(canvas, initialTheme);
        this.renderer.setFontFamily(getComputedStyle(canvas).fontFamily);
        this.reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
        this.resizeObserver = new ResizeObserver(() => this.resize());
        this.resizeObserver.observe(canvas);
        this.intersectionObserver = new IntersectionObserver(([entry]) => {
            this.visible = entry.isIntersecting;
            this.schedule();
        });
        this.intersectionObserver.observe(canvas);
        this.reducedMotion.addEventListener("change", this.onMotionPreference);
        window.addEventListener("pointermove", this.onPointerMove, { passive: true });
        window.addEventListener("pointerdown", this.onPointerDown, { passive: true });
        document.documentElement.addEventListener("pointerleave", this.onPointerLeave);
        window.addEventListener("blur", this.onPointerLeave);
        this.resize();
        document.fonts?.load(`600 16px ${getComputedStyle(canvas).fontFamily}`).then(() => {
            if (!this.disposed)
                this.renderer.render(this.world, STEP);
        });
        this.schedule();
    }
    setTheme(theme: "dark" | "light") {
        this.renderer.setTheme(theme);
        if (!this.disposed)
            this.renderer.render(this.world, STEP);
    }
    setReducedMotion(enabled: boolean) {
        if (this.appReducedMotion === enabled)
            return;
        this.appReducedMotion = enabled;
        this.schedule();
    }
    private isReducedMotion() {
        return this.appReducedMotion || this.reducedMotion.matches;
    }
    destroy() {
        this.disposed = true;
        cancelAnimationFrame(this.raf);
        this.resizeObserver.disconnect();
        this.intersectionObserver.disconnect();
        this.reducedMotion.removeEventListener("change", this.onMotionPreference);
        window.removeEventListener("pointermove", this.onPointerMove);
        window.removeEventListener("pointerdown", this.onPointerDown);
        document.documentElement.removeEventListener("pointerleave", this.onPointerLeave);
        window.removeEventListener("blur", this.onPointerLeave);
    }
    private resize() {
        const rect = this.canvas.getBoundingClientRect();
        if (rect.width < 1 || rect.height < 1)
            return;
        // 限制最大渲染倍率，避免高分屏 2x/3x 下每帧 ASCII 像素填充量暴涨导致掉帧。
        const dpr = Math.min(window.devicePixelRatio || 1, 1.5);
        this.renderer.resize(rect.width, rect.height, dpr);
        this.world.resize(rect.width, rect.height, this.renderer.cellWidth, this.renderer.cellHeight);
        this.renderer.render(this.world, STEP);
    }
    private schedule() {
        cancelAnimationFrame(this.raf);
        this.raf = 0;
        if (this.disposed || !this.visible)
            return;
        if (this.isReducedMotion()) {
            this.world.pointer.active = false;
            this.renderer.render(this.world, 0);
            return;
        }
        this.last = performance.now();
        this.raf = requestAnimationFrame(this.frame);
    }
    private frame = (now: number) => {
        if (this.disposed || !this.visible || this.isReducedMotion()) {
            this.raf = 0;
            return;
        }
        const dt = Math.min(0.1, (now - this.last) / 1000);
        this.last = now;
        this.acc += dt;
        let steps = 0;
        while (this.acc >= STEP && steps < MAX_STEPS) {
            this.world.step(STEP);
            this.acc -= STEP;
            steps++;
        }
        if (steps === MAX_STEPS)
            this.acc = 0;
        this.renderer.render(this.world, dt);
        this.raf = requestAnimationFrame(this.frame);
    };
    private onMotionPreference = () => {
        this.schedule();
    };
    private toLocal(e: PointerEvent) {
        const rect = this.canvas.getBoundingClientRect();
        const x = e.clientX - rect.left;
        const y = e.clientY - rect.top;
        const inside = x >= 0 && y >= 0 && x <= rect.width && y <= rect.height;
        return { x, y, inside };
    }
    private onPointerMove = (e: PointerEvent) => {
        if (this.isReducedMotion())
            return;
        const { x, y, inside } = this.toLocal(e);
        const p = this.world.pointer;
        p.x = x;
        p.y = y;
        p.active = inside && e.pointerType !== "touch";
    };
    private onPointerDown = (e: PointerEvent) => {
        const { x, y, inside } = this.toLocal(e);
        if (inside && !this.isReducedMotion())
            this.world.splash(x, y);
    };
    private onPointerLeave = () => {
        this.world.pointer.active = false;
    };
}
