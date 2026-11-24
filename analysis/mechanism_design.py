"""Теоретико-игровой анализ трёх вариантов лотереи.

1. Commit-reveal: атака коалиции «последних раскрывающих», порог залога, сравнение с экспериментом
   в сети (experiments/results/coalition.json, scripts/coalition-attack.js).
2. zk-лотерея: игра организатора «переиграть раунд» и минимальный залог.
3. Permissioned-сеть QBFT: цензура транзакций reveal валидаторами-нарушителями.

Запуск: python analysis/mechanism_design.py   (результаты: experiments/results/mechanism.json)
"""
import hashlib
import itertools
import json
import math

import matplotlib.pyplot as plt
import numpy as np

from style import BLUE, GREEN, GREY, ORANGE, PURPLE, RED, RESULTS, W, save

rng = np.random.default_rng(20261122)
out = {}


# ---------- 1. Commit-reveal: коалиция из k участников, m из них могут отказаться от раскрытия ----------
def simulate_round(n, k, m, deposit, ticket=1.0):
    """Один раунд по правилам LotteryCommitReveal. Возвращает (победила ли коалиция, прибыль коалиции, число удержаний).

    Участники 0..n-k-1 честные, k последних — коалиция; m последних из них выбирают подмножество секретов,
    которые не будут раскрыты, перебирая все 2^m вариантов (seed — цепочка хешей раскрытых секретов).
    """
    secrets = [rng.bytes(32) for _ in range(n)]
    best = None
    for mask in itertools.product((False, True), repeat=m):
        withheld = {n - m + j for j, w in enumerate(mask) if w}
        revealed = [i for i in range(n) if i not in withheld]
        seed = bytes(32)
        for i in revealed:
            seed = hashlib.sha3_256(seed + secrets[i]).digest()
        winner = revealed[int.from_bytes(seed, "big") % len(revealed)]
        forfeited = len(withheld) * deposit
        share = forfeited / len(revealed)
        coalition_revealed = sum(1 for i in revealed if i >= n - k)
        profit = -len(withheld) * deposit + coalition_revealed * share - k * ticket + (n * ticket if winner >= n - k else 0.0)
        cand = (profit, -len(withheld), winner >= n - k, len(withheld))
        if best is None or cand > best:
            best = cand
    return best[2], best[0], best[3]


def win_prob_theory(n, k):
    """Вероятность победы коалиции при одном «гибком» участнике (m = 1) и залоге ниже порога."""
    return k / n + (1 - k / n) * (k - 1) / (n - 1)


def profit_theory(n, k, d, ticket=1.0):
    """Ожидаемая прибыль коалиции за раунд при m = 1 (в билетах)."""
    gain = n * ticket - d * (n - k) / (n - 1)
    return max(gain, 0.0) * (1 - k / n) * (k - 1) / (n - 1)


def deposit_threshold(n, k, ticket=1.0):
    """Минимальный залог, при котором удержание секрета невыгодно: D* = P (n-1)/(n-k)."""
    return n * ticket * (n - 1) / (n - k)


N, ROUNDS = 10, 20000
mc = []
print("1. Commit-reveal, n = %d, залог 2 билета, %d раундов Монте-Карло на точку" % (N, ROUNDS))
for k in range(1, 8):
    row = {"k": k, "honest": k / N, "theoryM1": win_prob_theory(N, k)}
    for m in sorted({1, min(k, 3)}):
        wins = [simulate_round(N, k, m, 2.0) for _ in range(ROUNDS)]
        row[f"mcM{m}"] = float(np.mean([w[0] for w in wins]))
        row[f"profitM{m}"] = float(np.mean([w[1] for w in wins]))
    mc.append(row)
    print("  k=%d  честно %.3f | теория m=1 %.3f | МК m=1 %.3f | МК m=%d %.3f" %
          (k, row["honest"], row["theoryM1"], row["mcM1"], min(k, 3), row[f"mcM{min(k, 3)}"]))
