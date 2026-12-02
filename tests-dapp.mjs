// dApp regression tests for the v0.4.1 steward response (PB-2d).
// Run: npm run test:dapp   (node --test, no dependencies beyond the app's own)
//
// What this proves, without a browser or a chain:
//  1. Withdrawal reporting (PB-2c): balanceDelta returns landed:false for
//     a fee-only balance DECREASE and for zero movement, and landed:true
//     only when the wallet balance actually rises. A negative delta is a
//     fee leaving the wallet, never a payout landing. withdrawOutcome
//     separates "not executed" / "executed, delivery unconfirmed" /
//     "delivered" - execution is never claimed from a delta alone.
//  2. Unconfirmed writes (PB-2b): noteKindForWrite is a strict
//     FINALIZED + FINISHED_WITH_RETURN allowlist. A null receipt, an
//     ACCEPTED-only receipt, or a FINALIZED-but-NOT_VOTED receipt is
//     never "ok" - so no write handler can announce completion before
//     consensus confirms it. A failed/null "before" balance read throws
//     instead of coercing to 0n (which would fake a landing).
//  3. Phase gates (PB-2a): revealGate / assessGate open exactly at the
//     contract's boundaries (reveal at t >= deadline, assess at
//     t > reveal_end) and assessGate blocks while an earlier submission
//     is still COMMITTED or REVEALED (strict FIFO), naming the blocker.
import test from "node:test";
import assert from "node:assert/strict";
// writeProof.js imports nothing (not even config), so these tests run in
// plain node with no browser and no chain. genlayer.js wraps the same
// functions with the live RPC URL and re-exports them for the app.
import { balanceDeltaAt, landedFromDelta, noteKindForWrite, withdrawOutcome } from "./src/lib/writeProof.js";
import { revealGate, assessGate } from "./src/lib/phases.js";

// --- PB-2c: withdrawal reporting -------------------------------------------
test("landedFromDelta: only a balance RISE counts as landed", () => {
  assert.equal(landedFromDelta(-5n), false); // fee-only decrease: never landed
  assert.equal(landedFromDelta(0n), false); // no movement: never landed
  assert.equal(landedFromDelta(1n), true); // any rise: landed
});

function stubNativeBalance(hexWei) {
  globalThis.fetch = async () => ({ json: async () => ({ result: hexWei }) });
}

test("balanceDelta: fee-only decrease is NOT a landing", async () => {
  stubNativeBalance("0x1f40"); // 8000 wei after; before was 10000
  const r = await balanceDeltaAt("https://example.invalid", "0x" + "a".repeat(40), 10000n);
  assert.equal(r.deltaWei, -2000n);
  assert.equal(r.landed, false);
});

test("balanceDelta: zero movement is NOT a landing", async () => {
  stubNativeBalance("0x2710"); // 10000 wei after; before was 10000
  const r = await balanceDeltaAt("https://example.invalid", "0x" + "a".repeat(40), 10000n);
  assert.equal(r.deltaWei, 0n);
  assert.equal(r.landed, false);
});

test("balanceDelta: a failed/null 'before' read throws instead of coercing to 0n", async () => {
  // `after - null` would coerce null to 0n in JS and fake a landing out
  // of any positive wallet balance - the guard must throw first.
  await assert.rejects(
    balanceDeltaAt("https://example.invalid", "0x" + "a".repeat(40), null),
    /beforeWei must be a bigint/
  );
  await assert.rejects(
    balanceDeltaAt("https://example.invalid", "0x" + "a".repeat(40), undefined),
    /beforeWei must be a bigint/
  );
});

test("withdrawOutcome: execution and delivery are never conflated", () => {
  assert.equal(withdrawOutcome({ executed: false, deltaWei: 5000n }), "not-executed");
  assert.equal(withdrawOutcome({ executed: false, deltaWei: -100n }), "not-executed");
  assert.equal(withdrawOutcome({ executed: true, deltaWei: 5000n }), "delivered");
  assert.equal(withdrawOutcome({ executed: true, deltaWei: 0n }), "executed-unconfirmed");
  assert.equal(withdrawOutcome({ executed: true, deltaWei: -100n }), "executed-unconfirmed");
});

// --- PB-2b: unconfirmed writes stay pending --------------------------------
// Strict allowlist, mirroring live/common.mjs `okTx`: "ok" ONLY for a
// FINALIZED receipt (status 7 or statusName "FINALIZED") whose execution
// finished with a return value. The old rule fell through to "ok" for
// any non-null receipt that was not FINISHED_WITH_ERROR - a NOT_VOTED
// receipt from a stalled chain, or an ACCEPTED-only one, was announced
// as done.
test("noteKindForWrite: null receipt stays pending, never ok", () => {
  assert.equal(noteKindForWrite(null), "pending");
  assert.equal(noteKindForWrite(undefined), "pending");
});

test("noteKindForWrite: only FINALIZED + FINISHED_WITH_RETURN is ok", () => {
  const ok = { statusName: "FINALIZED", execName: "FINISHED_WITH_RETURN" };
  assert.equal(noteKindForWrite(ok), "ok");
  // Numeric status 7 is FINALIZED (the live suites use the same okTx check).
  assert.equal(noteKindForWrite({ status: 7, execName: "FINISHED_WITH_RETURN" }), "ok");
  assert.equal(noteKindForWrite({ status: "7", txExecutionResultName: "FINISHED_WITH_RETURN" }), "ok");
  // A successful execution that is not finalized yet is still pending.
  assert.equal(noteKindForWrite({ statusName: "ACCEPTED", execName: "FINISHED_WITH_RETURN" }), "pending");
  assert.equal(noteKindForWrite({ execName: "FINISHED_WITH_RETURN" }), "pending");
  // An empty receipt object proves nothing.
  assert.equal(noteKindForWrite({}), "pending");
});

