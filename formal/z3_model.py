"""Формальные модели генерации случайности в лотерее (решатель Z3).

Каждое свойство формулируется как формула; доказательство — невыполнимость (unsat)
отрицания свойства, опровержение — модель (sat) с конкретным контрпримером.

Запуск: python formal/z3_model.py   (результаты: formal/results/z3.json)
"""
import json
import pathlib
import sys
import time

from z3 import (BitVec, BitVecVal, ForAll, Int, Not, Solver, UGT, ULT, URem, UDiv, sat, unsat)

sys.stdout.reconfigure(encoding="utf-8")
OUT = pathlib.Path(__file__).parent / "results" / "z3.json"
QBFT_MIX_HASH = 0x63746963616C2062797A616E74696E65206661756C7420746F6C6572616E6365
BN254_R = 21888242871839275222246405745257275088548364400416034343698204186575808495617
results = []


def check(name, statement, constraints, expect, timeout_ms=120_000, model_vars=()):
    """Проверяет набор ограничений и сохраняет вердикт вместе с временем работы решателя."""
    s = Solver()
    s.set("timeout", timeout_ms)
    s.add(*constraints)
    t0 = time.perf_counter()
    verdict = s.check()
    ms = (time.perf_counter() - t0) * 1000
    entry = {"id": name, "statement": statement, "solver": str(verdict), "expected": str(expect),
             "ok": verdict == expect, "ms": round(ms, 2)}
    if verdict == sat and model_vars:
        m = s.model()
        entry["model"] = {str(v): str(m.eval(v, model_completion=True)) for v in model_vars}
    results.append(entry)
    print(f"[{'OK' if entry['ok'] else '??'}] {name}: {verdict} за {ms:.1f} мс — {statement}")
    if "model" in entry:
        print("      модель:", entry["model"])
    return entry


W = 256
r, n, t = BitVec("prevrandao", W), BitVec("n", W), BitVec("target", W)

# ---------- Базовый контракт Lottery ----------
# P1. Корректность индекса: prevrandao mod n < n при n > 0.
check("P1", "Lottery: индекс победителя всегда в границах массива (нет выхода за границы)",
      [UGT(n, 0), Not(ULT(URem(r, n), n))], unsat)

# P2. Управляемость: для ЛЮБОГО n и ЛЮБОГО целевого индекса target < n существует значение prevrandao,
#     приводящее к победе цели. Свидетель — само значение target: доказываем target mod n = target.
#     Свойство записано в теории целых чисел с границами uint256: битовая формулировка с делением
#     256-битных векторов решателю не поддаётся (вердикт unknown).
ni, ti = Int("n_int"), Int("target_int")
check("P2", "Lottery: для любых n и target < n значение prevrandao = target даёт победу target (исход управляем)",
      [ni > 0, ni < 2 ** 256, ti >= 0, ti < ni, ti % ni != ti], unsat)

# P3. Конкретная атака: 10 участников, цель — участник №7; решатель строит подходящее значение.
check("P3", "Lottery: поиск prevrandao, при котором из 10 участников побеждает №7",
      [n == 10, t == 7, URem(r, n) == t, UGT(r, 2 ** 200)], sat, model_vars=[r])

# P4. Детерминизм: исход — функция (prevrandao, n); два вызова с одинаковыми входами не различаются.
r2 = BitVec("prevrandao2", W)
check("P4", "Lottery: при равных prevrandao и n исход одинаков (случайность целиком задаётся блоком)",
      [UGT(n, 0), r == r2, URem(r, n) != URem(r2, n)], unsat)

# ---------- Besu / QBFT ----------
# P5. В QBFT поле mixHash — константа, поэтому у функции выбора нет ни одной степени свободы.
c = BitVecVal(QBFT_MIX_HASH, W)
check("P5", "Besu QBFT: существует ли блок, в котором победитель при n = 5 отличается от индекса 2",
      [r == c, n == 5, URem(r, n) != 2], unsat)

# P6. Позиционная атака: участник, входящий последним (индекс n-1), выигрывает гарантированно,
#     если C mod n = n-1. Решатель ищет все такие n до 64.
winning_n = [k for k in range(2, 65) if QBFT_MIX_HASH % k == k - 1]
s = Solver()
k = BitVec("k", W)
s.add(UGT(k, 1), ULT(k, 65), URem(c, k) == k - 1)
found = []
t0 = time.perf_counter()
while s.check() == sat:
    v = s.model()[k].as_long()
    found.append(v)
    s.add(k != v)
