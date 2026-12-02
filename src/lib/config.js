// ProofBounty — Studionet configuration.
// Contract: ProofBounty on GenLayer Studio (chain 61999), production.

export const CONTRACT_ADDRESS =
  import.meta.env.VITE_CONTRACT_ADDRESS ||
  "0x2ACF0a3dF28F4A74B516F5bb1B69bFc9Df81DC38";

export const CHAIN_ID = 61999;
export const CHAIN_ID_HEX = "0xf22f"; // 61999
export const CHAIN_NAME = "GenLayer Studio";
export const NODE_RPC_URL = "https://studio.genlayer.com/api"; // gen_call lives here
export const EXPLORER_URL = "https://explorer-studio.genlayer.com";
export const DOCS_URL = "https://docs.genlayer.com";

export const explorerAddressUrl = (addr) => `${EXPLORER_URL}/address/${addr}`;
export const explorerTxUrl = (hash) => `${EXPLORER_URL}/tx/${hash}`;
