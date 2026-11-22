# ТЗ №12 «Лотерея» — Hardhat, web3.py, Hyperledger Besu

Учебный проект по дисциплине «Информационная безопасность» (МАИ, кафедра 916).
Смарт-контракт лотереи из технического задания №12, разбор его уязвимости и две защищённые версии.

## Состав

| Каталог / файл | Содержимое |
|---|---|
| `contracts/Lottery.sol` | контракт из ТЗ: `enter()`, `pickWinner()`, победитель — `block.prevrandao % players.length` |
| `deploy.py`, `interact.py` | развёртывание и вызов контракта через web3.py (по методичке) |
| `contracts/LotteryAttacker.sol` | атака: вход в раунд только при гарантированной победе |
| `contracts/LotteryCommitReveal.sol` | защита «обязательство — раскрытие» с залогом |
| `contracts/LotteryZK.sol`, `Groth16Verifier.sol`, `circuits/`, `zk/` | защита с доказательством честности zk-SNARK (Circom, Groth16, Poseidon) |
| `test/` | 31 тест Hardhat для трёх контрактов |
| `besu/` | локальная permissioned-сеть Besu: 4 валидатора, QBFT, список разрешённых аккаунтов |
| `scripts/` | эксперименты в сетях Hardhat и Besu |
| `formal/` | формальная проверка: модель Z3 (13 свойств) и SMTChecker |
| `analysis/` | статистические тесты случайности, механизм-дизайн, дифференциальная приватность |
| `experiments/results/` | исходные данные и журналы запусков |
| `docs/figures/`, `docs/screens/` | рисунки и снимки вывода терминала |

## Быстрый старт (критерий сдачи ТЗ)

```bash
npm install
pip install -r requirements.txt
cp .env.example .env            # тестовый ключ Account #0 сети Hardhat

npx hardhat compile
npx hardhat node                # в отдельном терминале
python deploy.py                # адрес из вывода записать в CONTRACT_ADDRESS файла .env
python interact.py              # покупка билета и розыгрыш
```

Ожидаемый вывод: `Контракт развёрнут по адресу: 0x…` и `Победитель: 0x…`.

## Тесты

```bash
npx hardhat test                          # 31 тест
python -m pytest analysis/test_nist.py    # 9 тестов статистического набора
```

## Сеть Besu (QBFT)

Нужны Besu и JDK в `PATH` (на Windows — `BESU=besu.bat`).

```bash
bash besu/start-network.sh      # RPC узлов: 8555–8558, chainId 1337
RPC_URL=http://127.0.0.1:8555 python deploy.py
RPC_URL=http://127.0.0.1:8555 python interact.py
npx hardhat run scripts/besu-experiment.js --network besu
bash besu/stop-network.sh
```

Ключи валидаторов создаются при первом запуске в `besu/data/` и в репозиторий не попадают.

## Эксперименты

```bash
python formal/z3_model.py                        # 13 свойств формулы выбора победителя
bash formal/run-smtchecker.sh путь/к/solc        # SMTChecker (solc 0.8.39, z3)
bash zk/setup.sh                                 # сборка схемы и ключей Groth16
npx hardhat run scripts/collect-randomness.js    # сбор случайных значений
python analysis/randomness_analysis.py           # тесты, энтропия, рисунки
npx hardhat run scripts/coalition-attack.js      # сговор в commit-reveal
python analysis/mechanism_design.py
python analysis/differential_privacy.py
```

## Основные результаты

- Исходный контракт предсказуем: контракт-атакующий выиграл 20 раундов из 20 в сети Hardhat.
- В проверенной сети Besu 26.11.1 (QBFT) поле `prevrandao` постоянно, и победитель зависит только от числа участников. Вывод относится к этой конфигурации.
- Значения `prevrandao` сети Hardhat проходят все статистические тесты, но каждое следующее равно `keccak256` предыдущего. Тесты не доказывают непредсказуемость.
- В commit-reveal сговор трёх участников из шести выгоден, пока залог ниже порога `P(n−1)/(n−k)`.
- В `formal/RandomnessSpec.sol` один контракт (`ManipulationCounterexample`) нарушает проверку намеренно: это контрольный пример. Сообщения SMTChecker «might happen» означают, что решатель не уложился в лимит времени, а не найденную ошибку.

## Безопасность

Файл `.env` в репозиторий не входит. Ключи в `.env.example` и `hardhat.config.js` — общеизвестные тестовые ключи Hardhat; использовать их в настоящих сетях нельзя.
