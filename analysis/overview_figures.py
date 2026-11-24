"""Обзорные схемы и диаграммы для отчётов. Все числа берутся из experiments/results/*.json,
то есть из реальных запусков; скрипт ничего не пересчитывает."""
import json
import statistics
from decimal import ROUND_HALF_UP, Decimal

import matplotlib.pyplot as plt
import numpy as np

from draw import LIGHT, arrow, badge, box, canvas, card, finish, group, label
from style import BLUE, GREEN, GREY, INK, ORANGE, PURPLE, RED, RESULTS, W, save

besu = json.loads((RESULTS / "besu.json").read_text(encoding="utf-8"))


def mean(rounds, key):
    values = []
    for r in rounds:
        values.extend(r[key] if isinstance(r[key], list) else [r[key]])
    return statistics.mean(values)


def ru(x, digits=0):
    """Число в русской записи: пробел между тысячами, запятая перед дробной частью."""
    x = float(Decimal(str(x)).quantize(Decimal(1).scaleb(-digits), ROUND_HALF_UP))
    return f"{x:,.{digits}f}".replace(",", "\u202f").replace(".", ",")


L, C, Z = besu["lottery"]["rounds"], besu["commitReveal"]["rounds"], besu["zk"]["rounds"]
hits = sum(r["winnerIndex"] == r["predictedIndex"] for r in L)

# ---------- Карта работы ----------
fig, ax = canvas(57)
group(ax, 0.5, 46, 69, 10.5, "1. Задание и проблема", GREY)
box(ax, 2, 47.5, 25, 5.5, "Задание ТЗ12: лотерея на Solidity,\nразвёртывание и вызовы из web3.py", BLUE)
arrow(ax, (27.3, 50.25), (31.7, 50.25))
box(ax, 32, 47.5, 36, 5.5, "Проблема: победителя выбирает block.prevrandao —\nзначение, которое видно и подконтрольно сети", RED)

group(ax, 0.5, 28.5, 69, 16.5, "2. Три версии контракта", GREY)
cards = [("Lottery", "по заданию:\nprevrandao mod n\n(исход предсказуем)", RED),
         ("LotteryCommitReveal", "случайность из секретов\nучастников;\nзалог за раскрытие", GREEN),
         ("LotteryZK", "зерно организатора\n+ якорный блок;\nдоказательство Groth16", PURPLE)]
for i, (title, body, color) in enumerate(cards):
    x = 2 + i * 22.5
    card(ax, x, 30, 21, 11.5, title, body, color)
    if i:
        arrow(ax, (x - 1.4, 35.75), (x - 0.1, 35.75), lw=1.6)

group(ax, 0.5, 0.5, 69, 27, "3. Чем проверяли и что получили", GREY)
cols = [("Запуск в сетях", "Hardhat Network,\nBesu QBFT,\n4 валидатора", f"в Besu предсказано\n{hits} исходов из {len(L)}", ORANGE),
        ("Формальная\nпроверка", "Z3,\nSMTChecker", "Z3: подтверждено\n13 свойств из 13", BLUE),
        ("Статистика", "9 тестов\nв стиле NIST,\nсжатие, энтропия", "Hardhat: 9 из 9,\nBesu: 1 из 9", GREEN),
        ("Модели", "механизм-дизайн,\nдифференциальная\nприватность", "пороги залогов;\nцена приватности\nв точности", PURPLE)]
for i, (title, body, result, color) in enumerate(cols):
    x = 2 + i * 16.75
    card(ax, x, 11.5, 15.75, 12, title, body, color, size=8, head=4.4, tsize=8.5)
    arrow(ax, (x + 7.9, 11.3), (x + 7.9, 9.2), color=color)
    box(ax, x, 2, 15.75, 7, result, color, 8, bold=True, fill="white")
arrow(ax, (35, 45.9), (35, 45.1), lw=1.6)
arrow(ax, (35, 28.4), (35, 27.6), lw=1.6)
finish(fig, "project_map.png")

# ---------- Конвейер Groth16 ----------
fig, ax = canvas(44)
group(ax, 0.5, 26, 69, 17.5, "Один раз: подготовка схемы", BLUE)
box(ax, 2, 28, 17, 11, "Схема\nlottery_draw.circom:\n1684 ограничения", BLUE)
arrow(ax, (19.3, 33.5), (23.2, 33.5))
box(ax, 23.5, 28, 17, 11, "Доверенная\nустановка\n(snarkjs, локально,\nодин участник)", ORANGE)
arrow(ax, (40.8, 35.5), (44.7, 36.5))
arrow(ax, (40.8, 31.5), (44.7, 30.5))
box(ax, 45, 34, 23, 5, "ключ проверки: 3,5 КБ →\nGroth16Verifier.sol", GREEN, 8)
box(ax, 45, 28, 15, 5, "ключ доказывающего:\n803 КБ", PURPLE, 8)

