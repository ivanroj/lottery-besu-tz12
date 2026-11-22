// Эксперименты в permissioned-сети Hyperledger Besu (QBFT).
// Запуск: npx hardhat run scripts/besu-experiment.js --network besu
// Результат: experiments/results/besu.json
const fs = require("fs");
const path = require("path");
const { ethers, network } = require("hardhat");
const { makeCommitment, proveDraw } = require("../zk/prove");

const TICKET = ethers.parseEther("0.01");
const OUT = path.join(__dirname, "..", "experiments", "results", "besu.json");

const rpc = (method, params = []) => network.provider.send(method, params);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

const ROUNDS = Number(process.env.ROUNDS || 8); // раундов защищённых лотерей

async function waitForBlock(target) {
  while ((await ethers.provider.getBlockNumber()) < target) await sleep(500);
}

// Отправка транзакции с замером газа и времени до включения в блок.
async function timed(txPromise) {
  const t0 = Date.now();
  const tx = await txPromise;
  const receipt = await tx.wait();
  return { gas: Number(receipt.gasUsed), latencyMs: Date.now() - t0, block: receipt.blockNumber, receipt };
}

async function main() {
  const signers = await ethers.getSigners();
  const result = {};

  // ---------- 1. Сведения о сети ----------
  const head = await ethers.provider.getBlockNumber();
  const blocks = [];
  for (let b = Math.max(1, head - 20); b <= head; b++) blocks.push(await rpc("eth_getBlockByNumber", [ethers.toQuantity(b), false]));
  const periods = blocks.slice(1).map((b, i) => Number(b.timestamp) - Number(blocks[i].timestamp));
  result.network = {
    client: await rpc("web3_clientVersion"),
    chainId: Number((await ethers.provider.getNetwork()).chainId),
    validators: await rpc("qbft_getValidatorsByBlockNumber", ["latest"]),
    peerCount: Number(await rpc("net_peerCount")),
    accountsAllowlist: await rpc("perm_getAccountsAllowlist"),
    blockPeriodsSec: periods,
    proposers: blocks.map((b) => b.miner),
    mixHashes: [...new Set(blocks.map((b) => b.mixHash))],
    difficulties: [...new Set(blocks.map((b) => b.difficulty))],
  };
  console.log("Сеть:", result.network.client, "| валидаторов:", result.network.validators.length, "| пиров:", result.network.peerCount);
  console.log("Уникальные mixHash последних блоков:", result.network.mixHashes);

  // ---------- 2. Исходный контракт Lottery: предсказуемость prevrandao ----------
  const Lottery = await ethers.getContractFactory("Lottery");
  const dep = await timed(Lottery.deploy().then((c) => c.deploymentTransaction()));
  const lottery = Lottery.attach(dep.receipt.contractAddress);
  result.lottery = { address: lottery.target, deployGas: dep.gas, rounds: [] };
  console.log("Lottery:", lottery.target);

  const Probe = await ethers.getContractFactory("RandomnessProbe");
  const probe = Probe.attach((await timed(Probe.deploy().then((c) => c.deploymentTransaction()))).receipt.contractAddress);
  result.probe = { address: probe.target, samples: [] };
  for (let i = 0; i < 12; i++) {
    const s = await timed(probe.sample());
    const ev = probe.interface.parseLog(s.receipt.logs[0]);
    result.probe.samples.push({ block: Number(ev.args.blockNumber), prevrandao: ethers.toBeHex(ev.args.prevrandao, 32), coinbase: ev.args.coinbase });
  }
  console.log("block.prevrandao в 12 блоках подряд:", [...new Set(result.probe.samples.map((s) => s.prevrandao))]);

  for (const n of [2, 3, 4, 5, 6]) {
    for (let rep = 0; rep < 4; rep++) {
      const enters = await Promise.all(signers.slice(0, n).map((s) => timed(lottery.connect(s).enter({ value: TICKET }))));
      // Порядок участников в массиве players определяется порядком транзакций в блоке.
      const order = [];
      for (let i = 0; i < n; i++) order.push(await lottery.players(i));
      // Прогноз ДО розыгрыша: значение block.prevrandao известно заранее.
      const prevrandao = await probe.peek();
      const predicted = Number(prevrandao % BigInt(n));
      const pick = await timed(lottery.pickWinner());
      const winner = await lottery.winner();
      const block = await rpc("eth_getBlockByNumber", [ethers.toQuantity(pick.block), false]);
      const index = order.indexOf(winner);
      result.lottery.rounds.push({
        n, winnerIndex: index, predictedIndex: predicted, prevrandao: ethers.toBeHex(prevrandao, 32), winner, predictedWinner: order[predicted],
        mixHash: block.mixHash, difficulty: block.difficulty, proposer: block.miner,
        block: pick.block, enterGas: enters.map((e) => e.gas), pickGas: pick.gas, pickLatencyMs: pick.latencyMs,
        enterLatencyMs: enters.map((e) => e.latencyMs),
      });
      console.log(`  n=${n} раунд ${rep + 1}: победитель players[${index}], прогноз prevrandao mod n = ${predicted}`);
    }
  }

  // ---------- 3. Permissioning: аккаунт вне allowlist ----------
  const outsider = signers[7];
  try {
    await (await lottery.connect(outsider).enter({ value: TICKET })).wait();
    result.permissioning = { outsider: outsider.address, rejected: false };
  } catch (e) {
    result.permissioning = { outsider: outsider.address, balanceEth: ethers.formatEther(await ethers.provider.getBalance(outsider.address)), rejected: true, error: (e.error && e.error.message) || e.shortMessage || e.message };
  }
  console.log("Аккаунт вне allowlist:", JSON.stringify(result.permissioning));

  // ---------- 4. LotteryCommitReveal ----------
  const DEPOSIT = ethers.parseEther("0.02");
  const CR = await ethers.getContractFactory("LotteryCommitReveal");
  const crDep = await timed(CR.deploy(TICKET, DEPOSIT, 4, 4, 6).then((c) => c.deploymentTransaction()));
  const cr = CR.attach(crDep.receipt.contractAddress);
  result.commitReveal = { address: cr.target, deployGas: crDep.gas, rounds: [] };
  console.log("LotteryCommitReveal:", cr.target);
  for (let rep = 0; rep < ROUNDS; rep++) {
    const n = 5;
    // Новый раунд начинается с транзакции pickWinner/deploy; ждём начало окна и входим.
    const t0 = Date.now();
    const secrets = signers.slice(0, n).map(() => ethers.hexlify(ethers.randomBytes(32)));
    const commits = await Promise.all(
      signers.slice(0, n).map((s, i) => timed(cr.connect(s).enter(ethers.solidityPackedKeccak256(["address", "bytes32"], [s.address, secrets[i]]), { value: TICKET + DEPOSIT })))
    );
    await waitForBlock(Number(await cr.commitDeadline()));
    const reveals = await Promise.all(signers.slice(0, n).map((s, i) => timed(cr.connect(s).reveal(secrets[i]))));
    await waitForBlock(Number(await cr.revealDeadline()));
    const pick = await timed(cr.pickWinner());
    const ev = pick.receipt.logs.map((l) => cr.interface.parseLog(l)).find((l) => l && l.name === "WinnerPicked");
    const wd = await timed(cr.connect(signers.find((s) => s.address === ev.args.winner)).withdraw());
    // Порядок раскрытия определяется порядком транзакций в блоке; победитель — revealed[seed mod n].
    const revealOrder = reveals
      .map((r, i) => ({ i, block: r.block, pos: r.receipt.index }))
      .sort((a, b) => a.block - b.block || a.pos - b.pos)
      .map((r) => r.i);
    const seedIndex = Number(BigInt(ev.args.seed) % BigInt(n));
    if (signers[revealOrder[seedIndex]].address !== ev.args.winner) throw new Error("Победитель не соответствует revealed[seed mod n]");
    result.commitReveal.rounds.push({
      n, winner: ev.args.winner, winnerIndex: signers.findIndex((s) => s.address === ev.args.winner), seed: ev.args.seed, revealOrder, seedIndex,
      prizeEth: ethers.formatEther(ev.args.prize), enterGas: commits.map((c) => c.gas), revealGas: reveals.map((c) => c.gas),
      pickGas: pick.gas, withdrawGas: wd.gas, roundDurationMs: Date.now() - t0,
    });
    console.log(`  раунд ${rep + 1}: победитель ${ev.args.winner}, seed ${ev.args.seed.slice(0, 18)}…`);
  }

  // ---------- 5. LotteryZK ----------
  const BOND = ethers.parseEther("0.1");
  const V = await ethers.getContractFactory("Groth16Verifier");
  const vDep = await timed(V.deploy().then((c) => c.deploymentTransaction()));
  const ZK = await ethers.getContractFactory("LotteryZK");
  const zkDep = await timed(ZK.deploy(vDep.receipt.contractAddress, TICKET, 4, 30, 6, BOND).then((c) => c.deploymentTransaction()));
  const zk = ZK.attach(zkDep.receipt.contractAddress);
  result.zk = { verifier: vDep.receipt.contractAddress, address: zk.target, verifierDeployGas: vDep.gas, deployGas: zkDep.gas, rounds: [] };
  console.log("Groth16Verifier:", result.zk.verifier, "| LotteryZK:", zk.target);
  for (let rep = 0; rep < ROUNDS; rep++) {
    const n = 5;
    const t0 = Date.now();
    const seed = BigInt(ethers.hexlify(ethers.randomBytes(31)));
    const start = await timed(zk.startRound(await makeCommitment(seed), { value: BOND }));
    const enters = await Promise.all(signers.slice(1, 1 + n).map((s) => timed(zk.connect(s).enter({ value: TICKET }))));
    await waitForBlock(Number(await zk.anchorBlock()) + 1); // хеш якорного блока доступен со следующего блока
    const entropy = await zk.entropy();
    const tp = Date.now();
    const p = await proveDraw(seed, entropy, n);
    const proveMs = Date.now() - tp;

    // Попытка подменить победителя: узел отклоняет транзакцию ещё на этапе оценки газа.
    let forgedRejected = false, forgedError = "";
    try {
      await zk.draw.estimateGas((p.winnerIndex + 1n) % BigInt(n), p.pA, p.pB, p.pC);
    } catch (e) {
      forgedRejected = true;
      forgedError = e.reason || e.shortMessage || e.message;
    }
    const draw = await timed(zk.draw(p.winnerIndex, p.pA, p.pB, p.pC));
    const winner = await zk.winner();
    const wd = await timed(zk.connect(signers.find((s) => s.address === winner)).withdraw());
    result.zk.rounds.push({
      n, winner, winnerIndex: Number(p.winnerIndex), entropy: entropy.toString(), commitment: p.commitment.toString(),
      startGas: start.gas, enterGas: enters.map((e) => e.gas), drawGas: draw.gas, withdrawGas: wd.gas,
      proveMs, drawLatencyMs: draw.latencyMs, forgedRejected, forgedError, roundDurationMs: Date.now() - t0,
    });
    console.log(`  раунд ${rep + 1}: победитель #${p.winnerIndex} ${winner}, proof ${proveMs} мс, draw ${draw.gas} газа, подделка отклонена: ${forgedRejected} (${forgedError})`);
  }

  fs.mkdirSync(path.dirname(OUT), { recursive: true });
  fs.writeFileSync(OUT, JSON.stringify(result, null, 2));
  console.log("Результаты сохранены в", path.relative(process.cwd(), OUT));
  if (globalThis.curve_bn128) await globalThis.curve_bn128.terminate();
}

main().catch((e) => {
  console.error(e);
  process.exit(1);
});
