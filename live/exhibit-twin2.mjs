import * as H from '/home/hatch/workspace/steward-fix-dec4/live/harness.mjs';
import { extra, sendExtra, expectErrExtra } from './wallets.mjs';
import { readFileSync } from 'fs';
import { createHash } from 'node:crypto';
const DIR = '/home/hatch/workspace/week-dec11/proofbounty-milestone-3feat';
const log = H.makeLog(DIR + '/live/exhibit-twin2.log');
const ADDR = JSON.parse(readFileSync(DIR + '/live/deployment-twin2.json', 'utf8')).address;
log('twin2', ADDR);
const rec = H.makeRecorder(DIR + '/live/exhibit-twin2-results.json', { contract: ADDR }, log);
const ok = (s) => { if (!H.okTx(s)) throw new Error(s.fn + ' not ok ' + JSON.stringify(H.receiptSummary(s.receipt))); return s; };
const step = (n, s, d = {}) => rec.step(n, true, { hash: s.hash, ...d });
const proof = 'https://raw.githubusercontent.com/amhamza125/proofbounty/main/README.md';
const crit = 'The proof page is the ProofBounty project README: it contains the word ProofBounty and describes an open bounty market where a poster locks a GEN reward and hunters commit a hash of their proof.';
const ch = (a, n) => createHash('sha256').update(proof + a.toLowerCase() + n).digest('hex');
let s, b;
const now = await H.chainNow(log);
// B1 co-funded team win
const dl1 = now + 1500;
s = ok(await H.sendAs('B', ADDR, 'post_bounty', ['ProofBounty README proof (co-funded team)', crit, BigInt(dl1)], 2n*10n**15n, log)); step('t2_b1_post', s, { deadline: dl1 });
s = ok(await H.sendAs('A', ADDR, 'top_up', [1n], 3n*10n**15n, log)); step('t2_b1_topup_A', s);
s = ok(await sendExtra('D', ADDR, 'top_up', [1n], 15n*10n**14n, log)); step('t2_b1_topup_D', s);
s = ok(await sendExtra('E', ADDR, 'top_up', [1n], 1000000000000001n, log)); step('t2_b1_topup_E_odd_wei', s);
const team = [[H.C_ADDR.toLowerCase(), 5000], [extra.F.address.toLowerCase(), 3000], [extra.G.address.toLowerCase(), 2000]];
s = ok(await H.sendAs('C', ADDR, 'commit_team', [1n, ch(H.C_ADDR, 'pb-t2-b1'), JSON.stringify(team)], 10n**15n, log)); step('t2_b1_commit_team_C', s, { team });
// B2 extension + opt-out + solo win
const dl2 = now + 1800;
s = ok(await H.sendAs('B', ADDR, 'post_bounty', ['ProofBounty README proof (extended)', crit, BigInt(dl2)], 2n*10n**15n, log)); step('t2_b2_post', s, { deadline: dl2 });
s = ok(await H.sendAs('A', ADDR, 'top_up', [2n], 10n**15n, log)); step('t2_b2_topup_A_stays', s);
s = ok(await sendExtra('D', ADDR, 'top_up', [2n], 10n**15n, log)); step('t2_b2_topup_D_will_opt_out', s);
s = ok(await H.sendAs('B', ADDR, 'extend_deadline', [2n, BigInt(dl2 + 900)], undefined, log)); step('t2_b2_extend', s, { old_deadline: dl2, new_deadline: dl2 + 900 });
s = ok(await sendExtra('D', ADDR, 'opt_out', [2n], undefined, log)); step('t2_b2_opt_out_D', s);
b = await H.readJ(ADDR, 'get_bounty', [2], log);
await H.waitChainPast(Number(b.grace_until), 'b2 grace end', log);
s = ok(await sendExtra('E', ADDR, 'top_up', [2n], 5n*10n**14n, log)); step('t2_b2_topup_E_after_grace', s);
s = ok(await sendExtra('F', ADDR, 'commit', [2n, ch(extra.F.address, 'pb-t2-b2')], 10n**15n, log)); step('t2_b2_commit_solo_F', s);
// B1 reveal/assess/split
await H.waitChainPast(dl1, 'b1 deadline', log);
s = ok(await H.sendAs('C', ADDR, 'reveal', [1n, proof, 'pb-t2-b1'], undefined, log)); step('t2_b1_reveal_C', s);
await H.waitChainPast(dl1 + 900, 'b1 reveal end', log);
s = ok(await H.sendAs('A', ADDR, 'assess', [1n, 1n], undefined, log)); step('t2_b1_assess_team', s);
b = await H.readJ(ADDR, 'get_bounty', [1], log);
const balF = BigInt(await H.readJ(ADDR, 'get_balance', [extra.F.address], log));
const balG = BigInt(await H.readJ(ADDR, 'get_balance', [extra.G.address], log));
rec.step('t2_b1_outcome_split', b.state === 'PAID' && balF === 2250000000000000n && balG === 1500000000000000n,
  { state: b.state, pot_paid: b.pot_paid, F: balF.toString(), G: balG.toString() });
if (b.state === 'PAID') {
  s = ok(await sendExtra('G', ADDR, 'withdraw', [], undefined, log)); step('t2_b1_withdraw_G', s);
}
// B2 reveal/assess
await H.waitChainPast(dl2 + 900, 'b2 extended deadline', log);
s = ok(await sendExtra('F', ADDR, 'reveal', [2n, proof, 'pb-t2-b2'], undefined, log)); step('t2_b2_reveal_F', s);
await H.waitChainPast(dl2 + 900 + 900, 'b2 reveal end', log);
s = ok(await H.sendAs('A', ADDR, 'assess', [2n, 1n], undefined, log)); step('t2_b2_assess_F', s);
b = await H.readJ(ADDR, 'get_bounty', [2], log);
rec.step('t2_b2_outcome', b.state === 'PAID' && b.pot_paid === '3500000000000000', { state: b.state, pot_paid: b.pot_paid });
// withdraws
for (const [name, who] of [['C', 'C'], ['A', 'A'], ['B', 'B']]) {
  const bal = BigInt(await H.readJ(ADDR, 'get_balance', [H.addrs[who]], log));
  if (bal > 0n) { s = ok(await H.sendAs(who, ADDR, 'withdraw', [], undefined, log)); step('t2_withdraw_' + name, s, { amount: bal.toString() }); }
}
for (const name of ['D', 'E', 'F', 'G']) {
  const bal = BigInt(await H.readJ(ADDR, 'get_balance', [extra[name].address], log));
  if (bal > 0n) { s = ok(await sendExtra(name, ADDR, 'withdraw', [], undefined, log)); step('t2_withdraw_' + name, s, { amount: bal.toString() }); }
}
const cfg = await H.readJ(ADDR, 'get_config', [], log);
rec.step('t2_final_conservation', cfg.open_locked_wei === '0' && cfg.bonds_held_wei === '0' && cfg.credited_wei === '0', cfg);
log('EXHIBIT TWIN2 ALL DONE');
