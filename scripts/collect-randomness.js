// Сбор экспериментальных данных в сети Hardhat: значения источников случайности,
// индексы победителей и расход газа для трёх вариантов лотереи.
// Запуск: npx hardhat run scripts/collect-randomness.js
// Результат: experiments/results/randomness.json
const fs = require("fs");
const path = require("path");
const crypto = require("crypto");
const { ethers } = require("hardhat");
const { mine } = require("@nomicfoundation/hardhat-network-helpers");
const { makeCommitment, computeDraw, proveDraw } = require("../zk/prove");

const OUT = path.join(__dirname, "..", "experiments", "results", "randomness.json");
const TICKET = ethers.parseEther("0.01");
const N = 10; // участников в раунде
const SCALE = Number(process.env.SCALE || 1); // множитель объёма эксперимента

const gasOf = async (txPromise) => Number((await (await txPromise).wait()).gasUsed);
const mean = (a) => a.reduce((x, y) => x + y, 0) / a.length;

async function main() {
  const signers = await ethers.getSigners();
  const players = signers.slice(1, 1 + N);
  const res = { n: N, gas: {} };

  // ---------- A. block.prevrandao в сети Hardhat ----------
  const probe = await (await ethers.getContractFactory("RandomnessProbe")).deploy();
  res.hardhatPrevrandao = [];
  for (let i = 0; i < 4096 * SCALE; i++) {
    const rc = await (await probe.sample()).wait();
    res.hardhatPrevrandao.push(ethers.toBeHex(probe.interface.parseLog(rc.logs[0]).args.prevrandao, 32));
  }
  console.log("A. prevrandao (Hardhat):", res.hardhatPrevrandao.length, "значений");

  // ---------- B. Исходный контракт Lottery ----------
  const lottery = await (await ethers.getContractFactory("Lottery")).deploy();
  res.baseIndices = [];
  const g = { enterFirst: [], enterNext: [], pick: [] };
  for (let r = 0; r < 1500 * SCALE; r++) {
    for (let i = 0; i < N; i++) (i === 0 ? g.enterFirst : g.enterNext).push(await gasOf(lottery.connect(players[i]).enter({ value: TICKET })));
    g.pick.push(await gasOf(lottery.pickWinner()));
    const w = await lottery.winner();
    res.baseIndices.push(players.findIndex((s) => s.address === w));
  }
  res.gas.base = { enterFirst: mean(g.enterFirst), enterNext: mean(g.enterNext), pickWinner: mean(g.pick) };
  console.log("B. Lottery:", res.baseIndices.length, "раундов");

  // Зависимость газа pickWinner() от числа участников (очистка массива players).
  res.gas.basePickByN = [];
  for (const n of [1, 2, 5, 10, 20, 50, 100, 200]) {
    for (let i = 0; i < n; i++) await (await lottery.connect(signers[i % signers.length]).enter({ value: TICKET })).wait();
    res.gas.basePickByN.push({ n, gas: await gasOf(lottery.pickWinner()) });
  }

  // ---------- C. Commit-reveal ----------
  const DEPOSIT = ethers.parseEther("0.02");
  const CR = await ethers.getContractFactory("LotteryCommitReveal");
  const runCR = async (rounds, secretFor) => {
    const cr = await CR.deploy(TICKET, DEPOSIT, N, N, N);
    const out = { seeds: [], indices: [] };
    const gg = { enter: [], reveal: [], pick: [] };
    for (let r = 0; r < rounds; r++) {
      const secrets = players.map((_, i) => secretFor(r, i));
      for (let i = 0; i < N; i++) {
        const c = ethers.solidityPackedKeccak256(["address", "bytes32"], [players[i].address, secrets[i]]);
        gg.enter.push(await gasOf(cr.connect(players[i]).enter(c, { value: TICKET + DEPOSIT })));
      }
      for (let i = 0; i < N; i++) gg.reveal.push(await gasOf(cr.connect(players[i]).reveal(secrets[i])));
      const rc = await (await cr.pickWinner()).wait();
      gg.pick.push(Number(rc.gasUsed));
      const ev = rc.logs.map((l) => cr.interface.parseLog(l)).find((l) => l && l.name === "WinnerPicked");
      out.seeds.push(ev.args.seed);
      out.indices.push(players.findIndex((s) => s.address === ev.args.winner));
    }
    out.gas = { enter: mean(gg.enter), reveal: mean(gg.reveal), pickWinner: mean(gg.pick) };
    return out;
  };
  // C1: все участники честно выбирают случайные секреты.
  res.commitReveal = await runCR(800 * SCALE, () => ethers.hexlify(crypto.randomBytes(32)));
  res.gas.commitReveal = res.commitReveal.gas;
  console.log("C1. Commit-reveal (все секреты случайны):", res.commitReveal.seeds.length, "раундов");
  // C2: девять участников используют постоянные (известные всем) секреты, один — случайный.
  res.commitRevealOneHonest = await runCR(800 * SCALE, (r, i) => (i === 4 ? ethers.hexlify(crypto.randomBytes(32)) : ethers.zeroPadValue(ethers.toBeHex(i + 1), 32)));
  console.log("C2. Commit-reveal (один честный участник):", res.commitRevealOneHonest.seeds.length, "раундов");

  // ---------- D. zk-лотерея ----------
  // D1: внесетевое вычисление r = Poseidon(seed, entropy), младшие 128 бит.
  res.zkLow128 = [];
  res.zkOffchainIndices = [];
  for (let i = 0; i < 8192 * SCALE; i++) {
    const seed = BigInt("0x" + crypto.randomBytes(31).toString("hex"));
    const d = await computeDraw(seed, BigInt(i), N);
    res.zkLow128.push(ethers.toBeHex(d.low, 16));
    res.zkOffchainIndices.push(Number(d.winnerIndex));
  }
  console.log("D1. Poseidon вне сети:", res.zkLow128.length, "значений");

  // D2: полные раунды в сети с Groth16-доказательством.
  const verifier = await (await ethers.getContractFactory("Groth16Verifier")).deploy();
  const zk = await (await ethers.getContractFactory("LotteryZK")).deploy(verifier.target, TICKET, N, 20, N, ethers.parseEther("0.1"));
  res.zkIndices = [];
  const gz = { start: [], enter: [], draw: [], withdraw: [], proveMs: [] };
  for (let r = 0; r < 200 * SCALE; r++) {
    const seed = BigInt("0x" + crypto.randomBytes(31).toString("hex"));
    gz.start.push(await gasOf(zk.startRound(await makeCommitment(seed), { value: ethers.parseEther("0.1") })));
    for (let i = 0; i < N; i++) gz.enter.push(await gasOf(zk.connect(players[i]).enter({ value: TICKET })));
    await mine(2); // якорный блок и блок, из которого виден его хеш
    const t0 = Date.now();
    const p = await proveDraw(seed, await zk.entropy(), N);
    gz.proveMs.push(Date.now() - t0);
    gz.draw.push(await gasOf(zk.draw(p.winnerIndex, p.pA, p.pB, p.pC)));
    gz.withdraw.push(await gasOf(zk.connect(players[Number(p.winnerIndex)]).withdraw()));
    res.zkIndices.push(Number(p.winnerIndex));
  }
  res.gas.zk = { startRound: mean(gz.start), enter: mean(gz.enter), draw: mean(gz.draw), withdraw: mean(gz.withdraw) };
  res.zkProveMs = gz.proveMs;
  console.log("D2. zk-лотерея:", res.zkIndices.length, "раундов; среднее время доказательства", mean(gz.proveMs).toFixed(0), "мс");

  fs.mkdirSync(path.dirname(OUT), { recursive: true });
  fs.writeFileSync(OUT, JSON.stringify(res));
  console.log("Результаты сохранены в", path.relative(process.cwd(), OUT));
  if (globalThis.curve_bn128) await globalThis.curve_bn128.terminate();
}

main().catch((e) => {
  console.error(e);
  process.exit(1);
});