out["commitReveal"] = {"n": N, "rounds": ROUNDS, "depositInTickets": 2.0, "byCoalition": mc,
                       "thresholds": {str(k): deposit_threshold(N, k) for k in range(1, N)}}

fig, axes = plt.subplots(1, 2, figsize=(W, 3.15))
ks = [r["k"] for r in mc]
axes[0].plot(ks, [r["honest"] for r in mc], "--", color=GREY, label="честная игра: k / n")
axes[0].plot(ks, [r["theoryM1"] for r in mc], color=BLUE, label="теория, 1 удержание")
axes[0].plot(ks, [r["mcM1"] for r in mc], "o", color=BLUE, label="Монте-Карло, 1 удержание")
axes[0].plot(ks, [r[f"mcM{min(k, 3)}"] for k, r in zip(ks, mc)], "s-", color=RED, label="Монте-Карло, до 3 удержаний")
axes[0].set_xlabel("размер коалиции k (из n = 10)")
axes[0].set_ylabel("вероятность победы коалиции")
axes[0].set_title("Выгода от удержания секрета (залог 2 билета)")
axes[0].set_ylim(0, 1.04)
axes[0].legend(loc="lower right", fontsize=7.5)

ds = np.linspace(0, 40, 161)
grid = np.array([[profit_theory(N, k, d) for d in ds] for k in range(1, N)])
im = axes[1].imshow(grid, origin="lower", aspect="auto", extent=[ds[0], ds[-1], 0.5, N - 0.5], cmap="YlOrRd")
axes[1].plot([deposit_threshold(N, k) for k in range(1, N)], range(1, N), color="black", lw=2, label="порог D* = P(n−1)/(n−k)")
axes[1].set_xlim(0, 40)
axes[1].set_xlabel("залог D, в ценах билета (приз P = 10)")
axes[1].set_ylabel("размер коалиции k")
axes[1].set_title("Ожидаемая прибыль коалиции за раунд, билетов")
axes[1].grid(False)
axes[1].legend(loc="lower right")
fig.colorbar(im, ax=axes[1])
save(fig, "coalition_theory.png")

# Сравнение модели с экспериментом в сети Hardhat (scripts/coalition-attack.js).
coalition_path = RESULTS / "coalition.json"
if coalition_path.exists():
    exp = json.loads(coalition_path.read_text(encoding="utf-8"))
    n_e, k_e = exp["n"], exp["k"]
    rows = []
    print("   Сверка с экспериментом в сети (n = %d, k = %d):" % (n_e, k_e))
    for run in exp["runs"]:
        d = run["depositInTickets"]
        attack_pays = run["attack"] and d < deposit_threshold(n_e, k_e)
        p_theory = win_prob_theory(n_e, k_e) if attack_pays else k_e / n_e
        profit = profit_theory(n_e, k_e, d) if run["attack"] else 0.0
        se = math.sqrt(p_theory * (1 - p_theory) / run["rounds"])
        rows.append({**run, "winShareTheory": p_theory, "profitTheory": profit, "stdErr": se,
                     "zScore": (run["winShare"] - p_theory) / se})
        print("   залог %-4s атака %-3s | доля побед: опыт %.3f, модель %.3f (z = %+.2f) | прибыль за раунд: опыт %+.3f, модель %+.3f" %
              (d, "да" if run["attack"] else "нет", run["winShare"], p_theory, rows[-1]["zScore"],
               run["profitPerRoundInTickets"], profit))
    out["coalitionExperiment"] = {"n": n_e, "k": k_e, "threshold": deposit_threshold(n_e, k_e), "runs": rows}

    fig, axes = plt.subplots(1, 2, figsize=(W, 3.15))
    labels = [("без атаки\nD = %g" if not r["attack"] else "атака\nD = %g") % r["depositInTickets"] for r in rows]
    x = np.arange(len(rows))
    axes[0].bar(x - 0.2, [r["winShare"] for r in rows], 0.4, color=BLUE, label="эксперимент в сети",
                yerr=[1.96 * r["stdErr"] for r in rows], capsize=3)
    axes[0].bar(x + 0.2, [r["winShareTheory"] for r in rows], 0.4, color=ORANGE, label="модель")
    axes[0].axhline(k_e / n_e, color=GREY, ls="--", lw=1)
    axes[0].set_xticks(x, labels, fontsize=8)
    axes[0].set_ylabel("доля побед коалиции")
    axes[0].set_title("Коалиция %d из %d: доля выигранных раундов" % (k_e, n_e))
    axes[0].set_ylim(0, 0.98)
    axes[0].legend(loc="upper center", ncol=2)
    axes[1].bar(x - 0.2, [r["profitPerRoundInTickets"] for r in rows], 0.4, color=BLUE, label="эксперимент в сети")
    axes[1].bar(x + 0.2, [r["profitTheory"] for r in rows], 0.4, color=ORANGE, label="модель (ожидание)")
    axes[1].axhline(0, color="black", lw=0.8)
    axes[1].set_xticks(x, labels, fontsize=8)
    axes[1].set_ylabel("прибыль коалиции за раунд, билетов")
    axes[1].set_title("Порог залога D* = %.1f билета" % deposit_threshold(n_e, k_e))
    axes[1].legend()
    save(fig, "coalition_experiment.png")


