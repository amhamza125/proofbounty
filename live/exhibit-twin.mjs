import * as H from '/home/hatch/workspace/steward-fix-dec4/live/harness.mjs';
import { extra, sendExtra, expectErrExtra } from './wallets.mjs';
import { readFileSync } from 'fs';
import { createHash } from 'node:crypto';
const DIR = '/home/hatch/workspace/week-dec11/proofbounty-milestone-3feat';
const log = H.makeLog(DIR + '/live/exhibit-twin.log');
const twin = JSON.parse(readFileSync(DIR + '/live/deployment-twin.json', 'utf8'));
const ADDR = twin.address;
log('twin', ADDR);
const rec = H.makeRecorder(DIR + '/live/exhibit-twin-results.json', { contract: ADDR }, log);
const ok = (s) => { if (!H.okTx(s)) throw new Error(s.fn + ' not ok ' + JSON.stringify(H.receiptSummary(s.receipt))); return s; };
const step = (name, s, extraDetail = {}) => rec.step(name, true, { hash: s.hash, ...extraDetail });
const url = 'https://example.com/';
const crit = 'The proof page must be the Example Domain page: it shows the heading "Example Domain" and explains the domain is for use in documentation examples.';
const ch = (addr, nonce) => createHash('sha256').update(url + addr.toLowerCase() + nonce).digest('hex');
const now = await H.chainNow(log); log('chain now', now);

// B1: co-funded by 3, team-of-3 win
const dl1 = now + 1800;
let s = ok(await H.sendAs('B', ADDR, 'post_bounty', ['Example Domain proof (co-funded team)', crit, BigInt(dl1)], 2n*10n**15n, log));
step('b1_post', s, { deadline: dl1 });
s = ok(await H.sendAs('A', ADDR, 'top_up', [1n], 3n*10n**15n, log)); step('b1_topup_A', s);
s = ok(await sendExtra('D', ADDR, 'top_up', [1n], 15n*10n**14n, log)); step('b1_topup_D', s);
s = ok(await sendExtra('E', ADDR, 'top_up', [1n], 1000000000000001n, log)); step('b1_topup_E_odd_wei', s);
let b = await H.readJ(ADDR, 'get_bounty', [1], log); log('b1', H.js(b));
if (b.pot !== '8500000000000001' || b.nfunders !== '3') throw new Error('b1 pot mismatch ' + b.pot);
rec.step('b1_pot_readback', true, { pot: b.pot, funders: await H.readJ(ADDR, 'list_funders', [1], log) });
const team = [[H.C_ADDR.toLowerCase(), 5000], [extra.F.address.toLowerCase(), 3000], [extra.G.address.toLowerCase(), 2000]];
s = ok(await H.sendAs('C', ADDR, 'commit_team', [1n, ch(H.C_ADDR, 'pb-ms-b1'), JSON.stringify(team)], 10n**15n, log));
step('b1_commit_team_C', s, { team });

// B2: extension + opt-out + grace pause + new top-up + solo win
const dl2 = now + 1500;
s = ok(await H.sendAs('B', ADDR, 'post_bounty', ['Example Domain proof (extended)', crit, BigInt(dl2)], 2n*10n**15n, log));
step('b2_post', s, { deadline: dl2 });
s = ok(await H.sendAs('A', ADDR, 'top_up', [2n], 10n**15n, log)); step('b2_topup_A_stays', s);
s = ok(await sendExtra('D', ADDR, 'top_up', [2n], 10n**15n, log)); step('b2_topup_D_will_opt_out', s);
s = ok(await H.sendAs('B', ADDR, 'extend_deadline', [2n, BigInt(dl2 + 1500)], undefined, log));
step('b2_extend', s, { old_deadline: dl2, new_deadline: dl2 + 1500 });
b = await H.readJ(ADDR, 'get_bounty', [2], log); log('b2 extended', H.js(b));
const graceUntil = Number(b.grace_until);
s = ok(await sendExtra('D', ADDR, 'opt_out', [2n], undefined, log)); step('b2_opt_out_D', s);
// top-up attempt during grace: expect GRACE_PAUSED (if grace lapses mid-tx it lands as the post-grace top-up)
let eTopupDone = false;
try {
  const es = await expectErrExtra('E', ADDR, 'top_up', [2n], 'GRACE_PAUSED', log, 5n*10n**14n);
  rec.step('b2_topup_during_grace_paused', es.code_found, { hash: es.hash, code_found: es.code_found });
} catch (e) {
  log('grace topup landed instead (grace lapsed mid-tx):', String(e.message).slice(0, 120));
  eTopupDone = true;
  rec.step('b2_topup_during_grace_paused', false, { note: 'grace lapsed before execution; top-up landed as post-grace top-up' });
}
await H.waitChainPast(graceUntil, 'b2 grace end', log);
if (!eTopupDone) {
  s = ok(await sendExtra('E', ADDR, 'top_up', [2n], 5n*10n**14n, log)); step('b2_topup_E_after_grace', s);
}
s = ok(await H.sendAs('C', ADDR, 'commit', [2n, ch(H.C_ADDR, 'pb-ms-b2')], 10n**15n, log));
step('b2_commit_solo_C', s);

