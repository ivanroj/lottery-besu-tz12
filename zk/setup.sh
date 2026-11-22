#!/usr/bin/env bash
# Компиляция схемы и учебная доверенная установка (trusted setup) Groth16.
# Запуск: bash zk/setup.sh   (нужен circom >= 2.1 в PATH или переменная CIRCOM)
set -euo pipefail
cd "$(dirname "$0")/.."

CIRCOM=${CIRCOM:-circom}
SNARKJS="node node_modules/snarkjs/build/cli.cjs"
B=zk/build
mkdir -p $B

echo "== 1. Компиляция схемы =="
$CIRCOM circuits/lottery_draw.circom --r1cs --wasm --sym -o $B

echo "== 2. Powers of Tau (фаза 1) =="
$SNARKJS powersoftau new bn128 12 $B/pot12_0000.ptau
$SNARKJS powersoftau contribute $B/pot12_0000.ptau $B/pot12_0001.ptau --name="lottery-tz12" -e="$(head -c 64 /dev/urandom | base64)"
$SNARKJS powersoftau prepare phase2 $B/pot12_0001.ptau $B/pot12_final.ptau

echo "== 3. Groth16 setup (фаза 2) =="
$SNARKJS groth16 setup $B/lottery_draw.r1cs $B/pot12_final.ptau $B/lottery_draw_0000.zkey
$SNARKJS zkey contribute $B/lottery_draw_0000.zkey $B/lottery_draw_final.zkey --name="lottery-tz12" -e="$(head -c 64 /dev/urandom | base64)"
$SNARKJS zkey export verificationkey $B/lottery_draw_final.zkey $B/verification_key.json

echo "== 4. Экспорт Solidity-верификатора =="
$SNARKJS zkey export solidityverifier $B/lottery_draw_final.zkey contracts/Groth16Verifier.sol

echo "== 5. Сведения о схеме =="
$SNARKJS r1cs info $B/lottery_draw.r1cs
