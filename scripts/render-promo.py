"""使用真实界面截图生成 FiReT 中英双语演示视频。"""

from pathlib import Path
from functools import lru_cache
import math
import subprocess

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps
import imageio_ffmpeg

ROOT = Path(__file__).resolve().parents[1]
MEDIA = ROOT / "docs" / "media"
W, H, FPS = 1280, 720, 24
FONT = Path("C:/Windows/Fonts/msyh.ttc")
BOLD = Path("C:/Windows/Fonts/msyhbd.ttc")

# 每段字幕与对应的真实页面保持一致。
SCENES = [
    ("market.png", "市场总览", "Market overview",
     "从主要指数与走势，快速浏览市场表现。", "Explore major indices and market movements."),
    ("stock.png", "股票研究", "Stock research",
     "查看个股行情、多个时间区间与财务入口。", "Review stock prices, time ranges and financials."),
    ("news.png", "新闻追踪", "News monitoring",
     "浏览新闻流，查看来源与事件详情。", "Browse the news feed and inspect event details."),
    ("assistant.png", "AI 研究助手", "AI research assistant",
     "在股票页面开启助手，选择研究问题。", "Open the assistant in context and choose a research question."),
]


@lru_cache(maxsize=None)
def font(size, bold=False):
    """加载支持中文的字体。"""
    return ImageFont.truetype(str(BOLD if bold else FONT), size)


def background():
    """绘制统一的深蓝色演示背景。"""
    base = Image.new("RGB", (W, H))
    draw = ImageDraw.Draw(base)
    for y in range(H):
        t = y / H
        draw.line((0, y, W, y), fill=(int(10 + 7 * t), int(19 + 9 * t), int(35 + 13 * t)))
    glow = Image.new("RGBA", (W, H))
    ImageDraw.Draw(glow).ellipse((660, -380, 1510, 410), fill=(42, 103, 235, 95))
    return Image.alpha_composite(base.convert("RGBA"), glow.filter(ImageFilter.GaussianBlur(110)))


@lru_cache(maxsize=None)
def window_layers(box):
    """缓存固定窗口的阴影和圆角蒙版。"""
    x, y, width, height = box
    shadow = Image.new("RGBA", (W, H))
    ImageDraw.Draw(shadow).rounded_rectangle(
        (x - 3, y + 8, x + width + 3, y + height + 12), 17, fill=(0, 0, 0, 125))
    mask = Image.new("L", (width, height))
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, width - 1, height - 1), 12, fill=255)
    return shadow.filter(ImageFilter.GaussianBlur(14)), mask


def framed(base, source, box):
    """将截图放入带圆角和阴影的窗口。"""
    x, y, width, height = box
    shadow, mask = window_layers(box)
    base.alpha_composite(shadow)
    base.paste(source.resize((width, height), Image.Resampling.LANCZOS), (x, y), mask)
    ImageDraw.Draw(base).rounded_rectangle(
        (x, y, x + width - 1, y + height - 1), 12, outline=(115, 147, 195, 125), width=1)


def hero(bg, screenshot, ending=False):
    """绘制片头和片尾的品牌画面。"""
    frame = bg.copy()
    draw = ImageDraw.Draw(frame)
    draw.text((70, 52), "FiReT", font=font(38, True), fill="#ffffff")
    draw.text((72, 108), "FINANCIAL RESEARCH WORKSPACE", font=font(14), fill="#9eb6e5")
    framed(frame, screenshot, (536, 210, 675, 341))
    draw = ImageDraw.Draw(frame)
    draw.text((70, 222), "从市场全景", font=font(53, True), fill="#ffffff")
    draw.text((70, 292), "到智能研究", font=font(53, True), fill="#82aaff")
    draw.text((73, 394), "金融研究工作台", font=font(25), fill="#c8d7ef")
    draw.text((73, 435), "Financial research workspace", font=font(18), fill="#a6b9db")
    draw.line((72, 630, 1208, 630), fill="#344767", width=1)
    draw.text((73, 652), "FiReT  /  产品演示" if not ending else "FiReT  /  探索研究工作流",
              font=font(20), fill="#e5edff")
    draw.text((900, 655), "PRODUCT TOUR", font=font(15), fill="#a6b9db")
    return frame


