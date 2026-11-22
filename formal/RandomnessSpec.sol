// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;

/// @title Формальная спецификация арифметики розыгрыша
/// @notice Контракт не развёртывается: его утверждения (assert) доказываются
///         модулем SMTChecker компилятора solc (движок CHC, решатель Z3).
///         Запуск: bash formal/run-smtchecker.sh
contract RandomnessSpec {
    uint256 constant QBFT_MIX_HASH = 0x63746963616c2062797a616e74696e65206661756c7420746f6c6572616e6365;

    /// S1. Индекс победителя всегда попадает в границы массива участников.
    function indexInRange(uint256 randomness, uint256 n) external pure {
        require(n > 0);
        assert(randomness % n < n);
    }

    /// S2. В сети Besu (QBFT) block.prevrandao — константа, поэтому при одинаковом
    ///     числе участников победитель одинаков в любых двух блоках.
    function besuWinnerIsConstant(uint256 n) external pure {
        require(n > 0);
        uint256 indexInBlockA = QBFT_MIX_HASH % n;
        uint256 indexInBlockB = QBFT_MIX_HASH % n;
        assert(indexInBlockA == indexInBlockB);
    }

    /// S3. Расчёты commit-reveal: сумма начислений в pickWinner() вместе с уже
    ///     возвращёнными залогами в точности равна сумме взносов (сохранение средств).
    function commitRevealConservation(uint256 total, uint256 n, uint256 ticket, uint256 deposit) external pure {
        require(n > 0 && n <= total && total <= 1000);
        require(ticket <= 1e24 && deposit <= 1e24);
        uint256 forfeited = (total - n) * deposit;
        uint256 share = forfeited / n;
        uint256 prize = total * ticket + (forfeited - share * n);
        assert(share * n + prize + n * deposit == total * (ticket + deposit));
    }

    /// S4. Расчёты zk-лотереи при срыве розыгрыша: билеты и залог организатора
    ///     распределяются без остатка.
    function zkSlashingConservation(uint256 n, uint256 ticket, uint256 bond) external pure {
        require(n > 0 && n <= 100000);
        require(ticket <= 1e24 && bond <= 1e27);
        uint256 share = bond / n;
        uint256 toPlayers = n * (ticket + share);
        uint256 toOperator = bond - share * n;
        assert(toPlayers + toOperator == n * ticket + bond);
    }

    /// S5. Деление с остатком однозначно: ограничения схемы Circom
    ///     low = q * n + w, w < n задают единственную пару (q, w).
    function divisionIsUnique(uint128 low, uint32 n, uint128 q, uint32 w) external pure {
        require(w < n);
        require(uint256(q) * n + w == low);
        assert(w == low % n);
        assert(q == low / n);
    }
}

/// @notice Отрицательный пример: утверждение «производитель блока не может сделать
///         победителем заранее выбранного участника» ложно — SMTChecker строит контрпример.
contract ManipulationCounterexample {
    function validatorCannotChooseWinner(uint256 prevrandao) external pure {
        uint256 n = 10;
        uint256 target = 7;
        assert(prevrandao % n != target);
    }
}
