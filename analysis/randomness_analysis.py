"""Статистический анализ источников случайности лотереи.

Вход:  experiments/results/randomness.json (scripts/collect-randomness.js),
       experiments/results/besu.json       (scripts/besu-experiment.js).
Выход: experiments/results/randomness-stats.json и графики в docs/figures/.

Запуск: python analysis/randomness_analysis.py            (расчёт и графики)
        python analysis/randomness_analysis.py --plots-only (только графики по сохранённому JSON)
"""
import bz2
import json
import lzma
import math
import textwrap
import os
import sys
import zlib
from collections import Counter

import matplotlib.pyplot as plt
import numpy as np
from scipy.stats import chi2, chisquare, kstest

from nist import ALPHA, run_battery
from style import BLUE, GREEN, GREY, ORANGE, PURPLE, RED, RESULTS, W, save

rnd = json.loads((RESULTS / "randomness.json").read_text(encoding="utf-8"))
besu = json.loads((RESULTS / "besu.json").read_text(encoding="utf-8"))
N = rnd["n"]


def hex_to_bytes(values, width):
    return b"".join(int(v, 16).to_bytes(width, "big") for v in values)


def to_bits(data: bytes):
    return np.unpackbits(np.frombuffer(data, dtype=np.uint8))


# ---------- 1. Источники ----------
besu_const = besu["network"]["mixHashes"][0]
n_words = len(rnd["hardhatPrevrandao"])
sources = {
    "prevrandao, Hardhat": hex_to_bytes(rnd["hardhatPrevrandao"], 32),
    "prevrandao, Besu QBFT": hex_to_bytes([besu_const] * n_words, 32),
    "seed commit-reveal": hex_to_bytes(rnd["commitReveal"]["seeds"], 32),
    "seed commit-reveal (1 честный)": hex_to_bytes(rnd["commitRevealOneHonest"]["seeds"], 32),
    "Poseidon(seed, entropy)": hex_to_bytes(rnd["zkLow128"], 16),
    "os.urandom (контроль)": os.urandom(n_words * 32),
    "счётчик (контроль)": b"".join(i.to_bytes(32, "big") for i in range(n_words)),
}
COLORS = dict(zip(sources, [BLUE, RED, GREEN, ORANGE, PURPLE, GREY, "#111827"]))


def compress_ratio(data: bytes):
    return {
        "zlib": len(zlib.compress(data, 9)) / len(data),
        "bz2": len(bz2.compress(data, 9)) / len(data),
        "lzma": len(lzma.compress(data, preset=9 | lzma.PRESET_EXTREME)) / len(data),
    }


def byte_stats(data: bytes):
    counts = np.bincount(np.frombuffer(data, dtype=np.uint8), minlength=256)
    p = counts / counts.sum()
    nz = p[p > 0]
    stat, pval = chisquare(counts)
    return {
        "shannonBitsPerByte": float(-(nz * np.log2(nz)).sum()),
        "minEntropyBitsPerByte": float(-math.log2(p.max())),
        "chi2": float(stat),
        "chi2P": float(pval),
    }


def autocorr(bits, max_lag=32):
    x = bits.astype(np.float64) * 2 - 1
    n = len(x)
    return [float(np.dot(x[:-k], x[k:]) / (n - k)) for k in range(1, max_lag + 1)]


def second_level(bits, block=16384):
    """Методика NIST SP 800-22, разд. 4.2: доля прошедших подпоследовательностей и равномерность P-значений."""
    m = len(bits) // block
    table = {}
    for i in range(m):
        for name, p in run_battery(bits[i * block:(i + 1) * block]).items():
            table.setdefault(name, []).append(p)
    p_hat = 1 - ALPHA
    low = p_hat - 3 * math.sqrt(p_hat * ALPHA / m)
    out = {"sequences": m, "blockBits": block, "minProportion": low, "tests": {}}
    for name, ps in table.items():
        ps = np.array(ps)
        hist = np.histogram(ps, bins=10, range=(0, 1))[0]
        stat = float(((hist - m / 10) ** 2 / (m / 10)).sum())
        out["tests"][name] = {
            "proportion": float((ps >= ALPHA).mean()),
            "uniformityP": float(chi2.sf(stat, 9)),
            "ksP": float(kstest(ps, "uniform").pvalue),
        }
    return out


