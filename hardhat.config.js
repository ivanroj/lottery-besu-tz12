require("@nomicfoundation/hardhat-toolbox");

/** @type import('hardhat/config').HardhatUserConfig */
module.exports = {
  solidity: {
    version: "0.8.28",
    settings: {
      optimizer: { enabled: true, runs: 200 },
      evmVersion: "paris",
    },
  },
  networks: {
    localhost: { url: "http://127.0.0.1:8545" },
    // Локальная permissioned-сеть Besu (QBFT), см. besu/start-network.sh.
    // Аккаунты — стандартные тестовые ключи Hardhat, которым в genesis выдан баланс.
    besu: {
      url: process.env.BESU_RPC_URL || "http://127.0.0.1:8555",
      chainId: 1337,
      gasPrice: 0,
      accounts: { mnemonic: "test test test test test test test test test test test junk", count: 8 },
    },
  },
};
