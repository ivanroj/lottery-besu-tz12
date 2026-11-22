"""Отрисовка вывода терминала (реальных журналов из docs/build/logs) в изображения для отчётов."""
import pathlib
import re

from PIL import Image, ImageDraw, ImageFont

ROOT = pathlib.Path(__file__).resolve().parents[2]
LOGS = ROOT / "docs" / "build" / "logs"
OUT = ROOT / "docs" / "screens"
OUT.mkdir(parents=True, exist_ok=True)

FONT = "C:/Windows/Fonts/consola.ttf"
BOLD = "C:/Windows/Fonts/consolab.ttf"
SIZE = 20
BG, FG, BAR = (22, 24, 29), (220, 223, 228), (45, 49, 58)
COLORS = {"30": (110, 115, 125), "31": (240, 100, 100), "32": (120, 210, 120), "33": (230, 200, 110),
          "34": (110, 160, 240), "35": (200, 140, 230), "36": (110, 210, 220), "90": (130, 135, 145)}
ANSI = re.compile(r"\x1b\[([0-9;]*)m")


def _segments(line):
    """Разбивает строку на (текст, цвет, жирность) по управляющим последовательностям ANSI."""
    color, bold, pos, out = FG, False, 0, []
    for m in ANSI.finditer(line):
        if m.start() > pos:
            out.append((line[pos:m.start()], color, bold))
        for code in (m.group(1) or "0").split(";"):
            if code in ("0", ""):
                color, bold = FG, False
            elif code == "1":
                bold = True
            elif code == "22":
                bold = False
            elif code == "39":
                color = FG
            elif code in COLORS:
                color = COLORS[code]
        pos = m.end()
    out.append((line[pos:], color, bold))
    return out


def shot(name, title, text, width=110):
    """Сохраняет docs/screens/<name>.png: панель терминала с заголовком и текстом (длинные строки переносятся по width)."""
    text = text.replace("\r", "").replace("\t", "    ").replace("✔", "√").replace("✓", "√").rstrip("\n")
    lines = []
    for line in text.split("\n"):
        # Длинные строки без цветовой разметки переносятся с отступом, как в окне терминала.
        while "\x1b" not in line and len(line) > width:
            cut = max(line.rfind(" ", width // 2, width), line.rfind(",", width // 2, width) + 1)
            cut = cut if cut > 0 else width
            lines.append(line[:cut])
            line = "      " + line[cut:].lstrip()
        lines.append(line)
    font, bold = ImageFont.truetype(FONT, SIZE), ImageFont.truetype(BOLD, SIZE)
    cw = font.getlength("M")
    lh = int(SIZE * 1.35)
    pad, bar = 18, 40
    img = Image.new("RGB", (int(cw * width) + 2 * pad, bar + lh * len(lines) + 2 * pad), BG)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, img.width, bar], fill=BAR)
    for i, c in enumerate([(237, 106, 94), (245, 191, 79), (98, 197, 84)]):
        d.ellipse([16 + i * 24, 13, 30 + i * 24, 27], fill=c)
    d.text((100, 9), title, font=font, fill=(190, 195, 205))
    y = bar + pad
    for line in lines:
        x, used = pad, 0
        for seg, color, is_bold in _segments(line):
            seg = seg[: max(width - used, 0)]
            if not seg:
                continue
            if seg.startswith("$ ") and used == 0:
                color, is_bold = (130, 200, 255), True
            d.text((x, y), seg, font=bold if is_bold else font, fill=color)
            x += cw * len(seg)
            used += len(seg)
        y += lh
    path = OUT / f"{name}.png"
    img.save(path)
    print("  снимок:", path.relative_to(ROOT).as_posix(), img.size)
    return path


def log(name):
    return (LOGS / name).read_text(encoding="utf-8", errors="replace")


def pick(text, start=None, end=None, head=None, tail=None):
    """Вырезает фрагмент журнала: от строки с подстрокой start до строки с end, либо первые/последние строки."""
    lines = text.replace("\r", "").split("\n")
    if start is not None:
        i = next(k for k, l in enumerate(lines) if start in l)
        lines = lines[i:]
    if end is not None:
        j = next(k for k, l in enumerate(lines) if end in l)
        lines = lines[: j + 1]
    if head:
        lines = lines[:head]
    if tail:
        lines = lines[-tail:]
    return "\n".join(lines)
