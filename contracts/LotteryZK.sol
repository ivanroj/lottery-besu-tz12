// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;

interface IGroth16Verifier {
    function verifyProof(
        uint256[2] calldata _pA,
        uint256[2][2] calldata _pB,
        uint256[2] calldata _pC,
        uint256[4] calldata _pubSignals
    ) external view returns (bool);
}

/// @title Лотерея с доказательством честности розыгрыша через zk-SNARK (Groth16)
/// @notice Организатор до начала продажи билетов публикует обязательство
///         commitment = Poseidon(seed). После закрытия продаж он обязан предъявить
///         доказательство с нулевым разглашением того, что индекс победителя равен
///         Poseidon(seed, entropy) mod n. Зерно seed при этом остаётся секретным.
/// @dev Рассчитан на permissioned-сеть (Hyperledger Besu), где block.prevrandao
///      не является источником случайности, а организатор — известное лицо с залогом.
contract LotteryZK {
    IGroth16Verifier public immutable verifier;
    address public immutable operator;
    uint256 public immutable ticketPrice;
    uint256 public immutable entryBlocks;
    uint256 public immutable drawBlocks;

    uint256 public round;
    uint256 public commitment; // Poseidon(seed)
    uint256 public bond; // залог организатора в текущем раунде
    uint256 public entryDeadline;
    uint256 public drawDeadline;
    bool public roundActive;

    address[] public players;
    bytes32 public entropyAcc; // накопленная публичная энтропия участников
    address public winner;
    mapping(address => uint256) public pendingWithdrawals;

    event RoundStarted(uint256 indexed round, uint256 commitment, uint256 bond, uint256 entryDeadline, uint256 drawDeadline);
    event Entered(uint256 indexed round, address indexed player, uint256 index);
    event WinnerPicked(uint256 indexed round, address indexed winner, uint256 winnerIndex, uint256 entropy, uint256 prize);
    event OperatorSlashed(uint256 indexed round, uint256 bond, uint256 playersCount);

    constructor(address _verifier, uint256 _ticketPrice, uint256 _entryBlocks, uint256 _drawBlocks) {
        require(_ticketPrice > 0, "Ticket price is zero");
        require(_entryBlocks > 0 && _drawBlocks > 0, "Empty phase");
        verifier = IGroth16Verifier(_verifier);
        operator = msg.sender;
        ticketPrice = _ticketPrice;
        entryBlocks = _entryBlocks;
        drawBlocks = _drawBlocks;
    }

    /// @notice Организатор открывает раунд: фиксирует обязательство и вносит залог.
    function startRound(uint256 _commitment) external payable {
        require(msg.sender == operator, "Only operator");
        require(!roundActive, "Round is active");
        require(_commitment != 0, "Empty commitment");
        round += 1;
        commitment = _commitment;
        bond = msg.value;
        entryDeadline = block.number + entryBlocks;
        drawDeadline = entryDeadline + drawBlocks;
        roundActive = true;
        delete players;
        entropyAcc = bytes32(0);
        emit RoundStarted(round, _commitment, msg.value, entryDeadline, drawDeadline);
    }

    function enter() external payable {
        require(roundActive, "No active round");
        require(block.number <= entryDeadline, "Entries are closed");
        require(msg.value == ticketPrice, "Wrong ticket price");
        entropyAcc = keccak256(abi.encodePacked(entropyAcc, msg.sender, players.length));
        players.push(msg.sender);
        emit Entered(round, msg.sender, players.length - 1);
    }

    /// @notice Публичная энтропия раунда как элемент поля BN254 (248 бит).
    function entropy() public view returns (uint256) {
        return uint256(entropyAcc) >> 8;
    }

    /// @notice Розыгрыш: принимает индекс победителя и Groth16-доказательство его корректности.
    function draw(
        uint256 winnerIndex,
        uint256[2] calldata pA,
        uint256[2][2] calldata pB,
        uint256[2] calldata pC
    ) external {
        require(roundActive, "No active round");
        require(block.number > entryDeadline, "Entries are still open");
        require(block.number <= drawDeadline, "Draw deadline passed");
        uint256 n = players.length;
        require(n > 0, "No players");
        require(winnerIndex < n, "Index out of range");

        uint256[4] memory pub = [commitment, entropy(), n, winnerIndex];
        require(verifier.verifyProof(pA, pB, pC, pub), "Invalid proof");

        winner = players[winnerIndex];
        uint256 prize = n * ticketPrice;
        pendingWithdrawals[winner] += prize;
        pendingWithdrawals[operator] += bond;
        emit WinnerPicked(round, winner, winnerIndex, pub[1], prize);
        bond = 0;
        roundActive = false;
    }

    /// @notice Если организатор не провёл розыгрыш в срок (или нет участников),
    ///         билеты возвращаются, а залог делится между участниками.
    function cancel() external {
        require(roundActive, "No active round");
        uint256 n = players.length;
        if (n == 0) {
            require(block.number > entryDeadline, "Entries are still open");
            pendingWithdrawals[operator] += bond;
        } else {
            require(block.number > drawDeadline, "Draw deadline not passed");
            uint256 share = bond / n;
            for (uint256 i = 0; i < n; i++) {
                pendingWithdrawals[players[i]] += ticketPrice + share;
            }
            pendingWithdrawals[operator] += bond - share * n;
            emit OperatorSlashed(round, bond, n);
        }
        bond = 0;
        roundActive = false;
    }

    function withdraw() external {
        uint256 amount = pendingWithdrawals[msg.sender];
        require(amount > 0, "Nothing to withdraw");
        pendingWithdrawals[msg.sender] = 0;
        (bool ok, ) = payable(msg.sender).call{value: amount}("");
        require(ok, "Transfer failed");
    }

    function playersCount() external view returns (uint256) {
        return players.length;
    }
}
