pragma circom 2.1.6;

include "../node_modules/circomlib/circuits/poseidon.circom";
include "../node_modules/circomlib/circuits/bitify.circom";
include "../node_modules/circomlib/circuits/comparators.circom";

// Доказательство честности розыгрыша лотереи.
//
// Организатор знает секретное зерно `seed` и доказывает (не раскрывая его), что:
//   1) commitment = Poseidon(seed)             — зерно зафиксировано до начала продажи билетов;
//   2) r = Poseidon(seed, entropy)             — случайность получена из зерна и публичной энтропии участников;
//   3) winnerIndex = (младшие 128 бит r) mod n — индекс победителя вычислен правильно;
//   4) 0 <= winnerIndex < n.
//
// Публичные входы: commitment, entropy, n, winnerIndex. Приватные: seed, quotient.
template LotteryDraw() {
    signal input seed;        // приватный
    signal input quotient;    // приватный: частное от деления (младшие 128 бит r) на n

    signal input commitment;  // публичный
    signal input entropy;     // публичный
    signal input n;           // публичный: число участников
    signal input winnerIndex; // публичный

    // 1. Проверка обязательства.
    component commitHash = Poseidon(1);
    commitHash.inputs[0] <== seed;
    commitHash.out === commitment;

    // 2. Псевдослучайное значение.
    component rnd = Poseidon(2);
    rnd.inputs[0] <== seed;
    rnd.inputs[1] <== entropy;

    // 3. Младшие 128 бит r (строгое разложение исключает неоднозначность по модулю поля).
    component rBits = Num2Bits_strict();
    rBits.in <== rnd.out;
    component low = Bits2Num(128);
    for (var i = 0; i < 128; i++) {
        low.in[i] <== rBits.out[i];
    }

    // 4. Диапазоны: n < 2^32, winnerIndex < 2^32, quotient < 2^128 — переполнение поля невозможно.
    component nBits = Num2Bits(32);
    nBits.in <== n;
    component wBits = Num2Bits(32);
    wBits.in <== winnerIndex;
    component qBits = Num2Bits(128);
    qBits.in <== quotient;

    // 5. winnerIndex < n (отсюда же следует n > 0).
    component lt = LessThan(32);
    lt.in[0] <== winnerIndex;
    lt.in[1] <== n;
    lt.out === 1;

    // 6. Деление с остатком: low = quotient * n + winnerIndex.
    signal prod;
    prod <== quotient * n;
    low.out === prod + winnerIndex;
}

component main {public [commitment, entropy, n, winnerIndex]} = LotteryDraw();
