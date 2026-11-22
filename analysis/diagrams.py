"""Схемы для отчётов (архитектура, сеть Besu, протоколы). Запуск: python analysis/diagrams.py"""
import math

import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

from style import BLUE, GREEN, GREY, ORANGE, PURPLE, RED, save

LIGHT = {BLUE: "#dbe8f7", RED: "#f8dedb", GREEN: "#dcf0e3", ORANGE: "#fbeacd", PURPLE: "#ebe0f3", GREY: "#eceef1"}


def canvas(w, h):
    fig, ax = plt.subplots(figsize=(w, h))
    ax.set_xlim(0, w)
    ax.set_ylim(0, h)
    ax.axis("off")
    return fig, ax


def box(ax, x, y, w, h, text, color=BLUE, size=10, bold=False):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.12", fc=LIGHT[color], ec=color, lw=1.6))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=size, fontweight="bold" if bold else "normal")


def arrow(ax, a, b, text="", color=GREY, size=9, both=False, dy=0.12, rad=0.0):
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle="<|-|>" if both else "-|>", mutation_scale=14, color=color, lw=1.5,
                                 connectionstyle=f"arc3,rad={rad}"))
    if text:
        ax.text((a[0] + b[0]) / 2, (a[1] + b[1]) / 2 + dy, text, ha="center", va="bottom", fontsize=size, color="#333")


def group(ax, x, y, w, h, title, color=GREY):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.15", fc="white", ec=color, lw=1.2, ls="--"))
    ax.text(x + 0.15, y + h - 0.12, title, ha="left", va="top", fontsize=10, fontweight="bold", color=color)


# ---------- 1. Архитектура проекта ----------
fig, ax = canvas(13, 6.6)
group(ax, 0.2, 0.3, 4.1, 6.0, "Вне сети (off-chain)", BLUE)
box(ax, 0.5, 4.7, 3.5, 0.9, "deploy.py, interact.py\n(Python, web3.py)", BLUE)
box(ax, 0.5, 3.55, 3.5, 0.9, "Тесты и сценарии Hardhat\n(JavaScript, ethers.js)", BLUE)
box(ax, 0.5, 2.4, 3.5, 0.9, "Доказывающий zk/prove.js\n(snarkjs, Groth16, Poseidon)", PURPLE)
box(ax, 0.5, 0.6, 3.5, 1.5, "Анализ: NIST-тесты, Z3,\nSMTChecker, модели\nмеханизм-дизайна и ДП", GREEN)
group(ax, 4.9, 0.3, 3.3, 6.0, "Сети", ORANGE)
box(ax, 5.2, 3.9, 2.7, 1.7, "Hardhat Network\nchainId 31337\nRPC :8545", ORANGE)
box(ax, 5.2, 0.9, 2.7, 2.5, "Hyperledger Besu\nQBFT, 4 валидатора\nchainId 1337\nRPC :8555–8558\nallowlist аккаунтов", ORANGE)
group(ax, 8.8, 0.3, 4.0, 6.0, "Смарт-контракты (Solidity)", RED)
box(ax, 9.1, 4.75, 3.4, 0.85, "Lottery — базовая версия\n(block.prevrandao)", RED)
box(ax, 9.1, 3.7, 3.4, 0.85, "LotteryAttacker,\nRandomnessProbe", GREY)
box(ax, 9.1, 2.45, 3.4, 1.0, "LotteryCommitReveal\n(обязательства, залоги)", GREEN)
box(ax, 9.1, 0.6, 3.4, 1.6, "LotteryZK +\nGroth16Verifier\n(доказательство честности)", PURPLE)
arrow(ax, (4.35, 4.3), (4.85, 4.3), "", GREY, both=True)
arrow(ax, (4.35, 2.2), (4.85, 2.2), "", GREY, both=True)
ax.text(4.6, 3.25, "JSON-\nRPC", ha="center", va="center", fontsize=9, color="#333")
arrow(ax, (8.25, 4.3), (8.75, 4.3), "", GREY, both=True)
arrow(ax, (8.25, 2.2), (8.75, 2.2), "", GREY, both=True)
ax.text(8.5, 3.25, "вызовы,\nсобытия", ha="center", va="center", fontsize=9, color="#333")
save(fig, "architecture.png")