test("noteKindForWrite: stalled-chain and failed receipts are error, never ok", () => {
  // The stall's signature: FINALIZED status, NOT_VOTED execution.
  assert.equal(noteKindForWrite({ status: 7, execName: "NOT_VOTED" }), "error");
  assert.equal(noteKindForWrite({ statusName: "FINALIZED", txExecutionResultName: "NOT_VOTED" }), "error");
  assert.equal(noteKindForWrite({ statusName: "FINALIZED", execName: "FINISHED_WITH_ERROR" }), "error");
  assert.equal(noteKindForWrite({ statusName: "FINALIZED", execName: "UNDETERMINED" }), "error");
  assert.equal(noteKindForWrite({ statusName: "FINALIZED", execName: "MAJORITY_DISAGREE" }), "error");
  assert.equal(noteKindForWrite({ statusName: "FINALIZED", execName: "CANCELED" }), "error");
  // Finalized with no readable execution result: cannot prove success.
  assert.equal(noteKindForWrite({ statusName: "FINALIZED" }), "error");
  // In-flight (not finalized) with an unknown/failed execution: pending
  // while consensus may still move, error only on explicit failure.
  assert.equal(noteKindForWrite({ statusName: "ACCEPTED", execName: "NOT_VOTED" }), "pending");
  assert.equal(noteKindForWrite({ statusName: "PENDING", execName: "NOT_VOTED" }), "pending");
  assert.equal(noteKindForWrite({ statusName: "ACCEPTED", execName: "FINISHED_WITH_ERROR" }), "error");
});

// --- PB-2a: phase gates ------------------------------------------------------
const BOUNTY = {
  state: "OPEN",
  deadline: "1000",
  reveal_end: "1100",
  assess_deadline: "1300",
};

test("revealGate: closed before the deadline, open at it, closed after the window", () => {
  assert.deepEqual(revealGate(BOUNTY, 999), { open: false, code: "BEFORE_DEADLINE" });
  assert.deepEqual(revealGate(BOUNTY, 1000), { open: true, code: "OK" });
  assert.deepEqual(revealGate(BOUNTY, 1100), { open: true, code: "OK" });
  assert.deepEqual(revealGate(BOUNTY, 1101), { open: false, code: "WINDOW_CLOSED" });
  assert.deepEqual(revealGate({ ...BOUNTY, state: "PAID" }, 1050), { open: true, code: "OK" });
  assert.deepEqual(revealGate({ ...BOUNTY, state: "EXPIRED" }, 1050), { open: false, code: "BAD_STATE" });
});

const SUB = { sid: "2", state: "REVEALED" };

test("assessGate: closed during the reveal window, open one second past it", () => {
  assert.deepEqual(assessGate(BOUNTY, SUB, [], 1100), { open: false, code: "REVEALS_OPEN" });
  assert.deepEqual(assessGate(BOUNTY, SUB, [], 1101), { open: true, code: "OK" });
  assert.deepEqual(assessGate(BOUNTY, SUB, [], 1301), { open: false, code: "ASSESS_CLOSED" });
});

test("assessGate: only REVEALED submissions on an OPEN bounty can be assessed", () => {
  assert.deepEqual(assessGate(BOUNTY, { sid: "2", state: "COMMITTED" }, [], 1200),
    { open: false, code: "NOT_REVEALED" });
  assert.deepEqual(assessGate({ ...BOUNTY, state: "PAID" }, SUB, [], 1200),
    { open: false, code: "BAD_STATE" });
});

test("assessGate: an earlier COMMITTED submission blocks assessment and is named", () => {
  const subs = [
    { sid: "1", state: "COMMITTED" },
    { sid: "2", state: "REVEALED" },
  ];
  assert.deepEqual(assessGate(BOUNTY, SUB, subs, 1200),
    { open: false, code: "EARLIER_UNRESOLVED", blockerSid: "1", blockerState: "COMMITTED" });
  // An earlier REVEALED submission also blocks (strict FIFO): it must be
  // assessed first, in commit order - the contract decides duplicates.
  assert.deepEqual(assessGate(BOUNTY, SUB, [{ sid: "1", state: "REVEALED" }], 1200),
    { open: false, code: "EARLIER_UNRESOLVED", blockerSid: "1", blockerState: "REVEALED" });
  // A LAPSED one does not block; neither do terminal verdicts.
  assert.deepEqual(assessGate(BOUNTY, SUB, [{ sid: "1", state: "LAPSED" }], 1200),
    { open: true, code: "OK" });
  assert.deepEqual(assessGate(BOUNTY, SUB, [{ sid: "1", state: "SHADOWED" }], 1200),
    { open: true, code: "OK" });
  assert.deepEqual(assessGate(BOUNTY, SUB, [{ sid: "1", state: "INVALID" }], 1200),
    { open: true, code: "OK" });
  // The comparison is numeric sid across the whole list, not array index:
  // a LATER submission never blocks an earlier one.
  assert.deepEqual(assessGate(BOUNTY, { sid: "1", state: "REVEALED" },
    [{ sid: "1", state: "REVEALED" }, { sid: "2", state: "REVEALED" }], 1200),
    { open: true, code: "OK" });
});