stats = {"alpha": ALPHA, "n": N, "sources": {}}
print("1. Битовые последовательности")
for name, data in sources.items():
    bits = to_bits(data)
    battery = run_battery(bits)
    entry = {
        "bits": int(len(bits)),
        "onesShare": float(bits.mean()),
        "nist": battery,
        "nistPassed": int(sum(p >= ALPHA for p in battery.values())),
        "nistTotal": len(battery),
        "compression": compress_ratio(data),
        "bytes": byte_stats(data),
        "autocorr": autocorr(bits),
    }
    if len(bits) >= 64 * 16384:
        entry["secondLevel"] = second_level(bits)
    stats["sources"][name] = entry
    print(f"  {name:32s} бит: {len(bits):8d}  NIST: {entry['nistPassed']}/{entry['nistTotal']}  "
          f"zlib: {entry['compression']['zlib']:.4f}  H: {entry['bytes']['shannonBitsPerByte']:.4f}  "
          f"Hmin: {entry['bytes']['minEntropyBitsPerByte']:.3f}")

# ---------- 2. Предсказуемость prevrandao в Hardhat ----------
# Сеть Hardhat формирует prevrandao цепочкой хешей: x[i+1] = keccak256(x[i]).
from web3 import Web3

hh = rnd["hardhatPrevrandao"]
chain_hits = sum(Web3.keccak(hexstr=hh[i]).hex().removeprefix("0x") == hh[i + 1][2:] for i in range(len(hh) - 1))
stats["hardhatKeccakChain"] = {"pairs": len(hh) - 1, "matches": int(chain_hits)}
print(f"2. Hardhat: x[i+1] = keccak256(x[i]) выполняется для {chain_hits} из {len(hh) - 1} соседних пар")

# ---------- 3. Распределение индексов победителей ----------
index_sets = {
    "Lottery (prevrandao, Hardhat)": rnd["baseIndices"],
    "Commit-reveal": rnd["commitReveal"]["indices"],
    "Commit-reveal (1 честный)": rnd["commitRevealOneHonest"]["indices"],
    "zk-SNARK (в сети)": rnd["zkIndices"],
    "Poseidon (вне сети)": rnd["zkOffchainIndices"],
}
stats["indices"] = {}
print("3. Равномерность индексов победителей (хи-квадрат, df = %d)" % (N - 1))
for name, idx in index_sets.items():
    counts = np.bincount(idx, minlength=N)
    stat, pval = chisquare(counts)
    tv = 0.5 * np.abs(counts / counts.sum() - 1 / N).sum()
    stats["indices"][name] = {"rounds": len(idx), "counts": counts.tolist(), "chi2": float(stat), "p": float(pval), "tv": float(tv)}
    print(f"  {name:32s} раундов: {len(idx):5d}  chi2 = {stat:6.2f}  P = {pval:.4f}  TV = {tv:.4f}")

besu_rounds = besu["lottery"]["rounds"]
by_n = {}
for r in besu_rounds:
    by_n.setdefault(r["n"], []).append(r["winnerIndex"])
stats["besuBaseline"] = {
    "rounds": len(besu_rounds),
    "predicted": int(sum(r["winnerIndex"] == r["predictedIndex"] for r in besu_rounds)),
    "winnerByN": {str(k): sorted(set(v)) for k, v in by_n.items()},
    "distinctPrevrandao": len({r["prevrandao"] for r in besu_rounds}),
}
print("  Besu, Lottery: предсказано", stats["besuBaseline"]["predicted"], "из", len(besu_rounds), "| победитель по n:", stats["besuBaseline"]["winnerByN"])

# ---------- 4. Смещение из-за операции mod ----------
bias = []
for n in list(range(2, 1001)):
    r256, r128 = (2 ** 256) % n, (2 ** 128) % n
    # полная вариация между распределением (X mod n) и равномерным на [0, n)
    tv = lambda M, r: (r * (n - r)) / (n * M)
    bias.append({"n": n, "tv256": tv(2 ** 256, r256), "tv128": tv(2 ** 128, r128), "tv32": tv(2 ** 32, (2 ** 32) % n), "tv16": tv(2 ** 16, (2 ** 16) % n)})
stats["moduloBias"] = {"maxTv256": max(b["tv256"] for b in bias), "maxTv128": max(b["tv128"] for b in bias),
                       "maxTv32": max(b["tv32"] for b in bias), "maxTv16": max(b["tv16"] for b in bias)}