# ---------- 2. Топология сети Besu ----------
fig, ax = canvas(11, 6.2)
pos = {1: (2.2, 4.6), 2: (6.2, 4.6), 3: (6.2, 1.4), 4: (2.2, 1.4)}
for i, (x, y) in pos.items():
    box(ax, x - 1.2, y - 0.55, 2.4, 1.1, f"Валидатор {i}\nP2P :{30302 + i}  RPC :{8554 + i}", ORANGE, 9.5)
for i in pos:
    for j in pos:
        if i < j:
            (x1, y1), (x2, y2) = pos[i], pos[j]
            dx, dy_ = x2 - x1, y2 - y1
            L = math.hypot(dx, dy_)
            off = 1.25 if dy_ == 0 else (0.6 if dx == 0 else 1.0)
            arrow(ax, (x1 + dx / L * off, y1 + dy_ / L * off), (x2 - dx / L * off, y2 - dy_ / L * off), "", GREY, both=True)
ax.text(4.2, 3.0, "QBFT\nпериод блока 2 с\nкворум 3 из 4", ha="center", va="center", fontsize=10, fontweight="bold",
        bbox={"fc": "white", "ec": "none", "pad": 3})
box(ax, 8.3, 4.0, 2.5, 1.3, "Клиенты\nHardhat / web3.py\n(JSON-RPC)", BLUE, 9.5)
box(ax, 8.3, 2.2, 2.5, 1.3, "Allowlist аккаунтов\n6 разрешённых\nадресов", GREEN, 9.5)
box(ax, 8.3, 0.5, 2.5, 1.2, "Аккаунт вне списка:\nтранзакция\nотклоняется", RED, 9.5)
arrow(ax, (8.3, 4.6), (7.4, 4.6), "", BLUE)
arrow(ax, (8.3, 2.6), (7.4, 1.8), "", GREEN)
arrow(ax, (8.3, 1.1), (7.4, 1.2), "", RED)
ax.text(4.2, 5.75, "Локальная permissioned-сеть: static-nodes.json, discovery отключён, genesis с extraData валидаторов",
        ha="center", fontsize=9.5, color="#333")
save(fig, "besu_topology.png")


def timeline(name, title, phases, notes, width=13, stagger=False):
    """Лента фаз протокола: phases = [(подпись, цвет, доля ширины)], notes = [(x_доля, текст)]."""
    fig, ax = canvas(width, 4.6 if stagger else 4.4)
    x = 0.4
    total = width - 0.8
    for label, color, share in phases:
        box(ax, x, 2.3, total * share - 0.1, 1.0, label, color, 10, True)
        x += total * share
    ax.annotate("", xy=(width - 0.3, 2.05), xytext=(0.4, 2.05), arrowprops={"arrowstyle": "-|>", "color": GREY, "lw": 1.5})
    ax.text(width - 0.35, 1.78, "номер блока", ha="right", fontsize=9, color=GREY)
    for i, (share, text) in enumerate(notes):
        low = stagger and i % 2 == 1
        ax.text(0.4 + total * share, 0.75 if low else 1.6, text, ha="center", va="top", fontsize=9)
        if low:
            ax.plot([0.4 + total * share] * 2, [0.8, 2.0], color=GREY, lw=0.8, ls=":")
    ax.text(width / 2, 3.95, title, ha="center", fontsize=12, fontweight="bold")
    save(fig, name)


timeline("commit_reveal_timeline.png", "LotteryCommitReveal: фазы раунда",
         [("Commit\nenter(H(адрес ‖ секрет))", BLUE, 0.36), ("Reveal\nreveal(секрет)", GREEN, 0.36), ("Finished\npickWinner(), withdraw()", ORANGE, 0.28)],
         [(0.18, "билет + залог;\nсекрет скрыт, исход ещё\nне определён"),
          (0.54, "seed ← keccak256(seed ‖ секрет);\nзалог возвращается раскрывшему"),
          (0.86, "победитель = revealed[seed mod m];\nзалоги нераскрывшихся делятся\nмежду раскрывшими")])
timeline("zk_timeline.png", "LotteryZK: фазы раунда",
         [("startRound(C), залог B\nC = Poseidon(seed)", PURPLE, 0.25), ("Продажа билетов\nenter()", BLUE, 0.25),
          ("Якорный\nблок", GREY, 0.12), ("draw(w, π)\nпроверка Groth16", GREEN, 0.22), ("cancel()\nесли срок истёк", RED, 0.16)],
         [(0.12, "организатор фиксирует\nзерно до продажи"), (0.37, "entropyAcc ← keccak256(\nentropyAcc ‖ адрес ‖ индекс)"),
          (0.56, "хеш блока неизвестен\nдо закрытия продаж"), (0.73, "w = Poseidon(seed, entropy)\nmod n доказывается без\nраскрытия seed"),
          (0.92, "билеты возвращаются,\nзалог делится\nмежду участниками")], stagger=True)

