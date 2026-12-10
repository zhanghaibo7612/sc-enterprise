# -*- coding: utf-8 -*-
"""素材卡片缩略图生成器：把任意类型文件转成 240x140 的 PNG。

原则
----
* 快：只做本地、无网络、无桌面程序调用。CAD 的 eDrawings 快照很慢，
  这里**只读取已有缓存**，绝不触发同步渲染（否则打开素材库会卡住）。
* 稳：任何一步失败都返回 None，由调用方回退到占位图标，不影响列表。
* 缓存：产物写 data/thumbnails/<object_key>.png，源文件没变就不重算。
"""
import os
import io
import time

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
THUMB_DIR = os.path.join(ROOT, "data", "thumbnails")
SNAP_DIR = os.path.join(ROOT, "data", "snapshots")

W, H = 240, 140

# 类型 -> (主色, 辅色, 大字, 小字)
STYLE = {
    "video":    ((34, 43, 64), (62, 82, 122), "▶", "VIDEO"),
    "audio":    ((46, 40, 74), (96, 74, 140), "♫", "AUDIO"),
    "document": ((30, 58, 72), (48, 104, 122), "▤", "DOC"),
    "pdf":      ((70, 36, 40), (130, 62, 66), "PDF", "DOCUMENT"),
    "word":     ((32, 58, 94), (60, 100, 152), "W", "DOCX"),
    "excel":    ((28, 74, 56), (48, 124, 88), "X", "XLSX"),
    "ppt":      ((92, 52, 30), (154, 92, 50), "P", "PPTX"),
    "font":     ((50, 50, 60), (90, 90, 108), "Aa", "FONT"),
    "model":    ((38, 50, 66), (70, 92, 122), "◈", "3D MODEL"),
    "catpart":  ((38, 50, 66), (70, 92, 122), "◈", "CATIA"),
    "other":    ((48, 52, 60), (84, 90, 102), "▣", "FILE"),
}

_EXT_STYLE = {
    "pdf": "pdf", "doc": "word", "docx": "word", "xls": "excel", "xlsx": "excel",
    "ppt": "ppt", "pptx": "ppt", "txt": "document", "md": "document",
    "ttf": "font", "otf": "font", "woff": "font", "woff2": "font",
    "mp4": "video", "mov": "video", "avi": "video", "mkv": "video", "webm": "video",
    "mp3": "audio", "wav": "audio", "flac": "audio", "aac": "audio", "m4a": "audio",
}

CAD_EXT = {"stl", "obj", "gltf", "glb", "ply", "wire", "catpart", "catproduct", "catshape", "prt", "step", "stp", "igs", "iges"}


def _font(size, bold=False):
    # Windows 自带字体，中文回退到微软雅黑
    for p in (r"C:\Windows\Fonts\msyhbd.ttc" if bold else r"C:\Windows\Fonts\msyh.ttc",
              r"C:\Windows\Fonts\arial.ttf"):
        try:
            return ImageFont.truetype(p, size)
        except Exception:
            continue
    return ImageFont.load_default()


def _cache_path(key, mtime):
    safe = (key or "unknown").replace("/", "_").replace("\\", "_")
    return os.path.join(THUMB_DIR, safe + ".%.0f.png" % (mtime or 0))


def _src_mtime(src):
    return int(os.path.getmtime(src)) if src and os.path.exists(src) else 0


def _find_fresh(key, src):
    """找当前源对应的缓存（mtime 一致），避免一份文件多个旧缩略图。"""
    safe = (key or "unknown").replace("/", "_").replace("\\", "_")
    mt = _src_mtime(src)
    p = os.path.join(THUMB_DIR, safe + ".%d.png" % mt)
    if os.path.exists(p):
        return p
    # 清掉同一 key 的旧版本缩略图
    try:
        for f in os.listdir(THUMB_DIR):
            if f.startswith(safe + ".") and f.endswith(".png") and f != os.path.basename(p):
                os.remove(os.path.join(THUMB_DIR, f))
    except Exception:
        pass
    return None


def _save(im, key, src):
    os.makedirs(THUMB_DIR, exist_ok=True)
    p = _cache_path(key, _src_mtime(src))
    im.convert("RGB").save(p, "PNG", optimize=True)
    return p