print("4. Максимальное смещение mod n (n ≤ 1000): 256 бит — %.3e, 128 бит — %.3e, 32 бита — %.3e, 16 бит — %.3e"
      % tuple(stats["moduloBias"][k] for k in ("maxTv256", "maxTv128", "maxTv32", "maxTv16")))

STATS_FILE = RESULTS / "randomness-stats.json"
if "--plots-only" in sys.argv:
    stats = json.loads(STATS_FILE.read_text(encoding="utf-8"))
    print("Режим --plots-only: статистика взята из", STATS_FILE.name)
else:
    STATS_FILE.write_text(json.dumps(stats, ensure_ascii=False, indent=1), encoding="utf-8")

# ---------- 5. Графики ----------
print("5. Графики")
names = list(sources)
tests = list(next(iter(stats["sources"].values()))["nist"])
wrap = lambda n: textwrap.fill(n.replace("Poseidon(", "Poseidon ("), 10, break_long_words=False, break_on_hyphens=True)

# 5.1 Тепловая карта P-значений
P = np.array([[stats["sources"][s]["nist"][t] for s in names] for t in tests])
fig, ax = plt.subplots(figsize=(W, 4.4))
ax.imshow(np.where(P >= ALPHA, 0.25 + 0.5 * P, 0.0), cmap="RdYlGn", vmin=0, vmax=1, aspect="auto")
for i in range(P.shape[0]):
    for j in range(P.shape[1]):
        ax.text(j, i, f"{P[i, j]:.3f}" if P[i, j] >= 0.0005 else "0", ha="center", va="center",
                color="white" if P[i, j] < ALPHA else "black", fontsize=8.5)
ax.set_xticks(range(len(names)), [wrap(n) for n in names], fontsize=8)
ax.set_yticks(range(len(tests)), tests, fontsize=8.5)
ax.tick_params(length=0)
for side in ax.spines.values():
    side.set_visible(False)
ax.set_xticks(np.arange(-0.5, len(names)), minor=True)
ax.set_yticks(np.arange(-0.5, len(tests)), minor=True)
ax.grid(which="minor", color="white", lw=1.5)
ax.tick_params(which="minor", length=0)
ax.grid(False)
ax.set_title("P-значения тестов NIST SP 800-22 (красный — тест не пройден)")
save(fig, "nist_heatmap.png")

# 5.2 Сжимаемость (верхняя оценка колмогоровской сложности)
fig, ax = plt.subplots(figsize=(W, 3.3))
w = 0.26
for k, (alg, col) in enumerate((("zlib", BLUE), ("bz2", ORANGE), ("lzma", GREEN))):
    vals = [stats["sources"][s]["compression"][alg] for s in names]
    ax.bar(np.arange(len(names)) + (k - 1) * w, vals, w, label=alg, color=col)
ax.axhline(1.0, color=RED, lw=1, ls="--")
ax.set_xticks(range(len(names)), [wrap(n) for n in names], fontsize=8)
ax.set_ylabel("доля от исходного размера")
ax.set_title("Сжимаемость последовательностей — оценка сверху колмогоровской сложности")
ax.set_ylim(0, 1.25)
ax.legend(ncol=3, loc="upper center")
save(fig, "compression.png")

# 5.3 Гистограммы индексов победителей
fig, axes = plt.subplots(2, 2, figsize=(W, 4.7), sharey=False)
axes = axes.ravel()
plots = [("Lottery (prevrandao, Hardhat)", BLUE), ("Commit-reveal", GREEN), ("Commit-reveal (1 честный)", ORANGE), ("Poseidon (вне сети)", PURPLE)]
for ax, (name, col) in zip(axes, plots):
    e = stats["indices"][name]
    ax.bar(range(N), e["counts"], color=col)
    exp = e["rounds"] / N
    sd = math.sqrt(exp * (1 - 1 / N))
    ax.axhline(exp, color="black", lw=1)
    ax.axhspan(exp - 2 * sd, exp + 2 * sd, color="black", alpha=0.08)
    ax.set_title(f"{name}\nχ² = {e['chi2']:.1f}, P = {e['p']:.2f}", fontsize=9)
    ax.set_ylabel("число побед")
    ax.set_xticks(range(N))
    ax.set_xlabel("индекс победителя")
fig.suptitle("Распределение индексов победителей (n = 10); линия — ожидание, полоса — ± 2σ", fontsize=9.5, fontweight="bold")
save(fig, "winner_histograms.png")

