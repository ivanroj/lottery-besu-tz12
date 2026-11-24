"""Примитивы для схем. Холст шириной 70 единиц, 1 единица = 0,1 дюйма: рисунок 7 дюймов
встаёт в текстовое поле отчёта почти без масштабирования, шрифт 8,5 пт остаётся читаемым."""
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, FancyArrowPatch, FancyBboxPatch, Polygon

from style import BLUE, GREEN, GREY, INK, ORANGE, PURPLE, RED, save

LIGHT = {BLUE: "#e3edf9", RED: "#fae3e0", GREEN: "#e0f2e7", ORANGE: "#fcefd8", PURPLE: "#efe6f6", GREY: "#f0f2f4"}
FS = 8.5
_boxes = []


def canvas(h, w=70):
    fig = plt.figure(figsize=(w / 10, h / 10), layout="none")
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, w)
    ax.set_ylim(0, h)
    ax.axis("off")
    _boxes.clear()
    return fig, ax


def _rect(ax, x, y, w, h, fc, ec, lw=1.2, r=1.1, ls="-", z=2):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle=f"round,pad=0,rounding_size={r}", fc=fc, ec=ec, lw=lw, ls=ls, zorder=z))


def label(ax, x, y, text, size=FS, color=INK, bold=False, ha="center", va="center", **kw):
    return ax.text(x, y, text, ha=ha, va=va, fontsize=size, color=color, fontweight="bold" if bold else "normal",
                   linespacing=1.25, zorder=5, **kw)


def box(ax, x, y, w, h, text, color=BLUE, size=FS, bold=False, fill=None, lw=1.2, tcolor=INK):
    _rect(ax, x, y, w, h, fill or LIGHT[color], color, lw)
    t = label(ax, x + w / 2, y + h / 2, text, size, tcolor, bold)
    _boxes.append((t, w, h))
    return t


def card(ax, x, y, w, h, title, body, color=BLUE, size=FS, head=3.6, tsize=None):
    """Блок с цветной шапкой и пояснением под ней."""
    _rect(ax, x, y, w, h, color, color)
    _rect(ax, x + 0.18, y + 0.18, w - 0.36, h - head - 0.18, LIGHT[color], "none", lw=0, r=0.9, z=3)
    t1 = label(ax, x + w / 2, y + h - head / 2 - 0.05, title, tsize or size, "white", True)
    t2 = label(ax, x + w / 2, y + (h - head) / 2, body, size)
    _boxes.extend([(t1, w, head + 0.5), (t2, w, h - head)])


def group(ax, x, y, w, h, title, color=GREY, size=FS):
    _rect(ax, x, y, w, h, "white", color, lw=1.0, r=1.4, ls=(0, (4, 3)), z=1)
    label(ax, x + 1.3, y + h - 1.0, title, size, color, True, ha="left", va="top")


def arrow(ax, a, b, text="", color=GREY, both=False, rad=0.0, size=7.5, dy=0.5, lw=1.3, ls="-", tcolor=None):
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle="<|-|>" if both else "-|>", mutation_scale=9, color=color, lw=lw, ls=ls,
                                 connectionstyle=f"arc3,rad={rad}", shrinkA=0, shrinkB=0, zorder=4))
    if text:
        label(ax, (a[0] + b[0]) / 2, (a[1] + b[1]) / 2 + dy, text, size, tcolor or "#374151", va="bottom")


def badge(ax, x, y, n, color=BLUE, r=1.5, size=8.5):
    ax.add_patch(Circle((x, y), r, fc=color, ec="white", lw=1.2, zorder=6))
    ax.text(x, y - 0.05, str(n), ha="center", va="center", fontsize=size, color="white", fontweight="bold", zorder=7)


def diamond(ax, x, y, w, h, text, color=ORANGE, size=FS):
    ax.add_patch(Polygon([(x - w / 2, y), (x, y + h / 2), (x + w / 2, y), (x, y - h / 2)], closed=True, fc=LIGHT[color], ec=color,
                         lw=1.2, zorder=2))
    t = label(ax, x, y, text, size)
    _boxes.append((t, w * 0.72, h * 0.72))


def finish(fig, name):
    """Сохраняет схему и предупреждает, если подпись не помещается в свой блок."""
    fig.canvas.draw()
    inv = fig.axes[0].transData.inverted()
    for t, w, h in _boxes:
        bb = t.get_window_extent().transformed(inv)
        if bb.width > w - 0.7 or bb.height > h - 0.5:
            print(f"  ! {name}: не помещается ({bb.width:.1f}×{bb.height:.1f} в {w:.1f}×{h:.1f}): {t.get_text()[:28]!r}")
    return save(fig, name, fit=False)
