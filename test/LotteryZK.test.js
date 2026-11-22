const { expect } = require("chai");
const { ethers } = require("hardhat");
const { mine } = require("@nomicfoundation/hardhat-network-helpers");
const { makeCommitment, computeDraw, proveDraw, verifyOffchain } = require("../zk/prove");

const TICKET = ethers.parseEther("0.01");
const BOND = ethers.parseEther("0.1");
const ENTRY_BLOCKS = 15;
const DRAW_BLOCKS = 15;
const MAX_PLAYERS = 8;

describe("LotteryZK (доказательство честности через zk-SNARK)", function () {
  this.timeout(180000);
  let lottery, verifier, signers, operator;
  const seed = 0x1234567890abcdef1234567890abcdefn;

  after(async function () {
    // snarkjs держит пул потоков для кривой BN254 — закрываем, чтобы процесс тестов завершился.
    if (globalThis.curve_bn128) await globalThis.curve_bn128.terminate();
  });

  const closeEntries = async () => mine(Number((await lottery.entryDeadline()) - BigInt(await ethers.provider.getBlockNumber())) + 2);

  beforeEach(async function () {
    signers = await ethers.getSigners();
    operator = signers[0];
    verifier = await (await ethers.getContractFactory("Groth16Verifier")).deploy();
    lottery = await (await ethers.getContractFactory("LotteryZK")).deploy(verifier.target, TICKET, ENTRY_BLOCKS, DRAW_BLOCKS, MAX_PLAYERS, BOND);
    await lottery.startRound(await makeCommitment(seed), { value: BOND });
  });

  it("только организатор открывает раунд; повторно открыть активный раунд нельзя", async function () {
    await expect(lottery.connect(signers[1]).startRound(1)).to.be.revertedWith("Only operator");
    await expect(lottery.startRound(1)).to.be.revertedWith("Round is active");
  });

  it("залог организатора не может быть меньше minBond", async function () {
    await mine(ENTRY_BLOCKS + 1);
    await lottery.cancel(); // участников нет — залог возвращается организатору
    await expect(lottery.startRound(1, { value: BOND - 1n })).to.be.revertedWith("Bond too small");
    await expect(lottery.startRound(1, { value: BOND })).to.emit(lottery, "RoundStarted");
  });

  it("число участников раунда ограничено maxPlayers", async function () {
    for (let i = 1; i <= MAX_PLAYERS; i++) await lottery.connect(signers[i]).enter({ value: TICKET });
    await expect(lottery.connect(signers[MAX_PLAYERS + 1]).enter({ value: TICKET })).to.be.revertedWith("Round is full");
  });

  it("честный розыгрыш: доказательство принимается, приз получает вычисленный победитель", async function () {
    for (let i = 1; i <= 6; i++) await lottery.connect(signers[i]).enter({ value: TICKET });
    await closeEntries();

    const entropy = await lottery.entropy();
    const p = await proveDraw(seed, entropy, 6);
    expect(await verifyOffchain(p.proof, p.publicSignals)).to.equal(true);

    await expect(lottery.draw(p.winnerIndex, p.pA, p.pB, p.pC)).to.emit(lottery, "WinnerPicked");
    const winner = signers[1 + Number(p.winnerIndex)];
    expect(await lottery.winner()).to.equal(winner.address);
    expect(await lottery.pendingWithdrawals(winner.address)).to.equal(TICKET * 6n);
    expect(await lottery.pendingWithdrawals(operator.address)).to.equal(BOND);
    await expect(lottery.connect(winner).withdraw()).to.changeEtherBalance(winner, TICKET * 6n);
  });

  it("организатор не может назначить другого победителя с тем же доказательством", async function () {
    for (let i = 1; i <= 6; i++) await lottery.connect(signers[i]).enter({ value: TICKET });
    await closeEntries();
    const p = await proveDraw(seed, await lottery.entropy(), 6);
    const fake = (p.winnerIndex + 1n) % 6n;
    await expect(lottery.draw(fake, p.pA, p.pB, p.pC)).to.be.revertedWith("Invalid proof");
  });

  it("доказательство для другого зерна (не соответствующего обязательству) отклоняется", async function () {
    for (let i = 1; i <= 6; i++) await lottery.connect(signers[i]).enter({ value: TICKET });
    await closeEntries();
    const p = await proveDraw(seed + 1n, await lottery.entropy(), 6);
    await expect(lottery.draw(p.winnerIndex, p.pA, p.pB, p.pC)).to.be.revertedWith("Invalid proof");
  });

  it("доказательство для другой энтропии или другого числа участников отклоняется", async function () {
    for (let i = 1; i <= 6; i++) await lottery.connect(signers[i]).enter({ value: TICKET });
    await closeEntries();
    const entropy = await lottery.entropy();
    const p1 = await proveDraw(seed, entropy + 1n, 6);
    await expect(lottery.draw(p1.winnerIndex, p1.pA, p1.pB, p1.pC)).to.be.revertedWith("Invalid proof");
    const p2 = await proveDraw(seed, entropy, 5);
    await expect(lottery.draw(p2.winnerIndex, p2.pA, p2.pB, p2.pC)).to.be.revertedWith("Invalid proof");
  });

  it("искажённое доказательство отклоняется", async function () {
    for (let i = 1; i <= 3; i++) await lottery.connect(signers[i]).enter({ value: TICKET });
    await closeEntries();
    const p = await proveDraw(seed, await lottery.entropy(), 3);
    const badA = [p.pA[0], p.pA[0]];
    await expect(lottery.draw(p.winnerIndex, badA, p.pB, p.pC)).to.be.reverted;
  });

  it("розыгрыш нельзя провести, пока открыта продажа билетов", async function () {
    await lottery.connect(signers[1]).enter({ value: TICKET });
    // Энтропия раунда ещё не определена: якорный блок не создан.
    await expect(lottery.entropy()).to.be.revertedWith("Anchor block unavailable");
    const p = await proveDraw(seed, 1n, 1);
    await expect(lottery.draw(p.winnerIndex, p.pA, p.pB, p.pC)).to.be.revertedWith("Entries are still open");
  });

  it("энтропия раунда зависит от хеша якорного блока, неизвестного до закрытия продаж", async function () {
    for (let i = 1; i <= 3; i++) await lottery.connect(signers[i]).enter({ value: TICKET });
    await closeEntries();
    const anchor = await ethers.provider.getBlock(Number(await lottery.anchorBlock()));
    const expected = BigInt(ethers.solidityPackedKeccak256(["bytes32", "bytes32"], [await lottery.entropyAcc(), anchor.hash])) >> 8n;
    expect(await lottery.entropy()).to.equal(expected);
  });

  it("после срока розыгрыша доказательство уже не принимается", async function () {
    for (let i = 1; i <= 3; i++) await lottery.connect(signers[i]).enter({ value: TICKET });
    await closeEntries();
    const p = await proveDraw(seed, await lottery.entropy(), 3);
    await mine(DRAW_BLOCKS);
    await expect(lottery.draw(p.winnerIndex, p.pA, p.pB, p.pC)).to.be.revertedWith("Draw deadline passed");
  });

  it("если организатор не провёл розыгрыш в срок, его залог делится между участниками", async function () {
    for (let i = 1; i <= 4; i++) await lottery.connect(signers[i]).enter({ value: TICKET });
    await expect(lottery.cancel()).to.be.revertedWith("Draw deadline not passed");
    await mine(ENTRY_BLOCKS + DRAW_BLOCKS + 2);
    await expect(lottery.connect(signers[1]).cancel()).to.emit(lottery, "OperatorSlashed");
    for (let i = 1; i <= 4; i++) {
      expect(await lottery.pendingWithdrawals(signers[i].address)).to.equal(TICKET + BOND / 4n);
    }
    expect(await lottery.pendingWithdrawals(operator.address)).to.equal(0n);
  });

  it("внесетевое вычисление победителя согласовано со схемой", async function () {
    const d = await computeDraw(seed, 987654321n, 10);
    const p = await proveDraw(seed, 987654321n, 10);
    expect(p.winnerIndex).to.equal(d.winnerIndex);
    expect(p.publicSignals.map(BigInt)).to.deep.equal([p.commitment, 987654321n, 10n, d.winnerIndex]);
  });
});
