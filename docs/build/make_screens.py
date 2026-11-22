"""Формирует изображения с выводом терминала для отчётов из журналов реальных запусков."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from shots import ROOT, log, pick, shot

RES = ROOT / "experiments" / "results"
read = lambda p: (ROOT / p).read_text(encoding="utf-8", errors="replace")

shot("01_compile", "npx hardhat compile", "$ npx hardhat compile\n" + log("compile.txt"), 84)
node = log("hardhat-node.txt")
shot("02_node", "npx hardhat node", "$ npx hardhat node\n" + pick(node, head=17), 96)
shot("03_deploy_interact", "deploy.py / interact.py (сеть Hardhat)",
     "$ python deploy.py\n" + log("deploy.txt") + "\n$ python interact.py\n" + log("interact.txt"), 84)
shot("04_node_log", "npx hardhat node — журнал транзакций", pick(node, start="Lottery#enter", end="Lottery#winner", head=40).replace("Contract call", "  Contract call", 0), 100)
test = log("test.txt")
shot("05_tests_base", "npx hardhat test", "$ npx hardhat test\n" + pick(test, start="Lottery (", end="LotteryCommitReveal (")[: -len("  LotteryCommitReveal (защищённая версия)")].rstrip(), 110)
shot("06_tests_protected", "npx hardhat test (продолжение)", pick(test, start="LotteryCommitReveal (", end="passing"), 110)
shot("07_besu_rpc", "Besu JSON-RPC: проверка сети", log("besu-rpc.txt"), 112)
shot("08_besu_deploy", "deploy.py / interact.py (сеть Besu, RPC 8555)",
     "$ RPC_URL=http://127.0.0.1:8555 python deploy.py\n" + log("besu-deploy.txt") + "\n$ RPC_URL=http://127.0.0.1:8555 python interact.py\n" + log("besu-interact.txt"), 84)
besu = read("experiments/results/besu-run.log")
shot("09_besu_baseline", "scripts/besu-experiment.js — Lottery в сети Besu",
     "$ npx hardhat run scripts/besu-experiment.js --network besu\n" + pick(besu, end="n=3 раунд 4") + "\n  …\n" + pick(besu, start="n=6 раунд 1", end="Аккаунт вне allowlist"), 104)
shot("10_besu_protected", "scripts/besu-experiment.js — защищённые версии в сети Besu", pick(besu, start="LotteryCommitReveal:"), 112)
shot("11_z3", "python formal/z3_model.py", "$ python formal/z3_model.py\n" + "\n".join(l for l in log("z3.txt").split("\n") if l.startswith("[") or l.startswith("Итог")), 112)
shot("12_smtchecker", "bash formal/run-smtchecker.sh", "$ bash formal/run-smtchecker.sh\n" + read("formal/results/smtchecker-summary.txt"), 100)
shot("13_pytest", "python -m pytest analysis/test_nist.py -v", "$ python -m pytest analysis/test_nist.py -v\n" + pick(log("pytest.txt"), start="collected"), 100)
shot("14_coalition", "scripts/coalition-attack.js", "$ npx hardhat run scripts/coalition-attack.js\n" + read("experiments/results/coalition-run.log"), 120)
shot("15_randomness", "scripts/collect-randomness.js", "$ npx hardhat run scripts/collect-randomness.js\n" + read("experiments/results/randomness-run.log"), 110)
