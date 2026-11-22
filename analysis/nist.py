"""Статистические тесты случайности битовых последовательностей (подмножество NIST SP 800-22 rev. 1a).

Каждая функция принимает numpy-массив битов (0/1) и возвращает P-значение.
Гипотеза H0 «последовательность случайна» отвергается при P < ALPHA.
Реализация проверена на контрольных примерах из стандарта (см. test_nist.py).
"""
import math

import numpy as np
from scipy.special import erfc, gammaincc
from scipy.stats import norm

ALPHA = 0.01


def bytes_to_bits(data: bytes) -> np.ndarray:
    return np.unpackbits(np.frombuffer(data, dtype=np.uint8))


def monobit(bits) -> float:
    """Частотный тест: доля единиц должна быть близка к 1/2."""
    n = len(bits)
    s = abs(int(np.sum(bits)) * 2 - n) / math.sqrt(n)
    return float(erfc(s / math.sqrt(2)))


def block_frequency(bits, m: int = 128) -> float:
    """Частотный тест в блоках длины m."""
    n = len(bits)
    nb = n // m
    pi = np.asarray(bits[: nb * m], dtype=float).reshape(nb, m).mean(axis=1)
    chi2 = 4.0 * m * float(np.sum((pi - 0.5) ** 2))
    return float(gammaincc(nb / 2.0, chi2 / 2.0))


def runs(bits) -> float:
    """Тест серий: число непрерывных серий одинаковых битов."""
    n = len(bits)
    pi = float(np.mean(bits))
    if abs(pi - 0.5) >= 2.0 / math.sqrt(n):
        return 0.0
    v = 1 + int(np.sum(bits[1:] != bits[:-1]))
    return float(erfc(abs(v - 2.0 * n * pi * (1 - pi)) / (2.0 * math.sqrt(2.0 * n) * pi * (1 - pi))))


def longest_run(bits) -> float:
    """Тест на самую длинную серию единиц в блоке."""
    n = len(bits)
    if n < 128:
        raise ValueError("нужно не менее 128 бит")
    if n < 6272:
        m, lo, probs = 8, 1, [0.2148, 0.3672, 0.2305, 0.1875]
    elif n < 750000:
        m, lo, probs = 128, 4, [0.1174, 0.2430, 0.2493, 0.1752, 0.1027, 0.1124]
    else:
        m, lo, probs = 10000, 10, [0.0882, 0.2092, 0.2483, 0.1933, 0.1208, 0.0675, 0.0727]
    k = len(probs) - 1
    nb = n // m
    blocks = np.asarray(bits[: nb * m]).reshape(nb, m)
    counts = np.zeros(k + 1)
    for block in blocks:
        best = cur = 0
        for b in block:
            cur = cur + 1 if b else 0
            if cur > best:
                best = cur
        counts[min(max(best - lo, 0), k)] += 1
    expected = nb * np.array(probs)
    chi2 = float(np.sum((counts - expected) ** 2 / expected))
    return float(gammaincc(k / 2.0, chi2 / 2.0))


def _pattern_counts(bits, m: int) -> np.ndarray:
    """Частоты всех перекрывающихся m-битных шаблонов (последовательность замкнута в кольцо)."""
    n = len(bits)
    if m == 0:
        return np.array([n])
    ext = np.concatenate([bits, bits[: m - 1]]).astype(np.int64)
    idx = np.zeros(n, dtype=np.int64)
    for j in range(m):
        idx = (idx << 1) | ext[j : j + n]
    return np.bincount(idx, minlength=1 << m)


def _psi2(bits, m: int) -> float:
    if m <= 0:
        return 0.0
    n = len(bits)
    v = _pattern_counts(bits, m).astype(float)
    return float((1 << m) / n * np.sum(v * v) - n)


def serial(bits, m: int = 5):
    """Сериальный тест: равномерность m-битных шаблонов. Возвращает (P1, P2)."""
    p0, p1, p2 = _psi2(bits, m), _psi2(bits, m - 1), _psi2(bits, m - 2)
    d1 = p0 - p1
    d2 = p0 - 2 * p1 + p2
    return float(gammaincc(2.0 ** (m - 2), d1 / 2.0)), float(gammaincc(2.0 ** (m - 3), d2 / 2.0))


def approximate_entropy(bits, m: int = 5) -> float:
    """Тест приближённой энтропии: сравнение частот шаблонов длины m и m+1."""
    n = len(bits)

    def phi(k):
        c = _pattern_counts(bits, k).astype(float) / n
        c = c[c > 0]
        return float(np.sum(c * np.log(c)))

    apen = phi(m) - phi(m + 1)
    chi2 = 2.0 * n * (math.log(2) - apen)
    return float(gammaincc(2.0 ** (m - 1), chi2 / 2.0))


def cumulative_sums(bits, reverse: bool = False) -> float:
    """Тест кумулятивных сумм: максимальное отклонение случайного блуждания от нуля."""
    n = len(bits)
    x = 2 * np.asarray(bits, dtype=np.int64) - 1
    if reverse:
        x = x[::-1]
    z = int(np.max(np.abs(np.cumsum(x))))
    if z == 0:
        return 0.0
    sq = math.sqrt(n)
    k1 = np.arange(int(math.floor((-n / z + 1) / 4)), int(math.floor((n / z - 1) / 4)) + 1)
    k2 = np.arange(int(math.floor((-n / z - 3) / 4)), int(math.floor((n / z - 1) / 4)) + 1)
    s1 = np.sum(norm.cdf((4 * k1 + 1) * z / sq) - norm.cdf((4 * k1 - 1) * z / sq))
    s2 = np.sum(norm.cdf((4 * k2 + 3) * z / sq) - norm.cdf((4 * k2 + 1) * z / sq))
    return float(1.0 - s1 + s2)


def run_battery(bits) -> dict:
    """Запускает все тесты и возвращает словарь «название -> P-значение»."""
    bits = np.asarray(bits, dtype=np.uint8)
    s1, s2 = serial(bits, 5)
    return {
        "Частотный (monobit)": monobit(bits),
        "Частотный в блоках (M=128)": block_frequency(bits, 128),
        "Серий (runs)": runs(bits),
        "Самая длинная серия единиц": longest_run(bits),
        "Сериальный (m=5), P1": s1,
        "Сериальный (m=5), P2": s2,
        "Приближённой энтропии (m=5)": approximate_entropy(bits, 5),
        "Кумулятивных сумм (прямой)": cumulative_sums(bits),
        "Кумулятивных сумм (обратный)": cumulative_sums(bits, reverse=True),
    }