# ---------- Раунд QBFT ----------
fig, ax = canvas(12, 5.6)
names = ["Предлагающий\n(валидатор 1)", "Валидатор 2", "Валидатор 3", "Валидатор 4"]
ys = [4.4, 3.3, 2.2, 1.1]
for name, y in zip(names, ys):
    ax.text(1.55, y, name, ha="right", va="center", fontsize=9.5, fontweight="bold")
    ax.plot([1.7, 11.6], [y, y], color=GREY, lw=1)
stages = [(2.4, 4.3, "PRE-PREPARE\nблок-предложение", BLUE), (5.0, 6.9, "PREPARE\n≥ 3 голосов из 4", ORANGE), (7.6, 9.5, "COMMIT\n≥ 3 подписей", GREEN)]
for x1, x2, label, color in stages:
    ax.text((x1 + x2) / 2, 5.05, label, ha="center", va="center", fontsize=9.5, color=color, fontweight="bold")
    for i, y in enumerate(ys):
        for j, y2 in enumerate(ys):
            if i != j and (color != BLUE or i == 0):
                arrow(ax, (x1, y), (x2, y2), "", color)
ax.add_patch(FancyBboxPatch((10.1, 0.8), 1.3, 3.9, boxstyle="round,pad=0.02,rounding_size=0.1", fc=LIGHT[PURPLE], ec=PURPLE, lw=1.5))
ax.text(10.75, 2.75, "Блок\nфинален:\nподписи\nв extraData,\nmixHash —\nконстанта", ha="center", va="center", fontsize=9)
save(fig, "qbft_round.png")

# ---------- Атака на базовую лотерею ----------
fig, ax = canvas(12.5, 3.6)
steps = [("Участники вызывают\nenter(), 0.01 ETH", BLUE), ("Нарушитель читает\nblock.prevrandao\n(RandomnessProbe.peek)", ORANGE),
         ("Вычисляет индекс:\nprevrandao mod n", ORANGE), ("Если победит он —\nвходит и вызывает\npickWinner()", RED), ("Иначе ждёт\nследующий блок", GREY)]
for i, (text, color) in enumerate(steps):
    box(ax, 0.3 + i * 2.45, 1.1, 2.1, 1.5, text, color, 9.5)
    if i:
        arrow(ax, (0.3 + i * 2.45 - 0.35, 1.85), (0.3 + i * 2.45, 1.85), "", GREY)
arrow(ax, (11.15, 1.1), (5.8, 1.1), "повтор", GREY, rad=-0.35, dy=-0.75)
save(fig, "attack_flow.png")

# ---------- Модели дифференциальной приватности ----------
fig, ax = canvas(12.5, 5.0)
group(ax, 0.2, 0.3, 5.9, 4.4, "Центральная модель", BLUE)
for i in range(3):
    box(ax, 0.5, 3.0 - i * 1.05, 1.5, 0.75, f"узел {i + 1}\nx{'₁₂₃'[i]}", GREY, 9)
    arrow(ax, (2.0, 3.37 - i * 1.05), (2.7, 2.35), "", GREY)
box(ax, 2.7, 1.7, 1.6, 1.3, "доверенный\nагрегатор\nf(x) + Lap(Δ/ε)", BLUE, 9)
box(ax, 4.7, 1.9, 1.2, 0.9, "отчёт", GREEN, 9.5)
arrow(ax, (4.3, 2.35), (4.7, 2.35), "", GREY)
group(ax, 6.4, 0.3, 5.9, 4.4, "Локальная модель", PURPLE)
for i in range(3):
    box(ax, 6.7, 3.0 - i * 1.05, 1.9, 0.75, f"узел {i + 1}: шум\nна своей стороне", PURPLE, 9)
    arrow(ax, (8.6, 3.37 - i * 1.05), (9.2, 2.35), "", GREY)
box(ax, 9.2, 1.7, 1.5, 1.3, "недоверенный\nагрегатор\n(смарт-контракт)", GREY, 9)
box(ax, 11.0, 1.9, 1.1, 0.9, "отчёт", GREEN, 9.5)
arrow(ax, (10.7, 2.35), (11.0, 2.35), "", GREY)
save(fig, "dp_models.png")
