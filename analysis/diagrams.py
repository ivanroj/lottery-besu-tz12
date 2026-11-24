"""Схемы для отчётов (архитектура, сеть Besu, протоколы). Запуск: python analysis/diagrams.py"""
import math

from draw import (BLUE, GREEN, GREY, LIGHT, ORANGE, PURPLE, RED, _rect, arrow, badge, box, canvas, diamond, finish, group, label)

# ---------- 1. Архитектура проекта ----------
fig, ax = canvas(43)
group(ax, 0.5, 0.5, 23, 42, "Вне сети (off-chain)", BLUE)
box(ax, 2, 31.5, 20, 6.5, "deploy.py, interact.py\nPython, web3.py", BLUE)
box(ax, 2, 23.5, 20, 6.5, "Тесты и сценарии Hardhat\nJavaScript, ethers.js", BLUE)
box(ax, 2, 15.5, 20, 6.5, "Доказывающий zk/prove.js\nsnarkjs, Groth16, Poseidon", PURPLE)
box(ax, 2, 2.5, 20, 11, "Анализ: тесты NIST, Z3,\nSMTChecker, модели\nмеханизм-дизайна\nи приватности", GREEN)
group(ax, 30, 0.5, 15, 42, "Сети", ORANGE)
box(ax, 31.25, 25.5, 12.5, 12.5, "Hardhat\nNetwork\nchainId 31337\nRPC :8545", ORANGE)
box(ax, 31.25, 2.5, 12.5, 21, "Hyperledger\nBesu\nQBFT,\n4 валидатора\nchainId 1337\nRPC :8555–8558\nсписок\nаккаунтов", ORANGE)
group(ax, 51.5, 0.5, 18, 42, "Контракты (Solidity)", RED)
box(ax, 52.75, 31.5, 15.5, 6.5, "Lottery (по заданию)\nblock.prevrandao", RED)
box(ax, 52.75, 23.5, 15.5, 6.5, "LotteryAttacker,\nRandomnessProbe", GREY)
box(ax, 52.75, 15.5, 15.5, 6.5, "LotteryCommitReveal\nобязательства, залоги", GREEN)
box(ax, 52.75, 2.5, 15.5, 11, "LotteryZK +\nGroth16Verifier\nдоказательство\nчестности розыгрыша", PURPLE)
for y in (32, 13):
    arrow(ax, (23.9, y), (29.6, y), both=True)
    arrow(ax, (45.4, y), (51.1, y), both=True)
label(ax, 26.75, 22.5, "JSON-\nRPC", 8)
label(ax, 48.25, 22.5, "вызовы,\nсобытия", 8)
finish(fig, "architecture.png")

# ---------- 2. Топология сети Besu ----------
fig, ax = canvas(41)
label(ax, 35, 39.3, "Локальная permissioned-сеть: static-nodes.json, discovery отключён, genesis с extraData валидаторов", 8, "#374151")
group(ax, 0.5, 0.5, 44, 36.5, "Сеть Besu, консенсус QBFT", ORANGE)
pos = {1: (11, 26.5), 2: (34, 26.5), 3: (34, 6.5), 4: (11, 6.5)}
for i in pos:
    for j in pos:
        if i < j:
            (x1, y1), (x2, y2) = pos[i], pos[j]
            dx, dy_ = x2 - x1, y2 - y1
            L = math.hypot(dx, dy_)
            off = 9.3 if dy_ == 0 else (4.3 if dx == 0 else 7.2)
            arrow(ax, (x1 + dx / L * off, y1 + dy_ / L * off), (x2 - dx / L * off, y2 - dy_ / L * off), both=True)
for i, (x, y) in pos.items():
    box(ax, x - 9, y - 4, 18, 8, f"Валидатор {i}\nP2P :{30302 + i}   RPC :{8554 + i}", ORANGE)
label(ax, 22.5, 16.5, "период блока 2 с\nкворум 3 из 4", 8.5, bold=True, bbox={"fc": "white", "ec": "none", "pad": 2.5})
box(ax, 50, 26.5, 19.5, 9.5, "Клиенты\nHardhat, web3.py\n(JSON-RPC)", BLUE)
box(ax, 50, 14.5, 19.5, 8.5, "Список разрешённых\nаккаунтов: 6 адресов", GREEN)
box(ax, 50, 2.5, 19.5, 8.5, "Аккаунт вне списка:\nтранзакция отклоняется", RED)
arrow(ax, (50, 31), (44.6, 31), color=BLUE)
arrow(ax, (50, 18.5), (44.6, 18.5), color=GREEN)
arrow(ax, (50, 6.5), (44.6, 6.5), color=RED, ls=(0, (3, 2)))
label(ax, 47.3, 8.3, "✕", 10, RED, True)
finish(fig, "besu_topology.png")


