"""Дифференциальная приватность статистики лотереи (для курсовой работы по аксиоматике случайности и ДП).

Исходные данные — модельный журнал участия permissioned-лотереи (генерируется здесь же с фиксированным зерном):
M учётных записей, T раундов, для каждой записи — число купленных билетов в каждом раунде.
Все оценки точности и потерь приватности ниже получены прямым моделированием механизмов.

Запуск: python analysis/differential_privacy.py   (результаты: experiments/results/privacy.json)
"""
import json
import math

import matplotlib.pyplot as plt
from matplotlib.ticker import NullFormatter
import numpy as np

from style import BLUE, GREEN, GREY, ORANGE, PURPLE, RED, RESULTS, W, save

rng = np.random.default_rng(916_2026)
out = {}

# ---------- 0. Модельный журнал участия ----------
M, T, MAX_TICKETS = 500, 200, 5
propensity = rng.beta(1.2, 4.0, size=M)                      # склонность участника играть
plays = rng.random((T, M)) < propensity                      # участвовал ли в раунде
tickets = plays * rng.integers(1, MAX_TICKETS + 1, size=(T, M))  # билетов в раунде (0, если не играл)
participants_per_round = plays.sum(axis=1)
out["ledger"] = {"accounts": M, "rounds": T, "maxTicketsPerRound": MAX_TICKETS,
                 "meanParticipants": float(participants_per_round.mean()),
                 "totalTickets": int(tickets.sum())}
print("0. Журнал: %d записей, %d раундов, в среднем %.1f участника в раунде, всего %d билетов" %
      (M, T, participants_per_round.mean(), tickets.sum()))


def laplace(scale, size=None):
    return rng.laplace(0.0, scale, size)


def geometric(eps, size=None):
    """Двусторонний геометрический (дискретный лапласов) шум: P(k) ∝ exp(-eps |k|)."""
    p = 1 - math.exp(-eps)
    return rng.geometric(p, size) - rng.geometric(p, size)


# ---------- 1. Сам розыгрыш как рандомизированный механизм ----------
# Соседние наборы: n и n+1 участник. Равномерный выбор победителя: δ(ε) = max_S [P(S) − e^ε Q(S)].
def lottery_delta(n, eps):
    p, q = 1.0 / n, 1.0 / (n + 1)
    d1 = n * max(p - math.exp(eps) * q, 0.0)                 # из D (n игроков) в D'
    d2 = n * max(q - math.exp(eps) * p, 0.0) + q             # из D' в D: исход «победил новый участник»
    return max(d1, d2)


out["lotteryAsMechanism"] = {str(n): {"delta": lottery_delta(n, 0.0), "formula": 1 / (n + 1)} for n in (2, 5, 10, 100, 1000)}
print("1. Розыгрыш как механизм: δ(ε=0) при n = 2, 10, 100:", [round(lottery_delta(n, 0.0), 4) for n in (2, 10, 100)])

# ---------- 2. Счётный запрос: число участников раунда ----------
SAMPLES = 200_000
eps_grid = np.array([0.05, 0.1, 0.2, 0.5, 1.0, 2.0, 5.0])
true_count = int(participants_per_round[0])
lap_mae, geo_mae, attack_acc, attack_theory = [], [], [], []
for eps in eps_grid:
    lap_mae.append(float(np.abs(laplace(1 / eps, SAMPLES)).mean()))
    geo_mae.append(float(np.abs(geometric(eps, SAMPLES)).mean()))
    # Разностная атака: противник знает всё, кроме участия одной записи, и по зашумлённому ответу
    # решает, участвовала ли она (порог посередине между двумя гипотезами).
    without = true_count - 1 + laplace(1 / eps, SAMPLES)
    with_ = true_count + laplace(1 / eps, SAMPLES)
    thr = true_count - 0.5
    attack_acc.append(float(((without < thr).mean() + (with_ >= thr).mean()) / 2))
    attack_theory.append(1 - 0.5 * math.exp(-eps / 2))