// B3: co-funded expiry refunds
const dl3 = (await H.chainNow(log)) + 700;
s = ok(await H.sendAs('B', ADDR, 'post_bounty', ['Expiry refund branch', crit, BigInt(dl3)], 2n*10n**15n, log));
step('b3_post', s, { deadline: dl3 });
s = ok(await H.sendAs('A', ADDR, 'top_up', [3n], 10n**15n, log)); step('b3_topup_A', s);
s = ok(await sendExtra('D', ADDR, 'top_up', [3n], 5n*10n**14n, log)); step('b3_topup_D', s);

// B4: cancel blocked by top-up, refund-first, cancel
const dl4 = (await H.chainNow(log)) + 2400;
s = ok(await H.sendAs('B', ADDR, 'post_bounty', ['Cancel refund-first branch', crit, BigInt(dl4)], 2n*10n**15n, log));
step('b4_post', s, { deadline: dl4 });
s = ok(await H.sendAs('A', ADDR, 'top_up', [4n], 10n**15n, log)); step('b4_topup_A', s);
s = await H.expectErrorAs('B', ADDR, 'cancel', [4n], 'HAS_TOPUPS', log);
rec.step('b4_cancel_blocked_has_topups', s.code_found, { hash: s.hash, code_found: s.code_found });
s = ok(await H.sendAs('B', ADDR, 'refund_topups', [4n], undefined, log)); step('b4_refund_topups', s);
s = ok(await H.sendAs('B', ADDR, 'cancel', [4n], undefined, log)); step('b4_cancel_after_refund', s);

// B5: old-feature regression, same-URL shadow
const dl5 = (await H.chainNow(log)) + 900;
s = ok(await H.sendAs('B', ADDR, 'post_bounty', ['Example Domain proof (regression)', crit, BigInt(dl5)], 2n*10n**15n, log));
step('b5_post', s, { deadline: dl5 });
s = ok(await H.sendAs('C', ADDR, 'commit', [5n, ch(H.C_ADDR, 'pb-ms-b5')], 10n**15n, log)); step('b5_commit_C', s);
s = ok(await sendExtra('D', ADDR, 'commit', [5n, ch(extra.D.address, 'pb-ms-b5d')], 10n**15n, log)); step('b5_commit_D_same_url', s);

// B3 expiry
await H.waitChainPast(dl3 + 240, 'b3 assess deadline', log);
const balA0 = BigInt(await H.readJ(ADDR, 'get_balance', [H.A_ADDR], log));
const balD0 = BigInt(await H.readJ(ADDR, 'get_balance', [extra.D.address], log));
const balB0 = BigInt(await H.readJ(ADDR, 'get_balance', [H.B_ADDR], log));
s = ok(await H.sendAs('C', ADDR, 'expire', [3n], undefined, log)); step('b3_expire', s);
const dA = BigInt(await H.readJ(ADDR, 'get_balance', [H.A_ADDR], log)) - balA0;
const dD = BigInt(await H.readJ(ADDR, 'get_balance', [extra.D.address], log)) - balD0;
const dB = BigInt(await H.readJ(ADDR, 'get_balance', [H.B_ADDR], log)) - balB0;
const expOk = dA === 10n**15n && dD === 5n*10n**14n && dB === 2n*10n**15n;
rec.step('b3_expiry_refunds_exact', expOk, { delta_A: dA.toString(), delta_D: dD.toString(), delta_B: dB.toString() });
if (!expOk) throw new Error('b3 refunds mismatch');