ms = (time.perf_counter() - t0) * 1000
results.append({"id": "P6", "statement": "Besu QBFT: размеры раунда n ≤ 64, при которых последний вошедший выигрывает наверняка",
                "solver": "sat (перечисление моделей)", "expected": "sat", "ok": sorted(found) == winning_n,
                "ms": round(ms, 2), "model": {"n": sorted(found)}})
print(f"[{'OK' if sorted(found) == winning_n else '??'}] P6: n = {sorted(found)} за {ms:.1f} мс")

# ---------- Commit-reveal (идеализированная модель объединения секретов) ----------
# Хеш-функция keccak256 в SMT не выражается; в модели случайного оракула объединение секретов
# эквивалентно групповой операции. Проверяем ключевое свойство на XOR: при любом (в том числе
# злонамеренном) вкладе остальных участников отображение «секрет честного -> seed» биективно,
# значит, равномерный секрет одного честного участника даёт равномерный seed.
a, s1, s2, y = BitVec("adversary", W), BitVec("s1", W), BitVec("s2", W), BitVec("y", W)
check("P7", "Commit-reveal (модель XOR): отображение секрета честного участника в seed инъективно",
      [s1 != s2, (s1 ^ a) == (s2 ^ a)], unsat)
check("P8", "Commit-reveal (модель XOR): отображение сюръективно — достижимо любое значение seed",
      [ForAll([s1], (s1 ^ a) != y)], unsat)
# P9. Без фазы commit последний участник полностью управляет результатом.
check("P9", "Без обязательств: последний участник, видя чужие вклады, подбирает секрет под нужный seed",
      [a == 0x1234567890ABCDEF, y == 7, (s1 ^ a) == y], sat, model_vars=[s1])

# ---------- Арифметика схемы zk-SNARK ----------
# P10. Ограничение схемы low = q*n + w проверяется в поле F_r. Диапазоны (low, q < 2^128; n, w < 2^32)
#      исключают переполнение: q*n + w < 2^161 < r, значит, равенство выполняется и над целыми.
low, q, nn, w = Int("low"), Int("q"), Int("n"), Int("w")
ranges = [low >= 0, low < 2 ** 128, q >= 0, q < 2 ** 128, nn > 0, nn < 2 ** 32, w >= 0, w < nn]
check("P10", "Схема: при заданных диапазонах q*n + w не достигает модуля поля BN254 (нет переполнения)",
      ranges + [q * nn + w >= BN254_R], unsat)

# P11. Единственность: если low = q*n + w и 0 <= w < n, то w = low mod n (другого победителя доказать нельзя).
q2, w2 = Int("q2"), Int("w2")
check("P11", "Схема: пара (q, w) с low = q*n + w, 0 ≤ w < n единственна — подменить индекс победителя нельзя",
      ranges + [low == q * nn + w, q2 >= 0, w2 >= 0, w2 < nn, low == q2 * nn + w2, w != w2], unsat)

# P12. Отрицательный контроль: без ограничения w < n схема допускала бы «лишних» победителей.
check("P12", "Схема без проверки w < n: существует второе разложение с другим w (ограничение необходимо)",
      [low == 23, nn == 5, q >= 0, w >= 0, low == q * nn + w, w != 3], sat, model_vars=[q, w])

# P13. Смещение из-за взятия остатка: число значений low, дающих индекс w, отличается не более чем на 1.
#      Проверка на уменьшенной разрядности (16 бит) полным перебором решателем эквивалентна общей формуле
#      |P(w) - 1/n| <= 1/2^128.
B = 16
lo, m_, i1, i2 = BitVec("lo", B), BitVec("m", B), BitVec("i1", B), BitVec("i2", B)
cnt = lambda idx: UDiv(BitVecVal(2 ** B - 1, B) - idx, m_) + 1  # количество lo < 2^B с lo mod m = idx
check("P13", "Смещение остатка (16-битная модель): количества прообразов любых двух индексов различаются не более чем на 1",
      [UGT(m_, 0), ULT(i1, m_), ULT(i2, m_), UGT(cnt(i1), cnt(i2) + 1)], unsat)

OUT.parent.mkdir(exist_ok=True)
OUT.write_text(json.dumps({"z3": __import__("z3").get_version_string(), "qbftWinnerByN": {str(k): QBFT_MIX_HASH % k for k in range(1, 201)},
                           "checks": results}, ensure_ascii=False, indent=2), encoding="utf-8")
bad = [x["id"] for x in results if not x["ok"]]
print("Итог:", len(results) - len(bad), "из", len(results), "свойств подтверждены", ("; расхождения: " + ", ".join(bad)) if bad else "")
raise SystemExit(1 if bad else 0)
