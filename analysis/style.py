"""Единое оформление графиков для отчётов.

Рисунки рассчитаны на ширину текстового поля отчёта (16,5 см): при ширине 7 дюймов
шрифт 9,5 пт печатается как ~8,8 пт, то есть подписи читаются без увеличения.
"""
import pathlib
import sys
import textwrap

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = pathlib.Path(__file__).resolve().parent.parent
RESULTS = ROOT / "experiments" / "results"
FIGURES = ROOT / "docs" / "figures"
FIGURES.mkdir(parents=True, exist_ok=True)

BLUE, RED, GREEN, ORANGE, PURPLE, GREY = "#1f5fa8", "#c0392b", "#2e8b57", "#e08a1e", "#7d4fa3", "#6b7280"
INK = "#1f2937"
PALETTE = [BLUE, RED, GREEN, ORANGE, PURPLE, GREY]
W = 7.0  # ширина рисунка, дюймы

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 9.5,
    "axes.titlesize": 9.5,
    "axes.titleweight": "bold",
    "axes.titlepad": 7,
    "axes.labelsize": 9,
    "axes.labelcolor": INK,
    "axes.edgecolor": "#4b5563",
    "axes.linewidth": 0.8,
    "axes.grid": True,
    "axes.axisbelow": True,
    "grid.alpha": 0.35,
    "grid.linewidth": 0.6,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.prop_cycle": matplotlib.cycler(color=PALETTE),
    "xtick.labelsize": 8.5,
    "ytick.labelsize": 8.5,
    "xtick.color": INK,
    "ytick.color": INK,
    "text.color": INK,
    "lines.linewidth": 1.7,
    "lines.markersize": 4.5,
    "legend.fontsize": 8,
    "legend.frameon": True,
    "legend.framealpha": 0.9,
    "legend.edgecolor": "#d1d5db",
    "legend.handlelength": 1.6,
    "legend.borderpad": 0.4,
    "legend.labelspacing": 0.35,
    "figure.constrained_layout.use": True,
    "figure.dpi": 110,
    "savefig.dpi": 300,
    "savefig.bbox": "tight",
    "savefig.pad_inches": 0.04,
    "savefig.facecolor": "white",
})


def _wrap(text, room_pt, size_pt):
    """Переносит подпись, если она шире отведённого места (room_pt — место в пунктах)."""
    if not text or "\n" in text or "$" in text:
        return text
    chars = max(int(room_pt / (size_pt * 0.6)), 12)
    return textwrap.fill(text, chars, break_long_words=False, break_on_hyphens=False)


def fit_labels(fig):
    """Подгоняет заголовки и подписи осей под ширину и высоту своих осей."""
    fig.canvas.draw()
    wf, hf = fig.get_size_inches() * 72
    for ax in fig.axes:
        box = ax.get_position()
        if box.width * wf < 60:  # цветовая шкала
            continue
        ax.set_title(_wrap(ax.get_title(), box.width * wf * 1.08, ax.title.get_fontsize()))
        ax.set_xlabel(_wrap(ax.get_xlabel(), box.width * wf * 1.15, ax.xaxis.label.get_fontsize()))
        ax.set_ylabel(_wrap(ax.get_ylabel(), box.height * hf * 1.1, ax.yaxis.label.get_fontsize()))


def save(fig, name, fit=True):
    if fit:
        fit_labels(fig)
    path = FIGURES / name
    fig.savefig(path)
    plt.close(fig)
    print("  рисунок:", path.relative_to(ROOT).as_posix())
    return path