def timeline(name, title, phases, notes, height=31):
    """Лента фаз: phases = [(заголовок, пояснение, цвет, доля ширины)], notes = [(центр, ширина, ряд, текст)]."""
    fig, ax = canvas(height)
    top = height - 4.5
    label(ax, 35, height - 1.6, title, 9.5, bold=True)
    x, total = 1.0, 68.0
    centers = []
    for n, (head, tail, color, share) in enumerate(phases, 1):
        w = total * share - 0.8
        _rect(ax, x, top - 9, w, 9, LIGHT[color], color)
        badge(ax, x + 0.4, top - 0.2, n, color, r=1.4, size=8)
        label(ax, x + w / 2, top - (3.0 if tail else 4.5), head, 8.5, bold=True)
        if tail:
            label(ax, x + w / 2, top - 6.4, tail, 8)
        centers.append(x + w / 2)
        x += total * share
    arrow(ax, (1.0, top - 11), (69.3, top - 11), lw=1.4)
    label(ax, 69.2, top - 12.6, "номер блока", 7.5, GREY, ha="right")
    for (cx, w, row, text), c in zip(notes, centers):
        lines = text.count("\n") + 1
        h = 1.55 * lines + 1.5
        y_top = top - 14.5 - row * 8.2
        ax.plot([c, c], [top - 11, y_top], color=GREY, lw=0.8, ls=":", zorder=1)
        box(ax, cx - w / 2, y_top - h, w, h, text, GREY, 8, fill="white", lw=0.7)
    finish(fig, name)


timeline("commit_reveal_timeline.png", "LotteryCommitReveal: фазы раунда",
         [("Commit", "enter(H(адрес ‖ секрет))", BLUE, 0.36), ("Reveal", "reveal(секрет)", GREEN, 0.36),
          ("Finished", "pickWinner(), withdraw()", ORANGE, 0.28)],
         [(12.8, 22, 0, "билет + залог;\nсекрет скрыт, исход\nещё не определён"),
          (37.3, 23.4, 0, "seed ← keccak256(seed ‖ секрет);\nзалог возвращается\nраскрывшему"),
          (59.5, 18.6, 0, "победитель =\nrevealed[seed mod m];\nзалоги нераскрывшихся\nделятся между\nраскрывшими")], height=29)
timeline("zk_timeline.png", "LotteryZK: фазы раунда",
         [("startRound(C)", "залог B,\nC = Poseidon(seed)", PURPLE, 0.25), ("enter()", "продажа\nбилетов", BLUE, 0.2),
          ("Якорный\nблок", "", GREY, 0.13), ("draw(w, π)", "проверка\nGroth16", GREEN, 0.22), ("cancel()", "если срок\nистёк", RED, 0.2)],
         [(9.5, 16.5, 0, "организатор\nфиксирует зерно\nдо продажи"), (24.5, 21, 1, "entropyAcc ← keccak256(\nentropyAcc ‖ адрес ‖ индекс)"),
          (35.5, 15.5, 0, "хеш блока\nнеизвестен до\nзакрытия продаж"), (48.5, 24, 1, "w = Poseidon(seed, entropy) mod n\nдоказывается без раскрытия seed"),
          (61.2, 16.5, 0, "билеты возвращаются,\nзалог делится\nмежду участниками")], height=33)

# ---------- Раунд QBFT ----------
fig, ax = canvas(37)
names = ["Предлагающий\n(валидатор 1)", "Валидатор 2", "Валидатор 3", "Валидатор 4"]
ys = [26, 19, 12, 5]
for name, y in zip(names, ys):
    label(ax, 12.5, y, name, 8.5, bold=True, ha="right")
    ax.plot([13.5, 56.5], [y, y], color=GREY, lw=0.9, zorder=1)