out["countQuery"] = {"trueCount": true_count, "eps": eps_grid.tolist(), "laplaceMAE": lap_mae, "geometricMAE": geo_mae,
                     "attackAccuracy": attack_acc, "attackAccuracyTheory": attack_theory}
print("2. Число участников (истина %d): MAE Лапласа при ε=0.1 / 1: %.2f / %.2f; точность разностной атаки %.3f / %.3f" %
      (true_count, lap_mae[1], lap_mae[4], attack_acc[1], attack_acc[4]))

fig, axes = plt.subplots(1, 2, figsize=(W, 3.15))
axes[0].loglog(eps_grid, lap_mae, "o", color=BLUE, label="механизм Лапласа, опыт")
axes[0].loglog(eps_grid, 1 / eps_grid, "-", color=BLUE, alpha=0.6, label="теория: 1/ε")
axes[0].loglog(eps_grid, geo_mae, "s", color=ORANGE, label="геометрический механизм, опыт")
axes[0].loglog(eps_grid, 2 * np.exp(-eps_grid) / (1 - np.exp(-2 * eps_grid)), "-", color=ORANGE, alpha=0.6,
               label="теория: 2e^(−ε)/(1−e^(−2ε))")
axes[0].set_xlabel("параметр приватности ε")
axes[0].set_ylabel("средняя абсолютная ошибка, участников")
axes[0].set_title("Точность ответа «число участников раунда»")
axes[0].legend()
axes[1].semilogx(eps_grid, attack_acc, "o", color=RED, label="успех атаки, опыт")
axes[1].semilogx(eps_grid, attack_theory, "-", color=RED, alpha=0.6, label="теория: 1 − ½·e^(−ε/2)")
axes[1].axhline(0.5, color=GREY, ls="--", lw=1, label="случайное угадывание")
axes[1].axhline(1.0, color="black", ls=":", lw=1, label="без защиты")
axes[1].set_xlabel("параметр приватности ε")
axes[1].set_ylabel("доля верных ответов противника")
axes[1].set_title("Разностная атака на участие одной записи")
axes[1].legend()
save(fig, "dp_count_query.png")

# ---------- 3. Эмпирическая проверка гарантии: оценка потерь приватности по выборке ----------
audit = {}
fig, axes = plt.subplots(1, 2, figsize=(W, 3.15))
for ax, eps in zip(axes, (0.5, 1.0)):
    a = true_count + geometric(eps, 2_000_000)
    b = true_count - 1 + geometric(eps, 2_000_000)
    # Только значения, наблюдавшиеся не менее 2000 раз в обеих выборках: там оценка отношения устойчива.
    ks = np.array([k for k in range(true_count - 30, true_count + 31) if min((a == k).sum(), (b == k).sum()) >= 2000])
    pa = np.array([(a == k).mean() for k in ks])
    pb = np.array([(b == k).mean() for k in ks])
    loss = np.log(pa / pb)
    audit[str(eps)] = {"maxAbsLoss": float(np.abs(loss).max()), "eps": eps}
    ax.bar(ks - 0.2, pa, 0.4, color=BLUE, label="запись участвует")
    ax.bar(ks + 0.2, pb, 0.4, color=ORANGE, label="запись не участвует")
    ax2 = ax.twinx()
    ax2.plot(ks, loss, "o-", color=RED, ms=3, lw=1)
    ax2.axhline(eps, color=RED, ls="--", lw=1)
    ax2.axhline(-eps, color=RED, ls="--", lw=1)
    ax2.set_ylim(-1.6 * eps, 1.6 * eps)
    ax2.set_ylabel("ln(P / Q)", color=RED)
    ax2.grid(False)
    ax2.spines["right"].set_visible(True)
    ax.set_xlabel("опубликованное число участников")
    ax.set_ylabel("вероятность")
    ax.set_title("ε = %.1f: max |ln(P/Q)| = %.3f" % (eps, np.abs(loss).max()))
    ax.set_ylim(0, ax.get_ylim()[1] * 1.3)
    ax.legend(loc="upper left", fontsize=7.5)
