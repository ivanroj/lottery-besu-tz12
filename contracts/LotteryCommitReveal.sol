// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;

/// @title Лотерея по схеме «commit-reveal» с залогом
/// @notice Защищённая версия контракта из ТЗ №12: источник случайности —
///         секреты самих участников, а не block.prevrandao.
/// @dev Фазы раунда: Commit -> Reveal -> Finished.
///      Участник, не раскрывший секрет, теряет залог и выбывает из розыгрыша.
///      Изъятые залоги делятся поровну между раскрывшимися участниками и НЕ попадают
///      в призовой фонд: иначе коалиция, удержавшая секрет ради победы, вернула бы
///      свой залог вместе с призом и штраф ничего бы не стоил.
contract LotteryCommitReveal {
    enum Phase {
        Commit,
        Reveal,
        Finished
    }

    uint256 public immutable ticketPrice;
    uint256 public immutable deposit;
    uint256 public immutable commitBlocks;
    uint256 public immutable revealBlocks;
    uint256 public immutable maxPlayers;

    uint256 public round;
    uint256 public commitDeadline;
    uint256 public revealDeadline;

    address[] public players; // все, кто внёс обязательство в текущем раунде
    address[] public revealed; // те, кто раскрыл секрет (кандидаты в победители)
    mapping(uint256 => mapping(address => bytes32)) public commitments;
    mapping(uint256 => mapping(address => bool)) public hasRevealed;

    bytes32 public seed; // накопленная совместная случайность
    address public winner;
    mapping(address => uint256) public pendingWithdrawals;

    event RoundStarted(uint256 indexed round, uint256 commitDeadline, uint256 revealDeadline);
    event Committed(uint256 indexed round, address indexed player, bytes32 commitment);
    event Revealed(uint256 indexed round, address indexed player, bytes32 secret);
    event WinnerPicked(uint256 indexed round, address indexed winner, uint256 prize, bytes32 seed);
    event RoundCancelled(uint256 indexed round);

    constructor(
        uint256 _ticketPrice,
        uint256 _deposit,
        uint256 _commitBlocks,
        uint256 _revealBlocks,
        uint256 _maxPlayers
    ) {
        require(_ticketPrice > 0, "Ticket price is zero");
        require(_commitBlocks > 0 && _revealBlocks > 0, "Empty phase");
        require(_maxPlayers >= 2 && _maxPlayers <= 1000, "Bad players limit");
        // Границы исключают переполнения, найденные SMTChecker (ticketPrice + deposit, сроки фаз).
        require(_ticketPrice <= 1e30 && _deposit <= 1e30, "Amount too large");
        require(_commitBlocks <= 1e9 && _revealBlocks <= 1e9, "Phase too long");
        maxPlayers = _maxPlayers;
        ticketPrice = _ticketPrice;
        deposit = _deposit;
        commitBlocks = _commitBlocks;
        revealBlocks = _revealBlocks;
        _startRound();
    }

    function phase() public view returns (Phase) {
        if (block.number <= commitDeadline) return Phase.Commit;
        if (block.number <= revealDeadline) return Phase.Reveal;
        return Phase.Finished;
    }

    /// @notice Значение обязательства, которое участник должен отправить в enter().
    function makeCommitment(address player, bytes32 secret) public pure returns (bytes32) {
        return keccak256(abi.encodePacked(player, secret));
    }

    /// @notice Вход в лотерею: билет + залог + обязательство H(адрес || секрет).
    function enter(bytes32 commitment) external payable {
        require(phase() == Phase.Commit, "Commit phase is over");
        require(msg.value == ticketPrice + deposit, "Wrong payment");
        require(commitment != bytes32(0), "Empty commitment");
        require(commitments[round][msg.sender] == bytes32(0), "Already entered");
        require(players.length < maxPlayers, "Round is full");
        commitments[round][msg.sender] = commitment;
        players.push(msg.sender);
        emit Committed(round, msg.sender, commitment);
    }

    /// @notice Раскрытие секрета. Залог сразу становится доступен к возврату.
    function reveal(bytes32 secret) external {
        require(phase() == Phase.Reveal, "Not in reveal phase");
        require(!hasRevealed[round][msg.sender], "Already revealed");
        require(commitments[round][msg.sender] == makeCommitment(msg.sender, secret), "Commitment mismatch");
        hasRevealed[round][msg.sender] = true;
        revealed.push(msg.sender);
        seed = keccak256(abi.encodePacked(seed, secret));
        pendingWithdrawals[msg.sender] += deposit;
        emit Revealed(round, msg.sender, secret);
    }

    /// @notice Подведение итогов. Может вызвать кто угодно после окончания фазы Reveal.
    function pickWinner() external {
        require(phase() == Phase.Finished, "Reveal phase is not over");
        uint256 total = players.length;
        require(total > 0, "No players");
        uint256 n = revealed.length;
        uint256 finishedRound = round;

        if (n == 0) {
            // Никто не раскрылся: розыгрыш не состоялся, билеты и залоги возвращаются.
            for (uint256 i = 0; i < total; i++) {
                pendingWithdrawals[players[i]] += ticketPrice + deposit;
            }
            winner = address(0);
            emit RoundCancelled(finishedRound);
        } else {
            // Приз — все билеты. Залоги нераскрывшихся делятся между раскрывшимися.
            uint256 prize = total * ticketPrice;
            uint256 forfeited = (total - n) * deposit;
            uint256 index = uint256(seed) % n;
            winner = revealed[index];
            if (forfeited > 0) {
                uint256 share = forfeited / n;
                for (uint256 i = 0; i < n; i++) {
                    pendingWithdrawals[revealed[i]] += share;
                }
                prize += forfeited - share * n; // неделимый остаток
            }
            pendingWithdrawals[winner] += prize;
            emit WinnerPicked(finishedRound, winner, prize, seed);
        }
        _startRound();
    }

    /// @notice Вывод средств (шаблон pull-payment защищает от DoS и reentrancy).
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

    function revealedCount() external view returns (uint256) {
        return revealed.length;
    }

    function _startRound() private {
        delete players;
        delete revealed;
        seed = bytes32(0);
        round += 1;
        commitDeadline = block.number + commitBlocks;
        revealDeadline = commitDeadline + revealBlocks;
        emit RoundStarted(round, commitDeadline, revealDeadline);
    }
}
