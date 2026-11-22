const { expect } = require("chai");
const { ethers } = require("hardhat");
const { mine } = require("@nomicfoundation/hardhat-network-helpers");

const TICKET = ethers.parseEther("0.01");
const DEPOSIT = ethers.parseEther("0.05");
const MAX_PLAYERS = 6;
const COMMIT_BLOCKS = 20;
const REVEAL_BLOCKS = 20;

describe("LotteryCommitReveal (защищённая версия)", function () {
  let lottery, signers;

  const secretOf = (i) => ethers.keccak256(ethers.toUtf8Bytes("secret-" + i));
  const commitmentOf = (addr, secret) => ethers.solidityPackedKeccak256(["address", "bytes32"], [addr, secret]);

  async function enterAll(ids) {
    for (const i of ids) {
      await lottery.connect(signers[i]).enter(commitmentOf(signers[i].address, secretOf(i)), { value: TICKET + DEPOSIT });
    }
  }
  const toReveal = async () => mine(Number((await lottery.commitDeadline()) - BigInt(await ethers.provider.getBlockNumber())) + 1);
  const toFinish = async () => mine(Number((await lottery.revealDeadline()) - BigInt(await ethers.provider.getBlockNumber())) + 1);

  beforeEach(async function () {
    signers = await ethers.getSigners();
    lottery = await (await ethers.getContractFactory("LotteryCommitReveal")).deploy(TICKET, DEPOSIT, COMMIT_BLOCKS, REVEAL_BLOCKS, MAX_PLAYERS);
  });

  it("makeCommitment совпадает с вычислением вне сети", async function () {
    expect(await lottery.makeCommitment(signers[1].address, secretOf(1))).to.equal(commitmentOf(signers[1].address, secretOf(1)));
  });

  it("требует оплату билет + залог и запрещает повторный вход", async function () {
    const c = commitmentOf(signers[1].address, secretOf(1));
    await expect(lottery.connect(signers[1]).enter(c, { value: TICKET })).to.be.revertedWith("Wrong payment");
    await lottery.connect(signers[1]).enter(c, { value: TICKET + DEPOSIT });
    await expect(lottery.connect(signers[1]).enter(c, { value: TICKET + DEPOSIT })).to.be.revertedWith("Already entered");
  });

  it("не даёт раскрыть секрет в фазе Commit и чужой/неверный секрет в фазе Reveal", async function () {
    await enterAll([1, 2]);
    await expect(lottery.connect(signers[1]).reveal(secretOf(1))).to.be.revertedWith("Not in reveal phase");
    await toReveal();
    await expect(lottery.connect(signers[1]).reveal(secretOf(2))).to.be.revertedWith("Commitment mismatch");
    await expect(lottery.connect(signers[3]).reveal(secretOf(1))).to.be.revertedWith("Commitment mismatch");
    await lottery.connect(signers[1]).reveal(secretOf(1));
    await expect(lottery.connect(signers[1]).reveal(secretOf(1))).to.be.revertedWith("Already revealed");
  });

  it("не даёт войти после окончания фазы Commit и подвести итог до конца Reveal", async function () {
    await enterAll([1, 2]);
    await toReveal();
    await expect(
      lottery.connect(signers[3]).enter(commitmentOf(signers[3].address, secretOf(3)), { value: TICKET + DEPOSIT })
    ).to.be.revertedWith("Commit phase is over");
    await expect(lottery.pickWinner()).to.be.revertedWith("Reveal phase is not over");
  });

  it("честный раунд: победитель определяется хешем всех секретов, все залоги возвращаются", async function () {
    const ids = [1, 2, 3, 4, 5];
    await enterAll(ids);
    await toReveal();
    let seed = ethers.ZeroHash;
    for (const i of ids) {
      await lottery.connect(signers[i]).reveal(secretOf(i));
      seed = ethers.solidityPackedKeccak256(["bytes32", "bytes32"], [seed, secretOf(i)]);
    }
    await toFinish();
    await expect(lottery.pickWinner()).to.emit(lottery, "WinnerPicked");

    const expectedWinner = signers[ids[Number(BigInt(seed) % BigInt(ids.length))]].address;
    expect(await lottery.winner()).to.equal(expectedWinner);
    for (const i of ids) {
      const expected = signers[i].address === expectedWinner ? DEPOSIT + TICKET * 5n : DEPOSIT;
      expect(await lottery.pendingWithdrawals(signers[i].address)).to.equal(expected);
    }
    // Сохранение средств: баланс контракта равен сумме обязательств перед участниками.
    expect(await ethers.provider.getBalance(lottery.target)).to.equal((TICKET + DEPOSIT) * 5n);
  });

  it("нераскрывшийся участник теряет залог и не может выиграть", async function () {
    await enterAll([1, 2, 3]);
    await toReveal();
    await lottery.connect(signers[1]).reveal(secretOf(1));
    await lottery.connect(signers[2]).reveal(secretOf(2));
    await toFinish();
    await lottery.pickWinner();

    const winner = await lottery.winner();
    expect([signers[1].address, signers[2].address]).to.include(winner);
    expect(await lottery.pendingWithdrawals(signers[3].address)).to.equal(0n);
    // Изъятый залог делится поровну между раскрывшимися и не увеличивает приз.
    const loser = winner === signers[1].address ? signers[2].address : signers[1].address;
    expect(await lottery.pendingWithdrawals(winner)).to.equal(DEPOSIT + TICKET * 3n + DEPOSIT / 2n);
    expect(await lottery.pendingWithdrawals(loser)).to.equal(DEPOSIT + DEPOSIT / 2n);
    expect(await ethers.provider.getBalance(lottery.target)).to.equal((TICKET + DEPOSIT) * 3n);
  });

  it("число участников раунда ограничено maxPlayers", async function () {
    await enterAll([1, 2, 3, 4, 5, 6]);
    await expect(
      lottery.connect(signers[7]).enter(commitmentOf(signers[7].address, secretOf(7)), { value: TICKET + DEPOSIT })
    ).to.be.revertedWith("Round is full");
  });

  it("если никто не раскрылся, раунд отменяется и все взносы возвращаются", async function () {
    await enterAll([1, 2]);
    await toFinish();
    await expect(lottery.pickWinner()).to.emit(lottery, "RoundCancelled");
    expect(await lottery.pendingWithdrawals(signers[1].address)).to.equal(TICKET + DEPOSIT);
    expect(await lottery.pendingWithdrawals(signers[2].address)).to.equal(TICKET + DEPOSIT);
  });

  it("withdraw выплачивает средства один раз", async function () {
    await enterAll([1]);
    await toReveal();
    await lottery.connect(signers[1]).reveal(secretOf(1));
    await toFinish();
    await lottery.pickWinner();
    await expect(lottery.connect(signers[1]).withdraw()).to.changeEtherBalance(signers[1], TICKET + DEPOSIT);
    await expect(lottery.connect(signers[1]).withdraw()).to.be.revertedWith("Nothing to withdraw");
    expect(await ethers.provider.getBalance(lottery.target)).to.equal(0n);
  });

  it("после розыгрыша автоматически начинается новый раунд", async function () {
    await enterAll([1]);
    await toReveal();
    await lottery.connect(signers[1]).reveal(secretOf(1));
    await toFinish();
    await lottery.pickWinner();
    expect(await lottery.round()).to.equal(2n);
    expect(await lottery.playersCount()).to.equal(0n);
    expect(await lottery.phase()).to.equal(0n);
    await enterAll([1, 2]);
    expect(await lottery.playersCount()).to.equal(2n);
  });
});