stages = [(16, 26, "PRE-PREPARE\nблок-предложение", BLUE), (29.5, 39.5, "PREPARE\n≥ 3 голосов из 4", ORANGE), (43, 53, "COMMIT\n≥ 3 подписей", GREEN)]
for x1, x2, text, color in stages:
    label(ax, (x1 + x2) / 2, 32.5, text, 8.5, color, True)
    ax.axvspan(x1 - 1.2, x2 + 1.2, ymin=2.5 / 37, ymax=29 / 37, color=LIGHT[color], alpha=0.55, lw=0, zorder=0)
    for i, y in enumerate(ys):
        for j, y2 in enumerate(ys):
            if i != j and (color != BLUE or i == 0):
                arrow(ax, (x1, y), (x2, y2), color=color, lw=1.0)
box(ax, 58.5, 2.5, 11, 26.5, "Блок\nфинален:\nподписи\nв extraData,\nmixHash —\nконстанта", PURPLE)
finish(fig, "qbft_round.png")

# ---------- Атака на базовую лотерею ----------
fig, ax = canvas(30)
row = [("Участники вызывают\nenter() и вносят\n0,01 ETH", BLUE), ("Контракт нарушителя\nчитает block.prevrandao\n(RandomnessProbe.peek)", ORANGE),
       ("Вычисляет индекс\nпобедителя:\nprevrandao mod n", ORANGE)]
for i, (text, color) in enumerate(row):
    x = 1 + i * 24.5
    box(ax, x, 19, 19, 9.5, text, color)
    badge(ax, x + 0.4, 28.3, i + 1, color, r=1.4, size=8)
    if i:
        arrow(ax, (x - 5.3, 23.75), (x - 0.3, 23.75))
arrow(ax, (59.5, 18.8), (59.5, 13.2))
diamond(ax, 59.5, 7.5, 20, 11, "Победит\nнарушитель?", ORANGE)
box(ax, 25.5, 2.5, 19, 9.5, "Входит и сразу\nвызывает pickWinner():\nзабирает весь банк", RED)
badge(ax, 25.9, 11.8, 4, RED, r=1.4, size=8)
arrow(ax, (49.3, 7.5), (44.8, 7.5), "да", color=RED, tcolor=RED)
arrow(ax, (53.2, 11.2), (38.5, 18.7), color=GREY, ls=(0, (3, 2)))
label(ax, 42.3, 14.7, "нет: ждёт\nследующий блок", 8, "#374151", ha="right")
box(ax, 1, 2.5, 19, 9.5, "Проверено в Hardhat:\n20 побед\nиз 20 раундов", RED, bold=True, fill="white")
arrow(ax, (25.2, 7.25), (20.3, 7.25), color=RED)
finish(fig, "attack_flow.png")

# ---------- Модели дифференциальной приватности ----------
fig, ax = canvas(33)
group(ax, 0.5, 0.5, 33.5, 32, "Центральная модель", BLUE)
for i in range(3):
    y = 20.5 - i * 6.5
    box(ax, 2.5, y, 8, 5, f"узел {i + 1}\nx{'₁₂₃'[i]}", GREY)
    arrow(ax, (10.7, y + 2.5), (14.3, 16.5))
box(ax, 14.5, 10.5, 11.5, 12, "доверенный\nагрегатор\nf(x) + Lap(Δ/ε)", BLUE)
arrow(ax, (26.2, 16.5), (28.0, 16.5))
box(ax, 28.2, 13.7, 4.8, 5.6, "отчёт", GREEN, 8)
label(ax, 17.25, 3.4, "шум добавляется один раз:\nошибка √2/ε не зависит от числа узлов", 8, BLUE, True)
group(ax, 36, 0.5, 33.5, 32, "Локальная модель", PURPLE)
for i in range(3):
    y = 20.5 - i * 6.5
    box(ax, 38, y, 10.5, 5, f"узел {i + 1}\nx{'₁₂₃'[i]} + шум", PURPLE)
    arrow(ax, (48.7, y + 2.5), (51.3, 16.5))
box(ax, 51.5, 10.5, 10.5, 12, "недоверенный\nагрегатор\n(контракт)", GREY)
arrow(ax, (62.2, 16.5), (63.7, 16.5))
box(ax, 63.9, 13.7, 4.8, 5.6, "отчёт", GREEN, 8)
label(ax, 52.75, 3.4, "шум добавляет каждый узел:\nошибка растёт как √M", 8, PURPLE, True)
finish(fig, "dp_models.png")