# ---------- 2. zk-лотерея: игра организатора ----------
# Организатор знает зерно и, вступив в сговор с владельцами k билетов из n, после фиксации энтропии узнаёт
# исход раньше остальных. Доказательство не даёт назначить другого победителя; единственное отклонение —
# не проводить розыгрыш. Тогда cancel() возвращает билеты и делит залог B между всеми n участниками.
def operator_abort_gain(n, k, bond, ticket=1.0):
    """Выигрыш коалиции (организатор + k билетов) от отказа проводить проигранный розыгрыш, в билетах."""
    lose_if_draw = -k * ticket                 # билеты коалиции уходят победителю
    lose_if_abort = -bond * (n - k) / n        # билеты возвращаются, чужая доля залога теряется
    return (1 - k / n) * max(lose_if_abort - lose_if_draw, 0.0)


def min_bond(n, k, ticket=1.0):
    """Минимальный залог, при котором отказ от розыгрыша невыгоден: B* = k t n / (n - k)."""
    return k * ticket * n / (n - k)


n_zk = 10
bonds = np.linspace(0, 100, 201)
fig, axes = plt.subplots(1, 2, figsize=(W, 3.15))
for k, c in zip([1, 3, 5, 7, 9], [BLUE, GREEN, ORANGE, PURPLE, RED]):
    axes[0].plot(bonds, [operator_abort_gain(n_zk, k, b) for b in bonds], color=c, label="k = %d, B* = %.1f" % (k, min_bond(n_zk, k)))
