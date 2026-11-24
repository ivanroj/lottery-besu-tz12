# ТЗ №12 «Лотерея» — Hardhat, web3.py, Hyperledger Besu

[![tests](https://github.com/ivanroj/lottery-besu-tz12/actions/workflows/tests.yml/badge.svg)](https://github.com/ivanroj/lottery-besu-tz12/actions/workflows/tests.yml)

Учебный проект по дисциплине «Информационная безопасность» (МАИ, кафедра 916).
Смарт-контракт лотереи из технического задания №12, разбор его уязвимости и две защищённые версии.
Все три контракта запущены в сети Hardhat и в локальной permissioned-сети Hyperledger Besu (QBFT).

![Карта проекта](docs/figures/project_map.png)

## Содержание

- [Три версии лотереи](#три-версии-лотереи)
- [Главные результаты](#главные-результаты)
- [Архитектура и состав репозитория](#архитектура-и-состав-репозитория)
- [Быстрый старт (критерий сдачи ТЗ)](#быстрый-старт-критерий-сдачи-тз)
- [Тесты](#тесты)
- [Сеть Besu (QBFT)](#сеть-besu-qbft)
- [Эксперименты](#эксперименты)
- [Ограничения](#ограничения)
- [Безопасность](#безопасность)

## Три версии лотереи

| Контракт | Откуда берётся случайность | Что защищает | Цена |
|---|---|---|---|
| [`Lottery`](contracts/Lottery.sol) — из ТЗ | `block.prevrandao % players.length` | ничего: исход можно вычислить заранее | самый дешёвый |
| [`LotteryCommitReveal`](contracts/LotteryCommitReveal.sol) | секреты участников: сначала хеш (commit), потом раскрытие (reveal) | производитель блока не влияет на исход; отказ от раскрытия стоит залога | две транзакции от каждого участника |
| [`LotteryZK`](contracts/LotteryZK.sol) | зерно организатора (обязательство Poseidon) и хеш «якорного» блока | организатор не может подменить победителя: контракт проверяет доказательство Groth16 | одна дорогая транзакция организатора, залог организатора |

Атака на исходный контракт — [`LotteryAttacker`](contracts/LotteryAttacker.sol): контракт входит в лотерею только в том блоке, где гарантированно выигрывает.

![Атака на источник случайности](docs/figures/attack_flow.png)

Сравнение свойств трёх версий:

![Свойства трёх версий лотереи](docs/figures/property_matrix.png)

## Главные результаты

![Главные результаты в числах](docs/figures/results_summary.png)

| Что проверялось | Результат | Условия |
|---|---|---|
| Автоматические тесты | 31 из 31 | Hardhat, три контракта |
| Атака на `Lottery` | 20 побед из 20 раундов | сеть Hardhat, контракт-атакующий |
| Прогноз победителя `Lottery` | совпал в 20 раундах из 20 | Besu 26.11.1, QBFT, 4 валидатора |
| Формальная модель | 13 свойств из 13 | Z3, формула выбора победителя |
| Доказательства Groth16 | честные приняты в 8 из 8, поддельные отклонены в 8 из 8 | сеть Besu |
| Статистические тесты (в стиле NIST SP 800-22) | Hardhat: 9 из 9; Besu: 1 из 9 | 9 тестов, реализованы в `analysis/nist.py` |

Расход газа в сети Besu (средние значения из `experiments/results/besu.json`):

![Расход газа](docs/figures/gas_comparison.png)

| Операция | `Lottery` | `LotteryCommitReveal` | `LotteryZK` |
|---|---:|---:|---:|
| вход в лотерею | 52 668 | 81 363 | 69 047 |
| раскрытие секрета | — | 104 958 | — |
| подготовка раунда | — | — | 107 447 |
| розыгрыш | 46 756 | 96 174 | 294 197 |
| раунд с пятью участниками (оценка) | ≈ 310 тыс. | ≈ 1 056 тыс. | ≈ 775 тыс. |

Построение одного доказательства Groth16 занимает в среднем 0,36 с.

## Архитектура и состав репозитория

![Архитектура проекта](docs/figures/architecture.png)

| Каталог / файл | Содержимое |
|---|---|
| `contracts/Lottery.sol` | контракт из ТЗ: `enter()`, `pickWinner()` |
| `deploy.py`, `interact.py` | развёртывание и вызов контракта через web3.py (по методичке) |
| `contracts/LotteryAttacker.sol` | атака: вход в раунд только при гарантированной победе |
| `contracts/LotteryCommitReveal.sol` | защита «обязательство — раскрытие» с залогом |
| `contracts/LotteryZK.sol`, `Groth16Verifier.sol`, `circuits/`, `zk/` | защита с доказательством честности zk-SNARK (Circom, Groth16, Poseidon) |
| `test/` | 31 тест Hardhat для трёх контрактов |
| `besu/` | локальная permissioned-сеть Besu: 4 валидатора, QBFT, список разрешённых аккаунтов |
| `scripts/` | эксперименты в сетях Hardhat и Besu |
| `formal/` | формальная проверка: модель Z3 (13 свойств) и SMTChecker |
| `analysis/` | статистические тесты случайности, механизм-дизайн, дифференциальная приватность, построение рисунков |
| `experiments/results/` | исходные данные и журналы запусков |
| `docs/figures/`, `docs/screens/` | рисунки и снимки вывода терминала |

## Быстрый старт (критерий сдачи ТЗ)

Нужны Node.js 22+ и Python 3.11+.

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

![Развёртывание и розыгрыш](docs/screens/03_deploy_interact.png)

## Тесты

```bash
npx hardhat test                          # 31 тест
python -m pytest analysis/test_nist.py    # 9 тестов статистического набора
python formal/z3_model.py                 # 13 свойств формулы выбора победителя
```

Эти три команды выполняются автоматически при каждом изменении репозитория (`.github/workflows/tests.yml`).

## Сеть Besu (QBFT)

Нужны Besu и JDK в `PATH` (на Windows — `BESU=besu.bat`).

```bash
bash besu/start-network.sh      # RPC узлов: 8555–8558, chainId 1337
RPC_URL=http://127.0.0.1:8555 python deploy.py
RPC_URL=http://127.0.0.1:8555 python interact.py
npx hardhat run scripts/besu-experiment.js --network besu
bash besu/stop-network.sh
```

![Топология сети](docs/figures/besu_topology.png)

Ключи валидаторов создаются при первом запуске в `besu/data/` и в репозиторий не попадают.

## Эксперименты

```bash
bash formal/run-smtchecker.sh путь/к/solc        # SMTChecker (solc 0.8.39, z3)
bash zk/setup.sh                                 # сборка схемы и ключей Groth16
npx hardhat run scripts/collect-randomness.js    # сбор случайных значений
python analysis/randomness_analysis.py           # тесты, энтропия, рисунки
npx hardhat run scripts/coalition-attack.js      # сговор в commit-reveal
python analysis/mechanism_design.py
python analysis/differential_privacy.py
python analysis/diagrams.py                      # схемы
python analysis/overview_figures.py              # сводные рисунки
```

`python analysis/randomness_analysis.py --plots-only` перерисовывает графики по сохранённой статистике, не пересчитывая её.

## Ограничения

- Вывод о постоянном `prevrandao` относится к проверенной конфигурации: Besu 26.11.1, QBFT, genesis из каталога `besu/`. На другие сети и версии он не переносится без проверки.
- Статистические тесты не доказывают непредсказуемость. Значения `prevrandao` сети Hardhat проходят все девять тестов, но каждое следующее равно `keccak256` предыдущего.
- Набор из девяти тестов написан по описанию NIST SP 800-22 и покрывает только часть стандарта; эталонную реализацию он не заменяет.
- Журнал участия в разделе о дифференциальной приватности — модельный (генератор с фиксированным зерном), настоящих данных об участниках в проекте нет.
- Доверенная установка Groth16 выполнена одним участником и годится только для учебных целей.
- В commit-reveal сговор трёх участников из шести выгоден, пока залог ниже порога `P(n−1)/(n−k)`.
- В `formal/RandomnessSpec.sol` один контракт (`ManipulationCounterexample`) нарушает проверку намеренно: это контрольный пример. Сообщения SMTChecker «might happen» означают, что решатель не уложился в лимит времени, а не найденную ошибку.
- Контракты не проходили внешний аудит и не предназначены для работы с настоящими деньгами.

## Безопасность

Файл `.env` в репозиторий не входит. Ключи в `.env.example` и `hardhat.config.js` — общеизвестные тестовые ключи Hardhat; использовать их в настоящих сетях нельзя.