save(fig, "dp_audit.png")
out["audit"] = audit
print("3. Аудит геометрического механизма: max |ln(P/Q)| =", {k: round(v["maxAbsLoss"], 3) for k, v in audit.items()})

# ---------- 4. Гистограмма и суммарный запрос с усечением ----------
total_by_account = tickets.sum(axis=0)                       # билетов на запись за все раунды
bins = np.arange(0, 421, 30)
hist_true, _ = np.histogram(total_by_account, bins=bins)
fig, axes = plt.subplots(1, 2, figsize=(W, 3.15))
centers = (bins[:-1] + bins[1:]) / 2
axes[0].bar(centers, hist_true, 26, color=GREY, alpha=0.5, label="истинная гистограмма")
hist_err = {}
for eps, c, off in ((0.1, RED, -6), (1.0, BLUE, 6)):
    noisy = hist_true + laplace(1 / eps, (2000, len(hist_true)))   # добавление/удаление записи меняет одну ячейку на 1
    hist_err[str(eps)] = float(np.abs(noisy - hist_true).mean())
    axes[0].errorbar(centers + off, noisy[0], yerr=1.96 * np.sqrt(2) / eps, fmt="o", ms=4, color=c, capsize=2,
                     label="ε = %.1f (один выпуск, 95 %% интервал)" % eps)
axes[0].set_xlabel("билетов куплено записью за 200 раундов")
axes[0].set_ylabel("число учётных записей")
axes[0].set_title("Публикация гистограммы активности")
axes[0].legend()

# Сумма билетов: вклад одной записи усекается порогом C, чувствительность равна C.
EPS_SUM = 0.05
clips = np.arange(10, 421, 10)
true_sum = float(total_by_account.sum())
bias = np.array([true_sum - np.minimum(total_by_account, c).sum() for c in clips])
noise = clips / EPS_SUM                                       # E|Lap(C/ε)| = C/ε
rmse = np.sqrt(bias ** 2 + 2 * (clips / EPS_SUM) ** 2)
best = int(clips[np.argmin(rmse)])
axes[1].plot(clips, bias, color=ORANGE, label="смещение из-за усечения")
axes[1].plot(clips, np.sqrt(2) * clips / EPS_SUM, color=BLUE, label="СКО шума Лапласа")
axes[1].plot(clips, rmse, color=RED, lw=2, label="полная ошибка (RMSE)")
axes[1].axvline(best, color=GREY, ls="--", lw=1)
axes[1].annotate("оптимум C = %d" % best, (best, rmse.min()), xytext=(best + 25, rmse.min() * 2.2),
                 arrowprops={"arrowstyle": "->", "color": GREY}, fontsize=8)
axes[1].set_yscale("log")
axes[1].set_xlabel("порог усечения вклада одной записи C, билетов")
axes[1].set_ylabel("ошибка суммы, билетов")
axes[1].set_title("Сумма проданных билетов (%d), ε = %.2f" % (true_sum, EPS_SUM))
axes[1].legend()
save(fig, "dp_histogram_clipping.png")
out["histogram"] = {"bins": bins.tolist(), "true": hist_true.tolist(), "meanAbsErrorPerBin": hist_err}
out["clippedSum"] = {"eps": EPS_SUM, "trueSum": true_sum, "bestClip": best, "bestRMSE": float(rmse.min()),
                     "relativeError": float(rmse.min() / true_sum), "maxContribution": int(total_by_account.max())}
print("4. Гистограмма: средняя ошибка на ячейку", {k: round(v, 2) for k, v in hist_err.items()},
      "| сумма: оптимальный порог C = %d, RMSE = %.0f (%.2f %%)" % (best, rmse.min(), 100 * rmse.min() / true_sum))

