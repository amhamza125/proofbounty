// Pure, dependency-free write proofs for ProofBounty (v0.4.1).
// This module imports nothing - not even config - so the repo's node:test
// suite can exercise the exact rules the UI applies, with no browser and
// no chain. genlayer.js wraps these with the live RPC URL and re-exports
// them for the app.

/**
 * What a write's receipt proves about its outcome.
 *
 * Strict allowlist, mirroring the team's own live-tooling rule (see
 * live/common.mjs `okTx`): a receipt proves success ONLY when it is
 * FINALIZED (status 7, or statusName "FINALIZED") AND its execution
 * finished with a return value. Anything else is never "ok":
 *
 * "ok"      — FINALIZED + FINISHED_WITH_RETURN. The call executed and
 *             consensus finalized it.
 * "pending" — receipt is null (polling timed out), or the receipt is
 *             not finalized yet (PENDING / ACCEPTED / PROPOSING / ...),
 *             or its execution result is unknown. The UI must keep a
 *             pending note with the explorer link and NEVER show the
 *             ok/completion text for this case.
 * "error"   — the execution explicitly failed, was cancelled, or its
 *             outcome is undetermined: FINISHED_WITH_ERROR, USER_ERROR,
 *             MAJORITY_DISAGREE, CANCELED, UNDETERMINED; or a FINALIZED
 *             receipt whose execution did not succeed (including
 *             NOT_VOTED - finalized without a vote, it will never become
 *             ok, so "pending" would be a lie). A NOT_VOTED execution on
 *             a receipt that is NOT finalized yet is "pending" instead:
 *             votes may still come.
 *
 * The old rule fell through to "ok" for any non-null receipt that was
 * not FINISHED_WITH_ERROR - so a NOT_VOTED receipt from a stalled
 * chain, or an ACCEPTED-only one, was announced as done. That directly
 * violated the steward's ask that unconfirmed writes stay pending.
 */
const SUCCESS_EXEC = "FINISHED_WITH_RETURN";
// Terminal execution failures: the call ran and failed, was cancelled,
// or its outcome is undetermined - "error" whatever the finalization
// state. NOT_VOTED is deliberately NOT in this set: on a receipt that
// is not finalized yet, votes may still come ("pending"); only a
// FINALIZED + NOT_VOTED receipt is terminal, caught by the `finalized`
// rule below.
const TERMINAL_ERROR_EXEC = new Set([
  "FINISHED_WITH_ERROR",
  "USER_ERROR",
  "MAJORITY_DISAGREE",
  "CANCELED",
  "UNDETERMINED",
]);

export function noteKindForWrite(receipt) {
  if (!receipt) return "pending";
  const status = receipt.statusName ?? receipt.status_name ?? receipt.status ?? null;
  const exec = receipt.execName ?? receipt.txExecutionResultName ?? receipt.exec ?? null;
  const execU = typeof exec === "string" ? exec.trim().toUpperCase() : null;
  const finalized =
    status === 7 ||
    status === "7" ||
    (typeof status === "string" && status.trim().toUpperCase() === "FINALIZED");
  if (finalized && execU === SUCCESS_EXEC) return "ok";
  if (execU && TERMINAL_ERROR_EXEC.has(execU)) return "error";
  if (finalized) return "error"; // finalized but execution did not succeed: terminal
  return "pending";
}

/**
 * A FINISHED_WITH_RETURN receipt does NOT prove a payout landed.
 * Only the recipient's balance delta does.
 *
 * landed is delta > 0n, nothing weaker: a fee-only movement makes the
 * balance DECREASE (delta < 0n), so it must never count as a landing.
 * (Do NOT require delta >= the expected payout: the transaction fee is
 * deducted from the same wallet, so the net delta is always payout minus
 * fee - the v1 live suite measured exactly that. delta > 0n is the
 * correct test; a payout smaller than its fee nets negative and stays
 * pending, which is safe - the receipt never claims an arrival that did
 * not happen.)
 */
export function landedFromDelta(deltaWei) {
  return BigInt(deltaWei) > 0n;
}

/**
 * Withdrawal outcome from execution proof + balance delta.
 * `executed` must be proven by the caller: a strict-allowlist receipt
 * (noteKindForWrite === "ok") AND the contract balance now reading 0.
 * The three outcomes are deliberately distinct - the UI must never
 * report "delivered" on execution alone, and never report "executed"
 * on a delta alone:
 *   "not-executed"       — the withdrawal did not execute on-chain
 *                           (unconfirmed, rejected, or never voted).
 *                           The board balance is unchanged; retry.
 *   "executed-unconfirmed" — executed on-chain, but the wallet balance
 *                           has not risen yet: either the transfer is still
 *                           settling, or the fee used up
 *                           the payout.
 *   "delivered"          — executed AND the wallet balance rose.
 */
export function withdrawOutcome({ executed, deltaWei }) {
  if (!executed) return "not-executed";
  return BigInt(deltaWei) > 0n ? "delivered" : "executed-unconfirmed";
}

export async function ethBalanceAt(rpcUrl, address) {
  const r = await fetch(rpcUrl, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ jsonrpc: "2.0", id: 1, method: "eth_getBalance", params: [address, "latest"] }),
  });
  const j = await r.json();
  if (typeof j.result !== "string") throw new Error("eth_getBalance failed");
  return BigInt(j.result);
}

export async function balanceDeltaAt(rpcUrl, address, beforeWei) {
  // A failed or missing "before" read must never silently become 0n:
  // `after - null` coerces null to 0n in JS, which would turn any
  // positive wallet balance into a false "landed". Callers must pass a
  // real bigint read (ethBalanceAt throws on failure); anything else is
  // a programming error, raised here rather than misreported.
  if (typeof beforeWei !== "bigint") {
    throw new Error("balanceDeltaAt: beforeWei must be a bigint balance read");
  }
  const after = await ethBalanceAt(rpcUrl, address);
  const delta = after - beforeWei;
  return { before: beforeWei, after, deltaWei: delta, landed: landedFromDelta(delta) };
}