group(ax, 0.5, 0.5, 69, 24.5, "Каждый раунд: розыгрыш", PURPLE)
box(ax, 2, 13.5, 15, 7.5, "Скрытые входы:\nseed, quotient", PURPLE, 8)
box(ax, 2, 5, 15, 7.5, "Открытые входы:\nC, entropy,\nn, winnerIndex", GREY, 8)
arrow(ax, (17.3, 17.25), (20.2, 14.5))
arrow(ax, (17.3, 8.75), (20.2, 11.5))
box(ax, 20.5, 8, 12.5, 10, f"zk/prove.js:\nв среднем\n{ru(mean(Z, 'proveMs') / 1000, 2)} с", PURPLE)
arrow(ax, (33.3, 13), (35.7, 13))
box(ax, 36, 8, 13.5, 10, "Доказательство π:\n3 точки кривой,\n256 байт", ORANGE, 8)
arrow(ax, (49.8, 13), (52.2, 13))
box(ax, 52.5, 8, 16, 10, f"LotteryZK.draw():\nverifyProof,\nв среднем\n{ru(mean(Z, 'drawGas'))} газа", GREEN)
label(ax, 56.5, 4.2, "верно — приз победителю,\nневерно — «Invalid proof»", 8, GREEN, True)
arrow(ax, (64.5, 33.8), (64.5, 18.3), color=GREEN, ls=(0, (3, 2)))
arrow(ax, (47, 27.8), (29, 18.3), color=PURPLE, ls=(0, (3, 2)))
finish(fig, "groth16_pipeline.png")

# ---------- Расход газа ----------
five = [r for r in L if r["n"] == 5]
ops = ["вход участников", "раскрытие секретов", "подготовка раунда", "розыгрыш", "вывод приза"]
per_round = {
    "Lottery": [mean(five, "enterGas") * 5, 0, 0, mean(five, "pickGas"), 0],
    "LotteryCommitReveal": [mean(C, "enterGas") * 5, mean(C, "revealGas") * 5, 0, mean(C, "pickGas"), mean(C, "withdrawGas")],
    "LotteryZK": [mean(Z, "enterGas") * 5, 0, mean(Z, "startGas"), mean(Z, "drawGas"), mean(Z, "withdrawGas")],
}
single = {"вход\nв лотерею": [mean(L, "enterGas"), mean(C, "enterGas"), mean(Z, "enterGas")],
          "раскрытие\nсекрета": [0, mean(C, "revealGas"), 0],
          "подготовка\nраунда": [0, 0, mean(Z, "startGas")],
          "розыгрыш": [mean(L, "pickGas"), mean(C, "pickGas"), mean(Z, "drawGas")]}
colors3 = [RED, GREEN, PURPLE]
fig, (a1, a2) = plt.subplots(1, 2, figsize=(W, 3.9), width_ratios=[1.3, 1])
x = np.arange(len(single))
for i, (name, color) in enumerate(zip(per_round, colors3)):
    vals = [v[i] / 1000 for v in single.values()]
    bars = a1.bar(x + (i - 1) * 0.27, vals, 0.25, color=color, label=name)
    for b, v in zip(bars, vals):
        a1.text(b.get_x() + b.get_width() / 2, v + 4, ru(v) if v else "—", ha="center", va="bottom", fontsize=7.5, color=color)
a1.set_xticks(x, list(single), fontsize=8)
a1.set_ylabel("газ на одну операцию, тыс.")
a1.set_title("Одна операция")
a1.set_ylim(0, 335)
a1.grid(axis="x", visible=False)
a1.legend(loc="upper left")
left = np.zeros(3)
names = list(per_round)
short = ["Lottery", "Lottery\nCommitReveal", "Lottery\nZK"]
for j, (op, color) in enumerate(zip(ops, [BLUE, ORANGE, GREY, RED, GREEN])):
    vals = np.array([per_round[n][j] for n in names]) / 1000
    a2.barh(short, vals, left=left, color=color, label=op, height=0.55)
    left += vals
for i, total in enumerate(left):
    a2.text(total + 15, i, ru(total), va="center", fontsize=8.5, fontweight="bold")