# ---------- 5. Композиция: публикация статистики после каждого раунда ----------
EPS0, DELTA = 0.1, 1e-6
ks = np.arange(1, T + 1)
basic = ks * EPS0
advanced = np.sqrt(2 * ks * math.log(1 / DELTA)) * EPS0 + ks * EPS0 * (math.exp(EPS0) - 1)
rho = EPS0 ** 2 / 2                                           # ε-ДП влечёт (ε²/2)-zCDP
zcdp = ks * rho + 2 * np.sqrt(ks * rho * math.log(1 / DELTA))
fig, axes = plt.subplots(1, 2, figsize=(W, 3.15))
axes[0].plot(ks, basic, color=RED, label="последовательная композиция: kε")
axes[0].plot(ks, advanced, color=ORANGE, label="усиленная композиция (δ = 10⁻⁶)")
axes[0].plot(ks, zcdp, color=GREEN, label="zCDP-учёт (δ = 10⁻⁶)")
axes[0].set_xlabel("число опубликованных раундов k")
axes[0].set_ylabel("накопленный ε")
axes[0].set_title("Расход бюджета приватности, ε₀ = 0.1 на раунд")
axes[0].legend()
out["composition"] = {"eps0": EPS0, "delta": DELTA,
                      "at": {str(k): {"basic": float(basic[k - 1]), "advanced": float(advanced[k - 1]), "zcdp": float(zcdp[k - 1])}
                             for k in (10, 50, 100, 200)}}
print("5. Композиция, 200 раундов: базовая %.1f, усиленная %.2f, zCDP %.2f" % (basic[-1], advanced[-1], zcdp[-1]))

# ---------- 6. Локальная модель: рандомизированный ответ без доверенного агрегатора ----------
def randomized_response(bits, eps):
    """Каждый узел сообщает истинный бит с вероятностью e^ε/(1+e^ε); возвращает несмещённую оценку суммы."""
    p = math.exp(eps) / (1 + math.exp(eps))
    keep = rng.random(bits.shape) < p
    reported = np.where(keep, bits, 1 - bits)
    return (reported.sum(axis=-1) - (1 - p) * bits.shape[-1]) / (2 * p - 1)


sizes = np.array([50, 100, 200, 500, 1000, 2000, 5000])
EPS_L = 1.0
rmse_local, rmse_central = [], []
for m in sizes:
    bits = (rng.random(m) < 0.24).astype(int)
    est = randomized_response(np.broadcast_to(bits, (4000, m)), EPS_L)
    rmse_local.append(float(np.sqrt(((est - bits.sum()) ** 2).mean())))
    rmse_central.append(float(np.sqrt((laplace(1 / EPS_L, 4000) ** 2).mean())))
p1 = math.exp(EPS_L) / (1 + math.exp(EPS_L))
axes[1].loglog(sizes, rmse_local, "o", color=PURPLE, label="локальная модель, опыт")
axes[1].loglog(sizes, np.sqrt(sizes * p1 * (1 - p1)) / (2 * p1 - 1), "-", color=PURPLE, alpha=0.6, label="теория: √(M·p(1−p))/(2p−1)")
axes[1].loglog(sizes, rmse_central, "s", color=BLUE, label="центральная модель (Лаплас), опыт")
axes[1].loglog(sizes, np.full(len(sizes), math.sqrt(2) / EPS_L), "-", color=BLUE, alpha=0.6, label="теория: √2/ε")
axes[1].set_xlabel("число узлов M")
axes[1].set_ylabel("RMSE оценки числа участников")
axes[1].set_title("Цена отсутствия доверенного агрегатора, ε = 1")
axes[1].set_ylim(1, 400)
axes[1].yaxis.set_minor_formatter(NullFormatter())
axes[1].legend(loc="upper left", fontsize=7.5)
save(fig, "dp_composition_local.png")
out["localVsCentral"] = {"eps": EPS_L, "sizes": sizes.tolist(), "rmseLocal": rmse_local, "rmseCentral": rmse_central}
print("6. Локальная и центральная модели при M = 500: RMSE %.1f против %.2f" % (rmse_local[3], rmse_central[3]))