def scene_frame(bg, screenshot, index, progress):
    """在固定窗口内缓慢推进画面并显示双语说明。"""
    _, zh, en, caption_zh, caption_en = SCENES[index]
    frame = bg.copy()
    draw = ImageDraw.Draw(frame)
    draw.text((72, 21), "FiReT", font=font(24, True), fill="#ffffff")
    draw.text((172, 24), f"/  0{index + 1}  {zh}", font=font(21, True), fill="#c9dbff")
    draw.text((935, 26), en.upper(), font=font(14), fill="#a6b9db")
    # 裁切中心随时间保持稳定，避免窗口边缘发生跳动。
    zoom = 1 + 0.025 * (0.5 - 0.5 * math.cos(math.pi * progress))
    sw, sh = screenshot.size
    crop_w, crop_h = sw / zoom, sh / zoom
    crop = screenshot.crop(((sw - crop_w) / 2, (sh - crop_h) / 2,
                            (sw + crop_w) / 2, (sh + crop_h) / 2))
    framed(frame, crop, (100, 68, 1080, 546))
    draw = ImageDraw.Draw(frame)
    draw.text((100, 630), caption_zh, font=font(21, True), fill="#ffffff")
    draw.text((100, 662), caption_en, font=font(16), fill="#b8cbee")
    draw.line((100, 705, 1180, 705), fill="#344767", width=2)
    draw.line((100, 705, 100 + 1080 * (index + progress) / len(SCENES), 705),
              fill="#719bff", width=2)
    return frame


def main():
    """输出封面、双语字幕文件及 H.264 视频。"""
    screenshots = [Image.open(MEDIA / item[0]).convert("RGB").resize((1400, 708), Image.Resampling.LANCZOS)
                   for item in SCENES]
    bg = background()
    cover = hero(bg, screenshots[0])
    ending = hero(bg, screenshots[0], ending=True)
    cover.convert("RGB").save(MEDIA / "firet-cover.png")
    durations = [3.5, 5.5, 5.5, 5.5, 5.5, 3.5]
    captions = [("FiReT · 金融研究工作台", "FiReT · Financial research workspace")]
    captions += [(s[3], s[4]) for s in SCENES]
    captions += [("探索 FiReT 研究工作流。", "Explore the FiReT research workflow.")]

    def stamp(seconds):
        ms = round(seconds * 1000)
        return f"{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02},{ms % 1000:03}"

    entries, time = [], 0
    for i, (duration, (zh, en)) in enumerate(zip(durations, captions), 1):
        entries.append(f"{i}\n{stamp(time)} --> {stamp(time + duration)}\n{zh}\n{en}\n")
        time += duration
    (MEDIA / "firet-overview.srt").write_text("\n".join(entries), encoding="utf-8")

    command = [imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error",
               "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
               "-r", str(FPS), "-i", "-", "-an", "-c:v", "libx264",
               "-preset", "fast", "-crf", "22", "-pix_fmt", "yuv420p",
               "-movflags", "+faststart", str(MEDIA / "firet-overview.mp4")]
    process = subprocess.Popen(command, stdin=subprocess.PIPE)
    previous = None
    try:
        for part, duration in enumerate(durations):
            count = round(duration * FPS)
            for n in range(count):
                progress = n / max(1, count - 1)
                if part == 0 or part == 5:
                    frame = (cover if part == 0 else ending).copy()
                else:
                    frame = scene_frame(bg, screenshots[part - 1], part - 1, progress)
                # 切换时使用短交叉淡入，保留上一段末帧。
                if previous is not None and n < 10:
                    t = n / 10
                    frame = Image.blend(previous, frame, t * t * (3 - 2 * t))
                process.stdin.write(frame.convert("RGB").tobytes())
            previous = frame
            print(f"已完成第 {part + 1} 段", flush=True)
    finally:
        process.stdin.close()
        if process.wait() != 0:
            raise RuntimeError("视频编码失败")


if __name__ == "__main__":
    main()
