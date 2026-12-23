import * as H from '/home/hatch/workspace/steward-fix-dec4/live/harness.mjs';
import { extra, sendExtra } from './wallets.mjs';
import { readFileSync } from 'fs';
import { createHash } from 'node:crypto';
const DIR = '/home/hatch/workspace/week-dec11/proofbounty-milestone-3feat';
const log = H.makeLog(DIR + '/live/exhibit-production.log');
const prod = JSON.parse(readFileSync(DIR + '/live/deployment-production.json', 'utf8'));
const ADDR = prod.address;
log('production', ADDR);
const rec = H.makeRecorder(DIR + '/live/exhibit-production-results.json', { contract: ADDR }, log);
const ok = (s) => { if (!H.okTx(s)) throw new Error(s.fn + ' not ok ' + JSON.stringify(H.receiptSummary(s.receipt))); return s; };
const step = (name, s, d = {}) => rec.step(name, true, { hash: s.hash, ...d });
const url = 'https://raw.githubusercontent.com/amhamza125/proofbounty/main/README.md';
const crit = 'The proof page is the ProofBounty project README: it contains the word ProofBounty and describes an open bounty market where a poster locks a GEN reward and hunters commit a hash of their proof.';
const ch = (addr, nonce) => createHash('sha256').update(url + addr.toLowerCase() + nonce).digest('hex');
const now = await H.chainNow(log); log('chain now', now);
const DAY = 86400;

// P1: co-funded by 3, team commit declared (reveal/assess after deadline)
let s = ok(await H.sendAs('B', ADDR, 'post_bounty', ['ProofBounty README proof (co-funded team)', crit, BigInt(now + 2 * DAY)], 10n**16n, log));
step('p1_post', s, { deadline: now + 2 * DAY });
s = ok(await H.sendAs('A', ADDR, 'top_up', [1n], 5n*10n**15n, log)); step('p1_topup_A', s);
s = ok(await sendExtra('D', ADDR, 'top_up', [1n], 3n*10n**15n, log)); step('p1_topup_D', s);
s = ok(await sendExtra('E', ADDR, 'top_up', [1n], 2n*10n**15n, log)); step('p1_topup_E', s);
let b = await H.readJ(ADDR, 'get_bounty', [1], log);
rec.step('p1_pot_readback', b.pot === '20000000000000000' && b.nfunders === '3',
  { pot: b.pot, funders: await H.readJ(ADDR, 'list_funders', [1], log) });
const team = [[H.C_ADDR.toLowerCase(), 5000], [extra.F.address.toLowerCase(), 3000], [extra.G.address.toLowerCase(), 2000]];
s = ok(await H.sendAs('C', ADDR, 'commit_team', [1n, ch(H.C_ADDR, 'pb-ms-p1'), JSON.stringify(team)], 10n**15n, log));
step('p1_commit_team_C', s, { team });

// P2: extension + opt-out
s = ok(await H.sendAs('B', ADDR, 'post_bounty', ['ProofBounty README proof (extended)', crit, BigInt(now + 2 * DAY)], 10n**16n, log));
step('p2_post', s, { deadline: now + 2 * DAY });
s = ok(await H.sendAs('A', ADDR, 'top_up', [2n], 4n*10n**15n, log)); step('p2_topup_A_stays', s);
s = ok(await sendExtra('D', ADDR, 'top_up', [2n], 4n*10n**15n, log)); step('p2_topup_D_will_opt_out', s);
s = ok(await H.sendAs('B', ADDR, 'extend_deadline', [2n, BigInt(now + 3 * DAY)], undefined, log));
step('p2_extend', s, { old_deadline: now + 2 * DAY, new_deadline: now + 3 * DAY });
s = ok(await sendExtra('D', ADDR, 'opt_out', [2n], undefined, log)); step('p2_opt_out_D', s);
s = ok(await sendExtra('D', ADDR, 'withdraw', [], undefined, log)); step('p2_withdraw_D_optout', s);
b = await H.readJ(ADDR, 'get_bounty', [2], log);
rec.step('p2_state_after_optout', b.topups === '4000000000000000' && b.extensions === '1',
  { topups: b.topups, extensions: b.extensions, grace_until: b.grace_until, ext_history: b.ext_history });

// P3: cancel blocked by top-up, refund-first, cancel, withdraw
s = ok(await H.sendAs('B', ADDR, 'post_bounty', ['Cancel refund-first branch', crit, BigInt(now + 2 * DAY)], 10n**16n, log));
step('p3_post', s, { deadline: now + 2 * DAY });
s = ok(await H.sendAs('A', ADDR, 'top_up', [3n], 2n*10n**15n, log)); step('p3_topup_A', s);
s = await H.expectErrorAs('B', ADDR, 'cancel', [3n], 'HAS_TOPUPS', log);
rec.step('p3_cancel_blocked_has_topups', s.code_found, { hash: s.hash, code_found: s.code_found });
s = ok(await H.sendAs('B', ADDR, 'refund_topups', [3n], undefined, log)); step('p3_refund_topups', s);
s = ok(await H.sendAs('B', ADDR, 'cancel', [3n], undefined, log)); step('p3_cancel_after_refund', s);
s = ok(await H.sendAs('A', ADDR, 'withdraw', [], undefined, log)); step('p3_withdraw_A_refund', s);
s = ok(await H.sendAs('B', ADDR, 'withdraw', [], undefined, log)); step('p3_withdraw_B_reward', s);
const cfg = await H.readJ(ADDR, 'get_config', [], log); log('final config', H.js(cfg));
rec.step('final_config', true, cfg);
log('EXHIBIT PRODUCTION ALL DONE');