axes[0].set_xlabel("залог организатора B, в ценах билета")
axes[0].set_ylabel("ожидаемый выигрыш от срыва, билетов")
axes[0].set_title("Срыв проигранного розыгрыша (n = 10)")
axes[0].legend()
ns = np.arange(2, 51)
axes[1].plot(ns, [min_bond(n, n - 1) for n in ns], color=RED, label="k = n − 1 (худший случай): B* = n(n − 1)")
axes[1].plot(ns[::2], [min_bond(n, n // 2) for n in ns[::2]], color=BLUE, label="k = n / 2: B* = n")
axes[1].plot(ns, [min_bond(n, 1) for n in ns], color=GREEN, label="k = 1")
axes[1].set_yscale("log")
axes[1].set_xlabel("максимальное число участников n (maxPlayers)")
axes[1].set_ylabel("минимальный залог B*, билетов")
axes[1].set_title("Требуемый залог организатора")
axes[1].legend(loc="lower right", bbox_to_anchor=(1.0, 0.07), fontsize=7.5)
save(fig, "operator_bond.png")
out["operatorBond"] = {"n": n_zk, "minBond": {str(k): min_bond(n_zk, k) for k in range(1, n_zk)},
                       "worstCase": {str(n): min_bond(n, n - 1) for n in (2, 6, 8, 10, 20, 50)}}
print("2. zk-лотерея: минимальный залог при n = 10:", {k: round(min_bond(n_zk, k), 2) for k in (1, 5, 9)})

# Остаточный риск: сговор организатора (знает зерно) с валидатором, предлагающим якорный блок.
# Валидатор перебирает q вариантов блока (порядок транзакций, extraData), организатор для каждого вычисляет исход.
qs = np.arange(1, 65)
grind = {k: 1 - (1 - k / n_zk) ** qs for k in (1, 3, 5)}
out["anchorGrinding"] = {"n": n_zk, "q": [1, 2, 4, 8, 16, 32, 64],
                         "winProb": {str(k): [float(1 - (1 - k / n_zk) ** q) for q in (1, 2, 4, 8, 16, 32, 64)] for k in (1, 3, 5)}}


# ---------- 3. Permissioned-сеть: цензура раскрытий валидаторами ----------
# QBFT: предлагающий блок выбирается по кругу, поэтому f нарушителей подряд владеют не более чем f блоками;
# сеть со случайным выбором лидера (доля нарушителей f/N) даёт вероятность цензуры (f/N)^R.
def qbft_censor_prob(n_val, f, window):
    """Доля стартовых позиций, при которых все `window` блоков подряд предлагают нарушители (худшее размещение)."""
    bad = set(range(f))  # нарушители стоят подряд — наихудший для жертвы случай
    hits = sum(all(((s + j) % n_val) in bad for j in range(window)) for s in range(n_val))
    return hits / n_val


windows = np.arange(1, 13)
fig, axes = plt.subplots(1, 2, figsize=(W, 3.15))
for (n_val, f), c in zip([(4, 1), (7, 2), (10, 3)], [BLUE, GREEN, PURPLE]):
    axes[0].step(windows, [qbft_censor_prob(n_val, f, w) for w in windows], where="mid", color=c,
                 label="QBFT, N = %d, f = %d" % (n_val, f))
    axes[0].plot(windows, [(f / n_val) ** w for w in windows], "--", color=c, alpha=0.7,
                 label="случайный лидер, доля %.2f" % (f / n_val))
axes[0].set_yscale("symlog", linthresh=1e-6)
axes[0].set_xlabel("длина окна раскрытия R, блоков")
axes[0].set_ylabel("вероятность цензуры раскрытия")
axes[0].set_title("Цензура reveal: QBFT и случайный выбор лидера")
axes[0].legend(loc="upper center", bbox_to_anchor=(0.5, -0.22), ncol=2, fontsize=7, columnspacing=1.0)
for k, c in zip((1, 3, 5), [GREEN, ORANGE, RED]):
    axes[1].plot(qs, grind[k], color=c, label="билетов у коалиции: %d из 10" % k)
axes[1].set_xscale("log", base=2)
axes[1].set_xlabel("число вариантов якорного блока q")
axes[1].set_ylabel("вероятность победы коалиции")
axes[1].set_title("Сговор организатора с валидатором якорного блока")
axes[1].legend(loc="upper center", bbox_to_anchor=(0.5, -0.22), fontsize=7)
save(fig, "permissioned_risks.png")
out["censorship"] = {"qbft": {"%d/%d" % (f, n_val): [qbft_censor_prob(n_val, f, int(w)) for w in windows] for n_val, f in [(4, 1), (7, 2), (10, 3)]},
                     "randomLeader": {"%d/%d" % (f, n_val): [(f / n_val) ** int(w) for w in windows] for n_val, f in [(4, 1), (7, 2), (10, 3)]},
                     "windows": [int(w) for w in windows]}
print("3. QBFT 4 валидатора, 1 нарушитель: вероятность цензуры при окне 1, 2, 3 блока:",
      [qbft_censor_prob(4, 1, w) for w in (1, 2, 3)])


(RESULTS / "mechanism.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
print("Результаты сохранены в experiments/results/mechanism.json")