def _cover(img, size=(W, H)):
    """等比缩放 + 居中裁剪（类似 object-fit: cover）。"""
    img = img.convert("RGB")
    iw, ih = img.size
    tw, th = size
    scale = max(tw / iw, th / ih)
    nw, nh = int(iw * scale + 0.5), int(ih * scale + 0.5)
    img = img.resize((nw, nh), Image.LANCZOS)
    left, top = (nw - tw) // 2, (nh - th) // 2
    return img.crop((left, top, left + tw, top + th))


def _icon(kind, label=""):
    """画一张带渐变背景和类型字样的缩略图。"""
    a, b = STYLE.get(kind, STYLE["other"])[:2]
    big = STYLE.get(kind, STYLE["other"])[2]
    small = STYLE.get(kind, STYLE["other"])[3]
    im = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(im)
    for y in range(H):
        t = y / max(1, H - 1)
        c = tuple(int(a[i] * (1 - t) + b[i] * t) for i in range(3))
        d.line((0, y, W, y), fill=c)
    # 中央圆角卡片
    d.rounded_rectangle((W // 2 - 46, H // 2 - 40, W // 2 + 46, H // 2 + 40),
                        radius=14, fill=(255, 255, 255), outline=(210, 214, 222), width=1)
    fb = _font(40, True)
    fs = _font(11)
    bb = d.textbbox((0, 0), big, font=fb)
    d.text((W // 2 - (bb[2] - bb[0]) / 2, H // 2 - 36), big, font=fb, fill=(48, 96, 156))
    sb = d.textbbox((0, 0), small, font=fs)
    d.text((W // 2 - (sb[2] - sb[0]) / 2, H // 2 + 14), small, font=fs, fill=(110, 118, 132))
    if label:
        d.text((8, H - 18), label[:34], font=_font(10), fill=(230, 234, 240))
    return im


def _kind_of(ext, file_type):
    if ext in CAD_EXT or file_type in ("model", "catpart"):
        return "model"
    if ext in ("png", "jpg", "jpeg", "gif", "bmp", "webp") or file_type == "image":
        return "image"
    if ext == "pdf":
        return "pdf"
    return _EXT_STYLE.get(ext, file_type if file_type in STYLE else "other")


def make_thumbnail(src, key, file_type="", name=""):
    """返回缩略图 PNG 路径；任何情况都尽量返回一张图（失败退化成类型图标）。"""
    try:
        # 优先：浏览器 WebGL 离线渲染出的真实模型图（最接近参考站点的效果）
        safe = (key or "unknown").replace("/", "_").replace("\\", "_")
        rendered = os.path.join(THUMB_DIR, safe + ".render.png")
        if os.path.exists(rendered):
            return rendered
        cached = _find_fresh(key, src)
        if cached:
            return cached
        ext = os.path.splitext(name or src or "")[1].lstrip(".").lower()
        kind = _kind_of(ext, file_type)
        im = None

        if kind == "model":
            # 只取已有 eDrawings 快照，绝不现场渲染（eDrawings 打开一次要几分钟）
            snap = os.path.join(SNAP_DIR, (key or "").replace("/", "_").replace("\\", "_") + ".png")
            if os.path.exists(snap):
                try:
                    candidate = _cover(Image.open(snap))
                    # eDrawings 有时导出纯白/纯渐变空图，这种快照没有辨识度，退回图标
                    small = candidate.resize((24, 14))
                    colors = set(small.getdata())
                    spread = max(max(c) - min(c) for c in zip(*colors)) if len(colors) > 1 else 0
                    # 纯色或接近纯白/纯灰的图不要
                    avg = tuple(sum(c[i] for c in colors) / len(colors) for i in range(3))
                    if len(colors) > 4 and spread > 25 and not all(v > 235 for v in avg):
                        im = candidate
                except Exception:
                    pass
            if im is None:
                im = _icon("model", name)

        elif kind == "image" and src and os.path.exists(src):
            try:
                with Image.open(src) as img:
                    im = _cover(img)
            except Exception:
                pass

        elif kind == "pdf" and src and os.path.exists(src):
            try:
                import fitz  # PyMuPDF
                doc = fitz.open(src)
                pix = doc[0].get_pixmap(matrix=fitz.Matrix(0.6, 0.6), alpha=False)
                im = _cover(Image.open(io.BytesIO(pix.tobytes("png"))))
                doc.close()
            except Exception:
                pass

        if im is None:
            im = _icon(kind, name)

        return _save(im, key, src)
    except Exception:
        # 兜底：写一个通用图标，保证接口永远有图可回
        try:
            return _save(_icon("other", name), key, None)
        except Exception:
            return None
