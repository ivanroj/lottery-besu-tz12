// Вспомогательные функции для zk-лотереи: обязательство, вычисление победителя и Groth16-доказательство.
const path = require("path");
const snarkjs = require("snarkjs");
const { buildPoseidon } = require("circomlibjs");

const BUILD = path.join(__dirname, "build");
const WASM = path.join(BUILD, "lottery_draw_js", "lottery_draw.wasm");
const ZKEY = path.join(BUILD, "lottery_draw_final.zkey");
const VKEY = path.join(BUILD, "verification_key.json");
const MASK128 = (1n << 128n) - 1n;

let poseidonPromise;
async function getPoseidon() {
  if (!poseidonPromise) poseidonPromise = buildPoseidon();
  return poseidonPromise;
}

async function poseidonHash(inputs) {
  const poseidon = await getPoseidon();
  return poseidon.F.toObject(poseidon(inputs.map((x) => BigInt(x))));
}

/** commitment = Poseidon(seed) */
async function makeCommitment(seed) {
  return poseidonHash([seed]);
}

/** Индекс победителя: (младшие 128 бит Poseidon(seed, entropy)) mod n */
async function computeDraw(seed, entropy, n) {
  const r = await poseidonHash([seed, entropy]);
  const low = r & MASK128;
  const N = BigInt(n);
  return { r, low, quotient: low / N, winnerIndex: low % N };
}

/** Формирует Groth16-доказательство и аргументы для LotteryZK.draw(). */
async function proveDraw(seed, entropy, n) {
  const commitment = await makeCommitment(seed);
  const { quotient, winnerIndex } = await computeDraw(seed, entropy, n);
  const input = {
    seed: BigInt(seed).toString(),
    quotient: quotient.toString(),
    commitment: commitment.toString(),
    entropy: BigInt(entropy).toString(),
    n: BigInt(n).toString(),
    winnerIndex: winnerIndex.toString(),
  };
  const { proof, publicSignals } = await snarkjs.groth16.fullProve(input, WASM, ZKEY);
  const calldata = await snarkjs.groth16.exportSolidityCallData(proof, publicSignals);
  const [pA, pB, pC, pub] = JSON.parse("[" + calldata + "]");
  return { proof, publicSignals, pA, pB, pC, pub, winnerIndex, commitment };
}

async function verifyOffchain(proof, publicSignals) {
  const vkey = require(VKEY);
  return snarkjs.groth16.verify(vkey, publicSignals, proof);
}

module.exports = { makeCommitment, computeDraw, proveDraw, verifyOffchain, poseidonHash, WASM, ZKEY, VKEY };
