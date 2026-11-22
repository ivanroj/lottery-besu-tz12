// Атака «последнего раскрывающего» на LotteryCommitReveal со стороны коалиции участников (сеть Hardhat).
// Коалиция из K участников раскрывается последней. Перед раскрытием последнего секрета она вычисляет оба
// возможных исхода (раскрыть / не раскрывать) и выбирает выгодный, жертвуя залогом одного участника.
// Запуск: npx hardhat run scripts/coalition-attack.js     Результат: experiments/results/coalition.json
const fs = require("fs");
const path = require("path");
const crypto = require("crypto");
const { ethers } = require("hardhat");
const { mine } = require("@nomicfoundation/hardhat-network-helpers");

const OUT = path.join(__dirname, "..", "experiments", "results", "coalition.json");
const TICKET = ethers.parseEther("0.01");
const N = 6;
const K = 3;
const ROUNDS = Number(process.env.ROUNDS || 600);

async function run(players, depositInTickets, attack) {
  const deposit = (TICKET * BigInt(Math.round(depositInTickets * 100))) / 100n;
  const cr = await (await ethers.getContractFactory("LotteryCommitReveal")).deploy(TICKET, deposit, N, N, N);
  const coalition = players.slice(N - K); // раскрываются последними
  const isMember = (addr) => coalition.some((s) => s.address === addr);
  const prize = TICKET * BigInt(N);
  // Удержание секрета оправдано, только если выигрыш превышает чистую потерю залога коалицией.
  const lossIfWithheld = deposit - (deposit / BigInt(N - 1)) * BigInt(K - 1);
  let wins = 0, withheld = 0, profit = 0n;
  const paid = new Map();
  for (let r = 0; r < ROUNDS; r++) {
    const secrets = players.map(() => ethers.hexlify(crypto.randomBytes(32)));
    for (let i = 0; i < N; i++) {
      const c = ethers.solidityPackedKeccak256(["address", "bytes32"], [players[i].address, secrets[i]]);
      await (await cr.connect(players[i]).enter(c, { value: TICKET + deposit })).wait();
    }
    for (let i = 0; i < N - 1; i++) await (await cr.connect(players[i]).reveal(secrets[i])).wait();

    // Коалиция видит накопленный seed и знает последний секрет — оба исхода вычисляются вне сети.
    const seedNow = await cr.seed();
    const seedFull = ethers.solidityPackedKeccak256(["bytes32", "bytes32"], [seedNow, secrets[N - 1]]);
    const winnerIfReveal = players[Number(BigInt(seedFull) % BigInt(N))].address;
    const winnerIfWithhold = players[Number(BigInt(seedNow) % BigInt(N - 1))].address;
    const withhold = attack && !isMember(winnerIfReveal) && isMember(winnerIfWithhold) && prize > lossIfWithheld;
    if (withhold) {
      withheld++;
      await mine(1);
    } else {
      await (await cr.connect(players[N - 1]).reveal(secrets[N - 1])).wait();
    }
    const rc = await (await cr.pickWinner()).wait();
    const ev = rc.logs.map((l) => cr.interface.parseLog(l)).find((l) => l && l.name === "WinnerPicked");
    if (ev.args.winner !== (withhold ? winnerIfWithhold : winnerIfReveal)) throw new Error("Прогноз исхода не совпал с контрактом");
    if (isMember(ev.args.winner)) wins++;
    // Фактический финансовый результат коалиции: начисления контракта минус внесённые билеты и залоги.
    // Начисления накапливаются в pendingWithdrawals; вывод средств — после серии, чтобы не сдвигать фазы раунда.
    for (const m of coalition) {
      const due = await cr.pendingWithdrawals(m.address);
      profit += due - (paid.get(m.address) || 0n) - (TICKET + deposit);
      paid.set(m.address, due);
    }
  }
  for (const m of coalition) {
    const before = await ethers.provider.getBalance(cr.target);
    if (paid.get(m.address) > 0n) await (await cr.connect(m).withdraw()).wait();
    if (before - (await ethers.provider.getBalance(cr.target)) !== paid.get(m.address)) throw new Error("Выплата не совпала с начислением");
  }
  return { depositInTickets, attack, rounds: ROUNDS, coalitionWins: wins, withheld, winShare: wins / ROUNDS,
           profitInTickets: Number((profit * 10000n) / TICKET) / 10000, profitPerRoundInTickets: Number((profit * 10000n) / TICKET) / 10000 / ROUNDS };
}

async function main() {
  const players = (await ethers.getSigners()).slice(1, 1 + N);
  const res = { n: N, k: K, ticketEth: ethers.formatEther(TICKET), runs: [] };
  for (const [d, attack] of [[2, false], [0.5, true], [2, true], [6, true], [12, true]]) {
    const out = await run(players, d, attack);
    res.runs.push(out);
    console.log(`залог ${d} бил., атака: ${attack ? "да" : "нет"} | побед коалиции ${out.coalitionWins}/${out.rounds} (${(100 * out.winShare).toFixed(1)} %), ` +
      `удержаний ${out.withheld}, прибыль за раунд ${out.profitPerRoundInTickets.toFixed(3)} бил.`);
  }
  fs.writeFileSync(OUT, JSON.stringify(res, null, 2));
  console.log("Результаты сохранены в", path.relative(process.cwd(), OUT));
}

main().catch((e) => { console.error(e); process.exit(1); });
