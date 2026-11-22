"""Проверка реализации тестов на контрольных примерах из NIST SP 800-22 rev. 1a (раздел 2)."""
import numpy as np
import pytest

import nist

# Первые 100 двоичных знаков числа пи — сквозной пример стандарта.
PI100 = "1100100100001111110110101010001000100001011010001100001000110100110001001100011001100010100010111000"
RUN128 = (
    "11001100000101010110110001001100111000000000001001001101010100010001001111010110"
    "100000001101011111001100111001101101100010110010"
)


def b(s):
    return np.array([int(c) for c in s], dtype=np.uint8)


def test_monobit():
    assert nist.monobit(b(PI100)) == pytest.approx(0.109599, abs=1e-6)


def test_block_frequency():
    assert nist.block_frequency(b(PI100), 10) == pytest.approx(0.706438, abs=1e-6)


def test_runs():
    assert nist.runs(b(PI100)) == pytest.approx(0.500798, abs=1e-6)


def test_longest_run():
    assert nist.longest_run(b(RUN128)) == pytest.approx(0.180609, abs=2e-4)


def test_serial():
    p1, p2 = nist.serial(b("0011011101"), 3)
    assert p1 == pytest.approx(0.808792, abs=1e-6)
    assert p2 == pytest.approx(0.670320, abs=1e-6)


def test_approximate_entropy():
    assert nist.approximate_entropy(b(PI100), 2) == pytest.approx(0.235301, abs=1e-6)


def test_cumulative_sums():
    assert nist.cumulative_sums(b(PI100)) == pytest.approx(0.219194, abs=1e-6)
    assert nist.cumulative_sums(b(PI100), reverse=True) == pytest.approx(0.114866, abs=1e-6)


def test_constant_sequence_is_rejected():
    bits = np.zeros(4096, dtype=np.uint8)
    assert nist.monobit(bits) < nist.ALPHA
    assert nist.runs(bits) < nist.ALPHA


def test_os_urandom_passes():
    import os

    res = nist.run_battery(nist.bytes_to_bits(os.urandom(1 << 16)))
    # При alpha = 0.01 для идеального источника допускается редкий провал одного теста.
    assert sum(p < nist.ALPHA for p in res.values()) <= 1
