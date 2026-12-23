import * as H from '/home/hatch/workspace/steward-fix-dec4/live/harness.mjs';
import { createClient } from 'genlayer-js';
import { studionet } from 'genlayer-js/chains';
import { generatePrivateKey, privateKeyToAccount } from 'viem/accounts';
import { readFileSync, writeFileSync, existsSync } from 'fs';
const FILE = '/home/hatch/workspace/week-dec11/proofbounty-milestone-3feat/live/extra-wallets.json';
let store = existsSync(FILE) ? JSON.parse(readFileSync(FILE,'utf8')) : {};
for (const name of ['D','E','F','G']) {
  if (!store[name]) { const pk = generatePrivateKey(); store[name] = { pk, address: privateKeyToAccount(pk).address }; }
}
writeFileSync(FILE, JSON.stringify(store, null, 2), { mode: 0o600 });
export const extra = {};
for (const [name, w] of Object.entries(store)) {
  const account = privateKeyToAccount(w.pk);
  extra[name] = { account, address: w.address, client: createClient({ chain: studionet, account }) };
}
export async function sendExtra(name, addr, fn, args=[], value, log) {
  const { client } = extra[name];
  const fees = await H.getFees(client, false, log);
  const tx = { address: addr, functionName: fn, args, fees };
  if (value !== undefined) tx.value = value;
  const hash = await client.writeContract(tx);
  if (log) log(`  TX [Studionet] ${name} ${fn} -> ${hash}`);
  const receipt = await H.waitReceipt(client, hash, log);
  const s = { fn, who: name, contract: addr, hash, ...H.receiptSummary(receipt), receipt };
  if (log) log(`  RCPT [Studionet] ${fn}: status=${s.status} exec=${s.exec}`);
  return s;
}
export async function expectErrExtra(name, addr, fn, args, code, log, value) {
  const s = await sendExtra(name, addr, fn, args, value, log);
  if (H.okTx(s)) throw new Error(`expected ${code} but ${fn} SUCCEEDED (${s.hash})`);
  return { ...s, code_found: H.errorCodeInReceipt(s.receipt, code) };
}
if (process.argv[2] === 'fund') {
  const log = H.makeLog('/home/hatch/workspace/week-dec11/proofbounty-milestone-3feat/live/fund.log');
  for (const name of ['D','E','F','G']) {
    const bal = await H.balanceOf(extra[name].address, log);
    log(name, extra[name].address, 'balance', bal.toString());
    if (bal < 10n**17n) {
      const hash = await H.clientA.sendTransaction({ to: extra[name].address, value: 2n*10n**17n });
      log('fund tx', name, hash);
      const r = await H.waitReceipt(H.clientA, hash, log);
      log('fund receipt', name, JSON.stringify(H.receiptSummary(r)));
      log(name, 'new balance', (await H.balanceOf(extra[name].address, log)).toString());
    }
  }
}
