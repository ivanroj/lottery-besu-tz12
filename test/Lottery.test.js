const { expect } = require("chai");
const { ethers, network } = require("hardhat");

const TICKET = ethers.parseEther("0.01");

describe("Lottery (контракт из ТЗ №12)", function () {
  let lottery, players;

  beforeEach(async function () {
    players = await ethers.getSigners();
    lottery = await (await ethers.getContractFactory("Lottery")).deploy();
  });

  it("принимает взнос ровно 0.01 ETH и запоминает участника", async function () {
    await lottery.connect(players[1]).enter({ value: TICKET });
    expect(await lottery.players(0)).to.equal(players[1].address);
    expect(await ethers.provider.getBalance(lottery.target)).to.equal(TICKET);
  });

  it("отклоняет взнос другой суммы", async function () {
    await expect(lottery.enter({ value: ethers.parseEther("0.02") })).to.be.revertedWith("Must send 0.01 ETH");
    await expect(lottery.enter({ value: 0 })).to.be.revertedWith("Must send 0.01 ETH");
  });

  it("не выбирает победителя без участников", async function () {
    await expect(lottery.pickWinner()).to.be.revertedWith("No players");
  });

  it("переводит весь банк победителю и очищает список участников", async function () {
    for (let i = 1; i <= 5; i++) await lottery.connect(players[i]).enter({ value: TICKET });
    const before = await Promise.all(players.slice(1, 6).map((p) => ethers.provider.getBalance(p.address)));

    await lottery.connect(players[0]).pickWinner();

    const winner = await lottery.winner();
    const idx = players.slice(1, 6).findIndex((p) => p.address === winner);
    expect(idx).to.be.gte(0);
    const after = await ethers.provider.getBalance(winner);
    expect(after - before[idx]).to.equal(TICKET * 5n);
    expect(await ethers.provider.getBalance(lottery.target)).to.equal(0n);
    await expect(lottery.players(0)).to.be.reverted;
  });

  it("индекс победителя равен prevrandao mod n (значение блока полностью определяет исход)", async function () {
    for (let i = 1; i <= 7; i++) await lottery.connect(players[i]).enter({ value: TICKET });
    const randao = "0x" + (123456789n).toString(16).padStart(64, "0");
    await network.provider.send("hardhat_setPrevRandao", [randao]);
    await lottery.pickWinner();
    const expected = Number(123456789n % 7n);
    expect(await lottery.winner()).to.equal(players[1 + expected].address);
  });

  describe("Уязвимости", function () {
    it("pickWinner() может вызвать любой адрес в любой момент", async function () {
      await lottery.connect(players[1]).enter({ value: TICKET });
      await expect(lottery.connect(players[9]).pickWinner()).to.not.be.reverted;
    });

    it("производитель блока, выбирая prevrandao, назначает победителем любого участника", async function () {
      for (let target = 0; target < 4; target++) {
        for (let i = 1; i <= 4; i++) await lottery.connect(players[i]).enter({ value: TICKET });
        // «Валидатор» подбирает значение prevrandao так, чтобы победил участник target.
        const randao = "0x" + BigInt(4 * 1000 + target).toString(16).padStart(64, "0");
        await network.provider.send("hardhat_setPrevRandao", [randao]);
        await lottery.pickWinner();
        expect(await lottery.winner()).to.equal(players[1 + target].address);
      }
    });

    it("контракт-атакующий входит в лотерею только когда гарантированно выигрывает", async function () {
      const attackerEOA = players[10];
      const attacker = await (await ethers.getContractFactory("LotteryAttacker", attackerEOA)).deploy(lottery.target);

      let wins = 0;
      const rounds = 20;
      for (let r = 0; r < rounds; r++) {
        for (let i = 1; i <= 4; i++) await lottery.connect(players[i]).enter({ value: TICKET });
        // Атакующий повторяет попытку в каждом новом блоке, пока prevrandao не станет «выигрышным».
        for (let attempt = 0; attempt < 200; attempt++) {
          await attacker.attack(4, { value: TICKET });
          if ((await ethers.provider.getBalance(lottery.target)) === 0n) break;
        }
        expect(await lottery.winner()).to.equal(attacker.target);
        wins++;
      }
      expect(wins).to.equal(rounds);
      // Каждый раунд атакующий забирает 4 чужих билета, ничем не рискуя.
      expect(await ethers.provider.getBalance(attacker.target)).to.equal(TICKET * 5n * BigInt(rounds));
    });
  });
});
