#!/usr/bin/env bash
# Локальная permissioned-сеть Hyperledger Besu: 4 валидатора, консенсус QBFT.
# Запуск:   bash besu/start-network.sh        (нужны besu и Java в PATH; на Windows BESU=besu.bat)
# Останов:  bash besu/stop-network.sh
# RPC первого узла: http://127.0.0.1:8555, chainId 1337
set -euo pipefail
cd "$(dirname "$0")"

BESU=${BESU:-besu}
DATA=data
NODES=4

if [ ! -f $DATA/genesis.json ]; then
  echo "== Генерация ключей валидаторов и genesis.json =="
  rm -rf $DATA && mkdir -p $DATA
  $BESU operator generate-blockchain-config --config-file=qbftConfigFile.json --to=$DATA/networkFiles --private-key-file-name=key
  cp $DATA/networkFiles/genesis.json $DATA/genesis.json
  i=1
  for d in $DATA/networkFiles/keys/*/; do
    mkdir -p $DATA/node$i/data
    cp "$d/key" "$d/key.pub" $DATA/node$i/data/
    i=$((i + 1))
  done
fi

# Локальный список разрешённых аккаунтов (permissioning на уровне аккаунтов).
cp permissions_config.toml $DATA/permissions_config.toml

# Узлы находят друг друга по статическому списку (static-nodes.json): в permissioned-сети
# состав участников известен заранее, поэтому механизм обнаружения (discovery) отключён.
STATIC="["
for i in $(seq 1 $NODES); do
  PUB=$(sed 's/^0x//' $DATA/node$i/data/key.pub)
  STATIC="$STATIC\"enode://${PUB}@127.0.0.1:$((30302 + i))\""
  if [ "$i" != "$NODES" ]; then STATIC="$STATIC,"; fi
done
STATIC="$STATIC]"
for i in $(seq 1 $NODES); do echo "$STATIC" > $DATA/node$i/data/static-nodes.json; done

for i in $(seq 1 $NODES); do
  P2P=$((30302 + i))
  RPC=$((8554 + i))
  # Параметры узла задаются TOML-файлом: так запуск одинаков в Linux, macOS и Windows.
  cat > $DATA/node$i/config.toml <<TOML
data-path="$DATA/node$i/data"
genesis-file="$DATA/genesis.json"
min-gas-price=0

p2p-host="127.0.0.1"
p2p-port=$P2P
discovery-enabled=false

rpc-http-enabled=true
rpc-http-host="127.0.0.1"
rpc-http-port=$RPC
rpc-http-api=["ETH","NET","WEB3","QBFT","ADMIN","PERM","DEBUG","TXPOOL"]
rpc-http-cors-origins=["all"]
host-allowlist=["*"]

permissions-accounts-config-file-enabled=true
permissions-accounts-config-file="$DATA/permissions_config.toml"
TOML
  echo "== Запуск узла $i (p2p $P2P, rpc $RPC) =="
  $BESU --config-file=$DATA/node$i/config.toml > $DATA/node$i/besu.log 2>&1 &
  echo $! > $DATA/node$i/pid
done
echo "Сеть запускается. Логи: besu/$DATA/node*/besu.log"