// B5 reveal + shadow + assess
await H.waitChainPast(dl5, 'b5 deadline', log);
s = ok(await H.sendAs('C', ADDR, 'reveal', [5n, url, 'pb-ms-b5'], undefined, log)); step('b5_reveal_C', s);
s = ok(await sendExtra('D', ADDR, 'reveal', [5n, url, 'pb-ms-b5d'], undefined, log)); step('b5_reveal_D_shadowed', s);
let sub2 = await H.readJ(ADDR, 'get_submission', [5, 2], log);
rec.step('b5_shadowed_state', sub2.state === 'SHADOWED', { state: sub2.state });
await H.waitChainPast(dl5 + 120, 'b5 reveal end', log);
s = ok(await H.sendAs('A', ADDR, 'assess', [5n, 1n], undefined, log)); step('b5_assess_C_valid', s);
b = await H.readJ(ADDR, 'get_bounty', [5], log);
rec.step('b5_paid', b.state === 'PAID', { state: b.state, pot_paid: b.pot_paid });

// B1 reveal + assess + team split claims
await H.waitChainPast(dl1, 'b1 deadline', log);
s = ok(await H.sendAs('C', ADDR, 'reveal', [1n, url, 'pb-ms-b1'], undefined, log)); step('b1_reveal_C', s);
await H.waitChainPast(dl1 + 120, 'b1 reveal end', log);
s = ok(await H.sendAs('A', ADDR, 'assess', [1n, 1n], undefined, log)); step('b1_assess_team_valid', s);
const balF = BigInt(await H.readJ(ADDR, 'get_balance', [extra.F.address], log));
const balG = BigInt(await H.readJ(ADDR, 'get_balance', [extra.G.address], log));
const splitOk = balF === 2550000000000000n && balG === 1700000000000000n;
rec.step('b1_team_split_exact', splitOk, { F: balF.toString(), G: balG.toString(), lead_share_expected: '4250000000000001' });
if (!splitOk) throw new Error('b1 split mismatch');
s = ok(await sendExtra('F', ADDR, 'withdraw', [], undefined, log)); step('b1_withdraw_F', s);
s = ok(await sendExtra('G', ADDR, 'withdraw', [], undefined, log)); step('b1_withdraw_G', s);

// B2 reveal + assess (extended deadline)
await H.waitChainPast(dl2 + 1500, 'b2 extended deadline', log);
s = ok(await H.sendAs('C', ADDR, 'reveal', [2n, url, 'pb-ms-b2'], undefined, log)); step('b2_reveal_C', s);
await H.waitChainPast(dl2 + 1500 + 120, 'b2 reveal end', log);
s = ok(await H.sendAs('A', ADDR, 'assess', [2n, 1n], undefined, log)); step('b2_assess_solo_valid', s);
b = await H.readJ(ADDR, 'get_bounty', [2], log);
rec.step('b2_paid_pot', b.state === 'PAID' && b.pot_paid === '3500000000000000', { state: b.state, pot_paid: b.pot_paid });

// final withdraws
s = ok(await H.sendAs('C', ADDR, 'withdraw', [], undefined, log)); step('withdraw_C_all', s);
s = ok(await H.sendAs('A', ADDR, 'withdraw', [], undefined, log)); step('withdraw_A_refunds', s);
s = ok(await H.sendAs('B', ADDR, 'withdraw', [], undefined, log)); step('withdraw_B_refunds', s);
s = ok(await sendExtra('D', ADDR, 'withdraw', [], undefined, log)); step('withdraw_D_optout_expiry_bond', s);
const cfg = await H.readJ(ADDR, 'get_config', [], log); log('final config', H.js(cfg));
rec.step('final_conservation', cfg.open_locked_wei === '0' && cfg.bonds_held_wei === '0' && cfg.credited_wei === '0', cfg);
log('EXHIBIT TWIN ALL DONE');