# 5.4 Besu: предопределённый победитель
fig, axes = plt.subplots(1, 2, figsize=(W, 3.15))
ns = np.arange(2, 61)
c = int(besu_const, 16)
axes[0].step(ns, [c % int(k) for k in ns], where="mid", color=RED, label="C mod n")
axes[0].plot(ns, ns - 1, color=GREY, ls=":", label="последний вошедший (n − 1)")
obs = sorted((int(k), v[0]) for k, v in stats["besuBaseline"]["winnerByN"].items())
axes[0].scatter([o[0] for o in obs], [o[1] for o in obs], color="black", zorder=5, label="наблюдалось в сети Besu")
axes[0].set_xlabel("число участников n")
axes[0].set_ylabel("индекс победителя")
axes[0].set_title("Besu QBFT: победитель = C mod n (C — константа)")
axes[0].legend()
vals = [int(v, 16) % N for v in rnd["hardhatPrevrandao"][:120]]
axes[1].plot(vals, ".", color=BLUE, label="Hardhat: prevrandao mod 10")
axes[1].plot([c % N] * 120, "-", color=RED, label="Besu QBFT: prevrandao mod 10")
axes[1].set_xlabel("номер блока")
axes[1].set_ylabel("индекс победителя при n = 10")
axes[1].set_title("Одно и то же выражение в двух сетях")
axes[1].legend(loc="upper right")
save(fig, "besu_predictability.png")

# 5.5 Автокорреляция
fig, ax = plt.subplots(figsize=(W, 3.0))
for name in ("prevrandao, Hardhat", "seed commit-reveal", "Poseidon(seed, entropy)", "счётчик (контроль)"):
    ax.plot(range(1, 33), stats["sources"][name]["autocorr"], marker="o", ms=3, label=name, color=COLORS[name])
bound = 3 / math.sqrt(stats["sources"]["seed commit-reveal"]["bits"])
ax.axhspan(-bound, bound, color=GREY, alpha=0.2, label="±3σ для 204 800 бит")
ax.set_ylim(-0.08, 0.08)
ax.set_xlabel("сдвиг, бит")
ax.set_ylabel("коэффициент автокорреляции")
ax.set_title("Автокорреляция битовых последовательностей")
ax.legend(ncol=2)
save(fig, "autocorrelation.png")

# 5.6 Смещение mod n
fig, ax = plt.subplots(figsize=(W, 3.0))
xs = [b["n"] for b in bias]
for key, lab, col in (("tv16", "16 бит", RED), ("tv32", "32 бита", ORANGE), ("tv128", "128 бит (схема zk-SNARK)", PURPLE),
                      ("tv256", "256 бит (keccak256, prevrandao)", BLUE)):
    ax.semilogy(xs, [max(b[key], 1e-90) for b in bias], label=lab, color=col, lw=1)
ax.set_xlabel("число участников n")
ax.set_ylabel("расстояние полной вариации")
ax.set_title("Смещение распределения X mod n в зависимости от разрядности X")
ax.legend(ncol=2, loc="center", bbox_to_anchor=(0.55, 0.72))
save(fig, "modulo_bias.png")

# 5.7 Второй уровень NIST: доля прошедших подпоследовательностей
fig, ax = plt.subplots(figsize=(W, 3.0))
lvl = {k: v["secondLevel"] for k, v in stats["sources"].items() if "secondLevel" in v}
w = 0.8 / len(lvl)
for k, (name, sl) in enumerate(lvl.items()):
    ax.bar(np.arange(len(tests)) + (k - len(lvl) / 2 + 0.5) * w, [sl["tests"][t]["proportion"] for t in tests], w,
           label=name, color=COLORS[name])
ax.axhline(next(iter(lvl.values()))["minProportion"], color=RED, ls="--", lw=1, label="нижняя граница NIST")
ax.set_ylim(0, 1.08)
short = ["Частотный", "Частотный\nв блоках", "Серий", "Длинной\nсерии", "Сериаль-\nный, P1", "Сериаль-\nный, P2",
         "Прибл.\nэнтропии", "Сумм\n(прямой)", "Сумм\n(обратный)"]
ax.set_xticks(range(len(tests)), short if len(short) == len(tests) else tests, fontsize=7.6)
ax.set_ylabel("доля прошедших")
ax.set_title("Доля подпоследовательностей (64 × 16 384 бит), прошедших тест")
fig.legend(*ax.get_legend_handles_labels(), ncol=3, loc="outside lower center")
save(fig, "nist_proportion.png")
print("Готово: experiments/results/randomness-stats.json")
