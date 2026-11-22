// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;

/// @title Зонд источников «случайности» блока
/// @notice Вспомогательный контракт для экспериментов: фиксирует значения, которые
///         контракт видит внутри EVM (block.prevrandao и др.), чтобы сравнить сети
///         Hardhat и Hyperledger Besu (QBFT).
contract RandomnessProbe {
    event Sample(uint256 indexed blockNumber, uint256 prevrandao, bytes32 parentHash, uint256 timestamp, address coinbase);

    /// @notice Записывает в журнал значения текущего блока.
    function sample() external {
        emit Sample(block.number, block.prevrandao, blockhash(block.number - 1), block.timestamp, block.coinbase);
    }

    /// @notice Значение block.prevrandao, которое увидит вызов в текущем состоянии сети.
    function peek() external view returns (uint256) {
        return block.prevrandao;
    }
}