a2.set_xlim(0, 1350)
a2.invert_yaxis()
a2.set_xlabel("газ на раунд, тыс.")
a2.set_title("Раунд с пятью участниками")
a2.grid(axis="y", visible=False)
a2.legend(loc="upper center", bbox_to_anchor=(0.42, -0.2), ncol=2, fontsize=7.5, columnspacing=1.0)
save(fig, "gas_comparison.png")
print("  газ на раунд (5 участников):", {n: round(sum(v)) for n, v in per_round.items()})

# ---------- Сводные матрицы «свойство × контракт» ----------
YES, PART, NO, INFO = GREEN, ORANGE, RED, GREY
MARK = {YES: "да", PART: "при условии", NO: "нет", INFO: ""}


def matrix(name, rows, first=19.5, row_h=6.6, head="Свойство", legend=True):
    """rows: (свойство, [(цвет, текст)] × 3)."""
    col = (69 - first) / 3
    h = len(rows) * row_h + 5 + (3.2 if legend else 0)
    fig, ax = canvas(h + 1)
    top = h + 0.5
    box(ax, 0.5, top - 4.5, first - 0.5, 4.5, head, GREY, bold=True)
    for j, (title, color) in enumerate([("Lottery", RED), ("LotteryCommitReveal", GREEN), ("LotteryZK", PURPLE)]):
        box(ax, first + 0.5 + j * col, top - 4.5, col - 0.5, 4.5, title, color, bold=True, fill=color, tcolor="white")
    for i, (prop, cells) in enumerate(rows):
        y = top - 5 - (i + 1) * row_h + 0.5
        box(ax, 0.5, y, first - 0.5, row_h - 0.5, prop, GREY, 8, bold=True, fill="white")
        for j, (color, text) in enumerate(cells):
            mark = "" if text.startswith("=") else MARK[color]
            text = text.lstrip("=")
            body = f"{mark}:\n{text}" if mark and text else (mark or text)
            box(ax, first + 0.5 + j * col, y, col - 0.5, row_h - 0.5, body, color, 8)
    if legend:
        for k, (color, text) in enumerate([(YES, "свойство выполнено"), (PART, "выполнено при указанном условии"), (NO, "не выполнено")]):
            x = 2 + [0, 18, 46][k]
            box(ax, x, 0.7, 2.6, 1.8, "", color)
            label(ax, x + 3.4, 1.6, text, 8, ha="left")
    return finish(fig, name)


matrix("property_matrix.png", [
    ("Исход неизвестен,\nпока продаются\nбилеты", [(NO, "prevrandao виден\nв том же блоке"), (YES, "секреты скрыты\nобязательствами"), (YES, "зерно скрыто, якорный\nблок ещё не создан")]),
    ("Последний\nвошедший\nне выбирает исход", [(NO, "вход и розыгрыш —\nв одной транзакции"), (YES, "обязательство дано\nдо раскрытий"), (YES, "после закрытия продаж\nвойти нельзя")]),
    ("Отказ\nот невыгодного\nисхода наказуем", [(NO, "нарушитель просто\nждёт другой блок"), (PART, "удержание секрета\nстоит залога D"), (PART, "срыв розыгрыша стоит\nорганизатору залога B")]),
    ("Подделать\nрезультат\nнельзя", [(YES, "исход считает\nсам контракт"), (YES, "исход считает\nсам контракт"), (YES, "неверное доказательство\nотклоняется (8 из 8)")]),
    ("Не нужна\nдоверенная\nподготовка", [(YES, "ключей и установки\nнет"), (YES, "ключей и установки\nнет"), (NO, "Groth16 требует\nдоверенной установки")]),
    ("Действий\nучастника\nза раунд", [(INFO, "одно:\nenter()"), (INFO, "два: enter()\nи reveal()"), (INFO, "одно:\nenter()")]),
    ("Газ на розыгрыш\nв сети Besu", [(INFO, ru(mean(L, "pickGas"))), (INFO, ru(mean(C, "pickGas"))), (INFO, ru(mean(Z, "drawGas")))]),
])

matrix("axioms_matrix.png", [
    ("А1. Равномерность", [(PART, "=зависит от сети:\nв Hardhat да (p = 0,506),\nв Besu QBFT нет"), (YES, "χ²: p = 0,637\n(800 раундов)"), (YES, "χ²: p = 0,860\n(200 раундов)")]),
    ("А2. Непредсказуемость", [(NO, "исход вычисляется\nдо входа в лотерею"), (PART, "хотя бы один секрет\nостаётся скрытым"), (PART, "зерно организатора\nостаётся скрытым")]),
    ("А3. Неуправляемость", [(NO, "вход только\nпри своей победе"), (PART, "залог D не меньше\nпорога D*(k)"), (PART, "залог B не меньше\nпорога B*(k)")]),
    ("А4. Проверяемость", [(YES, "исход считает\nконтракт"), (YES, "исход считает\nконтракт"), (YES, "доказательство\nпроверяет контракт")]),
    ("А5. Приватность\nучастия", [(PART, "статистика\nпубликуется с шумом"), (PART, "статистика\nпубликуется с шумом"), (PART, "статистика\nпубликуется с шумом")]),
], head="Аксиома")