# ---------- 7. Лотерея как экспоненциальный механизм ----------
# Заявки (ставки) участников b_i ∈ [0, 1]; победитель выбирается с вероятностью ∝ exp(ε b_i / 2).
# ε = 0 — равновероятная лотерея (заявки полностью скрыты), ε → ∞ — аукцион «побеждает наибольшая заявка».
bids = np.sort(rng.random(10))[::-1]


def exp_mech(b, eps):
    w = np.exp(eps * (b - b.max()) / 2)
    return w / w.sum()


eps_em = np.logspace(-2, 2, 81)
welfare = np.array([(exp_mech(bids, e) * bids).sum() for e in eps_em])
p_top = np.array([exp_mech(bids, e)[0] for e in eps_em])
# Наибольшая потеря приватности: одна заявка меняется произвольно в [0, 1] (перебор по сетке).
grid = np.linspace(0, 1, 41)
worst_loss, lie_gain = [], []
for e in eps_em:
    worst = 0.0
    for j in range(len(bids)):
        for v in grid:
            alt = bids.copy()
            alt[j] = v
            worst = max(worst, float(np.abs(np.log(exp_mech(bids, e) / exp_mech(alt, e))).max()))
    worst_loss.append(worst)
    # Выгода от завышения собственной заявки до 1 для участника с наименьшей заявкой.
    alt = bids.copy()
    alt[-1] = 1.0
    lie_gain.append(float(exp_mech(alt, e)[-1] / exp_mech(bids, e)[-1]))
fig, axes = plt.subplots(1, 2, figsize=(W, 3.15))
axes[0].semilogx(eps_em, welfare, color=BLUE, label="ожидаемая заявка победителя")
axes[0].semilogx(eps_em, p_top, color=GREEN, label="вероятность победы наибольшей заявки")
axes[0].axhline(bids.mean(), color=GREY, ls="--", lw=1)
axes[0].axhline(bids.max(), color=GREY, ls=":", lw=1)
axes[0].set_xlabel("параметр приватности ε")
axes[0].set_title("От равновероятной лотереи к аукциону")
axes[0].set_ylim(0, 1.3)
axes[0].legend(loc="upper left", fontsize=7.5)
axes[1].loglog(eps_em, worst_loss, color=RED, lw=6, alpha=0.35, label="наибольшая потеря приватности (перебор)")
axes[1].loglog(eps_em, eps_em, "--", color=RED, alpha=0.6, label="граница ε")
axes[1].loglog(eps_em, np.log(lie_gain), color=PURPLE, label="ln выигрыша от завышения заявки")
axes[1].set_xlabel("параметр приватности ε")
axes[1].set_ylabel("логарифм отношения вероятностей")
axes[1].set_title("ε ограничивает и утечку, и выгоду от обмана")
axes[1].legend()
save(fig, "dp_exponential_mechanism.png")
E5 = (0.01, 0.1, 1.0, 10.0, 100.0)
out["exponentialMechanism"] = {"bids": bids.tolist(), "eps": list(E5),
                               "welfare": [float((exp_mech(bids, e) * bids).sum()) for e in E5],
                               "pTop": [float(exp_mech(bids, e)[0]) for e in E5],
                               "worstLossOverEps": float(max(w / e for w, e in zip(worst_loss, eps_em)))}
print("7. Экспоненциальный механизм: max(потеря/ε) = %.3f; ожидаемая заявка победителя при ε = 0.01 / 1 / 100: %.3f / %.3f / %.3f" %
      (out["exponentialMechanism"]["worstLossOverEps"], *[out["exponentialMechanism"]["welfare"][i] for i in (0, 2, 4)]))

(RESULTS / "privacy.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
print("Результаты сохранены в experiments/results/privacy.json")
