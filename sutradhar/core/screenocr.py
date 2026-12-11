"""Find paragraphs of text on a screenshot, with the colours needed to paint a translation over them."""
from __future__ import annotations

import os
import re
import shutil
from dataclasses import dataclass


@dataclass
class Block:
    x: int
    y: int
    w: int
    h: int
    text: str
    bg: tuple[int, int, int]
    fg: tuple[int, int, int]


def tesseract():
    try:
        import pytesseract
    except ImportError:
        return None, ""
    exe = shutil.which("tesseract") or next((p for p in (r"C:\Program Files\Tesseract-OCR\tesseract.exe",
                                                         r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe") if os.path.exists(p)), None)
    if not exe:
        return None, ""
    pytesseract.pytesseract.tesseract_cmd = exe
    try:
        have = set(pytesseract.get_languages(config=""))
    except Exception:
        have = {"eng"}
    return pytesseract, "+".join(l for l in ("eng", "hin", "mar") if l in have) or "eng"


def check_ocr():
    """Read a generated English sample with the same OCR setup as screen translation."""
    from PIL import Image, ImageDraw, ImageFont

    pt, langs = tesseract()
    if not pt:
        raise RuntimeError("Tesseract was not found. Run setup_translation.bat.")
    sample = Image.new("RGB", (550, 90), "white")
    ImageDraw.Draw(sample).text((12, 12), "Screen check", fill="black", font=ImageFont.load_default(size=42))
    result = pt.image_to_string(sample, lang=langs, config="--psm 7", timeout=10)
    if "screen" not in result.casefold():
        raise RuntimeError("OCR could not read the sample. Check the English language data.")
    return langs


def _sample_colors(img, x, y, w, h):
    """Background = median colour just outside the box; text = the pixel colour farthest from it."""
    from PIL import ImageStat
    W, H = img.size
    pad = 3
    x0, y0, x1, y1 = max(0, x - pad), max(0, y - pad), min(W, x + w + pad), min(H, y + h + pad)
    ring = []
    for box in ((x0, y0, x1, y0 + pad), (x0, y1 - pad, x1, y1), (x0, y0, x0 + pad, y1), (x1 - pad, y0, x1, y1)):
        if box[2] > box[0] and box[3] > box[1]:
            ring.append(ImageStat.Stat(img.crop(box)).median)
    bg = tuple(int(sum(c[i] for c in ring) / len(ring)) for i in range(3)) if ring else (255, 255, 255)
    import numpy as np
    arr = np.asarray(img.crop((x, y, min(W, x + w), min(H, y + h))).convert("RGB"), dtype=np.int32).reshape(-1, 3)
    dist = ((arr - np.array(bg)) ** 2).sum(axis=1)
    k = int(dist.argmax())
    far, best = tuple(int(v) for v in arr[k]), int(dist[k])
    lum = 0.299 * bg[0] + 0.587 * bg[1] + 0.114 * bg[2]
    fg = far if far and best > 60 ** 2 else ((20, 20, 20) if lum > 140 else (240, 240, 240))
    if abs((0.299 * fg[0] + 0.587 * fg[1] + 0.114 * fg[2]) - lum) < 70:        # guarantee legible contrast
        fg = (15, 15, 15) if lum > 140 else (245, 245, 245)
    return bg, tuple(int(v) for v in fg)


def split_layout_groups(words):
    """Split a Tesseract paragraph across big horizontal gutters, then join aligned lines."""
    from statistics import median
    by_line = {}
    for word in words:
        by_line.setdefault(word[0], []).append(word)
    segments = []
    for line in by_line.values():
        current = []
        height = max(1, median(w[4] for w in line))
        for word in sorted(line, key=lambda w: w[1]):
            if current and word[1] - (current[-1][1] + current[-1][3]) > max(30, height * 2.5):
                segments.append(current)
                current = []
            current.append(word)
        if current:
            segments.append(current)
    groups = []
    for segment in sorted(segments, key=lambda ws: (min(w[2] for w in ws), min(w[1] for w in ws))):
        x0 = min(w[1] for w in segment); x1 = max(w[1] + w[3] for w in segment)
        y0 = min(w[2] for w in segment); y1 = max(w[2] + w[4] for w in segment)
        best = None
        for i, (group, gx0, gx1, gy1) in enumerate(groups):
            overlap = min(x1, gx1) - max(x0, gx0)
            height = max(1, y1-y0)
            if -height*0.25 <= y0-gy1 <= height*1.8 and (abs(x0-gx0) <= height*1.5 or overlap > 0.65 * min(x1-x0, gx1-gx0)):
                best = i
                break
        if best is None:
            groups.append((segment, x0, x1, y1))
        else:
            group, gx0, gx1, _ = groups[best]
            groups[best] = (group + segment, min(gx0,x0), max(gx1,x1), y1)
    return [group[0] for group in groups]


def find_blocks(img, target_script_is_devanagari: bool = False, max_blocks: int = 120, psm: int = 3) -> list[Block]:
    pt, langs = tesseract()
    if pt is None:
        raise RuntimeError("tesseract")
    img = img.convert("RGB")
    data = pt.image_to_data(img, lang=langs, config=f"--psm {psm}", output_type=pt.Output.DICT, timeout=12)
    groups: dict[tuple, list] = {}
    for i, word in enumerate(data["text"]):
        if not word.strip() or float(data["conf"][i]) < 45:
            continue
        key = (data["block_num"][i], data["par_num"][i])
        groups.setdefault(key, []).append((data["line_num"][i], data["left"][i], data["top"][i], data["width"][i], data["height"][i], word))
    blocks = []
    for words in (part for words in groups.values() for part in split_layout_groups(words)):
        lines: dict[int, list] = {}
        for ln, x, y, w, h, t in words:
            lines.setdefault(ln, []).append((x, t))
        text = " ".join(" ".join(t for _, t in sorted(ws)) for _, ws in sorted(lines.items())).strip()
        letters = len(re.findall(r"[^\W\d_]", text))
        if len(text) < 3 or letters < max(2, len(text) * 0.45):
            continue
        if target_script_is_devanagari and len(re.findall(r"[\u0900-\u097f]", text)) > len(text) * 0.5:
            continue
        x0, y0 = min(w[1] for w in words), min(w[2] for w in words)
        x1, y1 = max(w[1] + w[3] for w in words), max(w[2] + w[4] for w in words)
        if (x1 - x0) < 18 or (y1 - y0) < 8:
            continue
        bg, fg = _sample_colors(img, x0, y0, x1 - x0, y1 - y0)
        blocks.append(Block(x0, y0, x1 - x0, y1 - y0, text, bg, fg))
    blocks.sort(key=lambda b: -b.w * b.h)
    return blocks[:max_blocks]
