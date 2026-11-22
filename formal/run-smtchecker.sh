#!/usr/bin/env bash
# Формальная проверка контрактов модулем SMTChecker (solc >= 0.8.39, z3 в PATH).
# Запуск: bash formal/run-smtchecker.sh [путь_к_solc]
cd "$(dirname "$0")/.."
SOLC=${1:-${SOLC:-solc}}
{ command -v "$SOLC" >/dev/null 2>&1 || [ -x "$SOLC" ]; } || { echo "Не найден компилятор: $SOLC" >&2; exit 1; }
command -v z3 >/dev/null || { echo "Не найден z3 в PATH" >&2; exit 1; }
OPTS="--model-checker-engine chc --model-checker-solvers z3 --model-checker-timeout ${SMT_TIMEOUT:-20000} --model-checker-show-proved-safe --model-checker-show-unproved"
mkdir -p formal/results
for f in formal/RandomnessSpec.sol contracts/Lottery.sol contracts/LotteryCommitReveal.sol contracts/LotteryZK.sol; do
  name=$(basename "$f" .sol)
  echo "== $f =="
  "$SOLC" $OPTS --model-checker-targets assert,underflow,overflow,divByZero,outOfBounds "$f" > "formal/results/smtchecker-$name.txt" 2>&1
  grep -cE "^Info: CHC: .* (is safe|check is safe)" "formal/results/smtchecker-$name.txt" | sed 's/^/  доказано безопасных проверок: /'
  grep -E "^Warning: CHC" "formal/results/smtchecker-$name.txt" | sort | uniq -c | sed 's/^/  /'
done