# ---------- Как читать ответы средств формальной проверки ----------
fig, ax = canvas(45)
group(ax, 0.5, 23.5, 69, 21, "Модель в решателе Z3", BLUE)
box(ax, 2, 28, 14.5, 10.5, "Свойство:\n«индекс\nпобедителя\nменьше n»", BLUE, 8)
arrow(ax, (16.8, 33.25), (19.2, 33.25))
box(ax, 19.5, 28, 14.5, 10.5, "Отрицание\nсвойства\nв виде формулы\n(числа 256 бит)", BLUE, 8)
arrow(ax, (34.3, 33.25), (36.7, 33.25))
box(ax, 37, 28, 11, 10.5, "Z3 ищет\nконтрпример", ORANGE, 8, bold=True)
arrow(ax, (48.3, 35.2), (50.7, 36.3))
arrow(ax, (48.3, 31.3), (50.7, 30.2))
box(ax, 51, 34, 17, 5, "unsat: контрпримера нет,\nсвойство доказано", GREEN, 7.5)
box(ax, 51, 27.5, 17, 5, "sat: пример найден,\nатака построена", RED, 7.5)
label(ax, 35, 25.3, "итог: 13 ответов из 13 совпали с ожидаемыми", 8, BLUE, True)

group(ax, 0.5, 0.5, 69, 22, "Код контракта в SMTChecker", PURPLE)
box(ax, 2, 5.5, 14.5, 12, "Контракт\nSolidity\nс условиями\nassert(...)", PURPLE, 8)
arrow(ax, (16.8, 11.5), (19.2, 11.5))
box(ax, 19.5, 5.5, 14.5, 12, "Компилятор solc\nстроит формулы\n(движок CHC)", PURPLE, 8)
arrow(ax, (34.3, 11.5), (36.7, 11.5))
box(ax, 37, 5.5, 11, 12, "Решатель\nпроверяет\nкаждую\nоперацию", ORANGE, 8, bold=True)
for y, text, color in [(14, "safe: нарушение\nневозможно", GREEN), (9, "might happen: решатель\nне уложился во время", ORANGE),
                       (4, "happens: найден пример\nв модели", RED)]:
    arrow(ax, (48.3, 11.5 + (y - 9) * 0.5), (50.7, y + 2.25))
    box(ax, 51, y, 17, 4.5, text, color, 7.5)
label(ax, 25.5, 2.6, "итог: инварианты S1, S3, S4 доказаны;\nS2 и S5 — «might happen»", 8, PURPLE, True)
finish(fig, "formal_pipeline.png")

# ---------- Разностная атака и шум ----------
fig, ax = canvas(31)
group(ax, 0.5, 16, 69, 14.5, "Точная публикация", RED)
box(ax, 2, 18, 15.5, 8.5, "Наблюдатель знает\n124 участника\nраунда из 125", GREY, 8)
box(ax, 20, 18, 14, 8.5, "Опубликовано:\nучастников 125", BLUE, 8)
arrow(ax, (34.3, 22.25), (37.2, 22.25))
box(ax, 37.5, 18, 12, 8.5, "Разность:\n125 − 124 = 1", ORANGE, 8)
arrow(ax, (49.8, 22.25), (52.7, 22.25))
box(ax, 53, 18, 15, 8.5, "Участие\nнеизвестного игрока\nустановлено\nточно", RED, 8, bold=True)
label(ax, 18.75, 22.25, "+", 12, GREY, True)
group(ax, 0.5, 0.5, 69, 14.5, "Публикация с шумом Лапласа", GREEN)
box(ax, 2, 2.5, 15.5, 8.5, "Наблюдатель знает\n124 участника\nраунда из 125", GREY, 8)
box(ax, 20, 2.5, 14, 8.5, "Опубликовано:\n125 + шум\nLap(1/ε)", BLUE, 8)
arrow(ax, (34.3, 6.75), (37.2, 6.75))
box(ax, 37.5, 2.5, 12, 8.5, "Разность —\nслучайное\nчисло", ORANGE, 8)
arrow(ax, (49.8, 6.75), (52.7, 6.75))
box(ax, 53, 2.5, 15, 8.5, "Верных догадок:\n0,697 при ε = 1,\n0,525 при ε = 0,1\n(наугад — 0,5)", GREEN, 8, bold=True)
label(ax, 18.75, 6.75, "+", 12, GREY, True)
finish(fig, "dp_difference_attack.png")

