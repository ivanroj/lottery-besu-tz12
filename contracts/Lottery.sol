// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;

contract Lottery {
    address[] public players;
    address public winner;

    function enter() public payable {
        require(msg.value == 0.01 ether, "Must send 0.01 ETH");
        players.push(msg.sender);
    }

    function pickWinner() public {
        require(players.length > 0, "No players");
        uint256 index = uint256(block.prevrandao) % players.length;
        winner = players[index];
        payable(winner).transfer(address(this).balance);
        delete players;
    }
}
