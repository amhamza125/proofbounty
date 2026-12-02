// Phase gates for the v2 lifecycle (ProofBounty.py v0.4.0), shared by the
// UI and the repo tests. These mirror the contract's gates exactly - the
// buttons offer only what the contract will accept - but the contract
// remains the authority: a stale clock or a race can still make a call
// revert, and the UI reports that error honestly.
//
// Contract rules:
//   commits close at the deadline;
//   reveals open only at t >= deadline and close at t > reveal_end;
//   assessment opens only at t > reveal_end and closes at assess_deadline;
//   assessment waits while any earlier submission is still COMMITTED or
//   REVEALED (EARLIER_UNRESOLVED - a COMMITTED one must first reveal or
//   be marked lapsed; a REVEALED one must first be assessed, in commit
//   order). A same-proof earlier reveal does not block in the UI - the
//   contract marks the duplicate SHADOWED at assess time - but the gate
//   cannot know the proof matches without the content hash, so it blocks
//   on every earlier REVEALED submission and lets the contract decide.
//
// Each gate returns { open, code, blockerSid?, blockerState? }. Codes:
//   OK | BEFORE_DEADLINE | WINDOW_CLOSED | BAD_STATE | NOT_REVEALED |
//   REVEALS_OPEN | ASSESS_CLOSED | EARLIER_UNRESOLVED

export function revealGate(bounty, now) {
  const state = bounty?.state;
  if (state !== "OPEN" && state !== "PAID") return { open: false, code: "BAD_STATE" };
  if (now < Number(bounty.deadline)) return { open: false, code: "BEFORE_DEADLINE" };
  if (now > Number(bounty.reveal_end)) return { open: false, code: "WINDOW_CLOSED" };
  return { open: true, code: "OK" };
}

export function assessGate(bounty, sub, subs, now) {
  if (bounty?.state !== "OPEN") return { open: false, code: "BAD_STATE" };
  if (sub?.state !== "REVEALED") return { open: false, code: "NOT_REVEALED" };
  if (now <= Number(bounty.reveal_end)) return { open: false, code: "REVEALS_OPEN" };
  if (now > Number(bounty.assess_deadline)) return { open: false, code: "ASSESS_CLOSED" };
  const blocker = (subs || []).find(
    (s) => Number(s.sid) < Number(sub.sid) && (s.state === "COMMITTED" || s.state === "REVEALED")
  );
  if (blocker) return { open: false, code: "EARLIER_UNRESOLVED", blockerSid: blocker.sid, blockerState: blocker.state };
  return { open: true, code: "OK" };
}