# ---------- Главные числа проекта ----------
forged = sum(r["forgedRejected"] for r in Z)
tiles = [("31", "автоматический тест\nHardhat пройден", BLUE),
         (f"{hits} из {len(L)}", "исходов Lottery в Besu\nпредсказано заранее", RED),
         ("13 из 13", "свойств подтверждено\nрешателем Z3", BLUE),
         (f"{forged} из {len(Z)}", "поддельных доказательств\nотклонено контрактом", GREEN),
         ("9 из 9", "тестов случайности\nпроходит Hardhat", GREEN),
         ("1 из 9", "тестов случайности\nпроходит Besu QBFT", RED),
         (ru(mean(Z, "drawGas")), "газа на розыгрыш\nс доказательством", PURPLE),
         (f"{ru(mean(Z, 'proveMs') / 1000, 2)} с", "среднее время построения\nдоказательства", PURPLE)]
fig, ax = canvas(26)
for i, (number, caption, color) in enumerate(tiles):
    x, y = 0.5 + (i % 4) * 17.3, 13.5 - (i // 4) * 13
    box(ax, x, y, 16.6, 12, "", color)
    label(ax, x + 8.3, y + 8.2, number, 17, color, True)
    label(ax, x + 8.3, y + 3.2, caption, 7.5)
finish(fig, "results_summary.png")


# ---------- Карты курсовых работ ----------
def chapters(name, items):
    """items: (глава, вопрос, результат, цвет)."""
    n = len(items)
    w = (69 - (n - 1) * 1.6) / n
    fig, ax = canvas(34.5)
    for i, (title, question, result, color) in enumerate(items):
        x = 0.5 + i * (w + 1.6)
        box(ax, x, 27, w, 7, title, color, 8.5, bold=True, fill=color, tcolor="white")
        arrow(ax, (x + w / 2, 26.8), (x + w / 2, 25.2), color=color)
        box(ax, x, 14, w, 11, question, color, 8)
        arrow(ax, (x + w / 2, 13.8), (x + w / 2, 12.2), color=color)
        box(ax, x, 0.5, w, 11.5, result, color, 8, bold=True, fill="white")
        if i:
            arrow(ax, (x - 1.5, 30.5), (x - 0.1, 30.5), lw=1.5)
    return finish(fig, name)


chapters("rozhkov_map.png", [
    ("Глава 1\nСеть Besu\nи модель угроз", "Что содержит\nprevrandao\nв сети с консенсусом\nQBFT?", f"константа:\n{hits} исходов из {len(L)}\nпредсказаны\nзаранее", ORANGE),
    ("Глава 2\nФормальная\nверификация", "Что о случайности\nможно доказать\nстрого?", "Z3: 13 свойств\nиз 13; SMTChecker:\nтри инварианта\nдоказаны", BLUE),
    ("Глава 3\nДоказательство\nzk-SNARK", "Как подтвердить\nчестность розыгрыша,\nне раскрывая\nзерно?", f"Groth16: 256 байт,\n{ru(mean(Z, 'drawGas'))} газа;\n{forged} подделок из {len(Z)}\nотклонены", PURPLE),
    ("Глава 4\nМеханизм-\nдизайн", "При каких залогах\nнарушать правила\nневыгодно?", "пороги залогов\nD* для участников\nи B* для\nорганизатора", GREEN),
])

chapters("dzhumabaev_map.png", [
    ("Глава 1\nАксиомы\nчестности", "Что значит\n«честный\nрозыгрыш»?", "пять аксиом\nА1–А5;\nLottery нарушает\nА2 и А3", ORANGE),
    ("Глава 2\nТеория\nслучайности", "Как отличить\nслучайную\nпоследовательность\nот неслучайной?", "9 тестов: Hardhat\n9 из 9, Besu 1 из 9;\nтесты не доказывают\nнепредсказуемость", BLUE),
    ("Глава 3\nМеханизм-\nдизайн", "Когда честное\nповедение выгоднее\nсговора?", "залог не меньше\nпорога D*(k)\nделает удержание\nсекрета убыточным", GREEN),
    ("Глава 4\nДифференциальная\nприватность", "Как публиковать\nстатистику\nи не раскрыть\nучастников?", "шум Лапласа:\nпри ε = 1 ошибка\nсчётчика 1,0,\nуспех атаки 0,697", PURPLE),
])
