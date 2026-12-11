# ProofBounty

**Post a bounty, lock the reward, and let proof do the talking — the earliest commit whose proof a GenLayer jury validates takes the pot. Now the pot can be co-funded: anyone can top it up before the deadline.**

ProofBounty is an open bounty market built on a GenLayer Intelligent Contract (GenLayer Studio / Studionet, chain 61999). A poster describes a deliverable, writes the acceptance criteria, and locks a GEN reward in the contract. Hunters race to deliver — submissions are **commit–reveal**: a hunter first commits a hash of their proof, and only reveals the proof itself inside the reveal window, so a rival cannot see a finished deliverable and re-file it before the deadline. A validator jury fetches the revealed page and judges it against the poster's criteria. The first `VALID` proof wins the whole pool; if nobody delivers, every funder is refunded exactly their contribution.

## Live app

**https://proofbounty-ameer-hamza-s-projects2.vercel.app**

## Contracts

| Studionet (chain 61999) | Address |
|---|---|
| Production (v0.5.0, co-funding milestone) | [`0xb885668FED0300ccA0E6b11f7fdbe8B505ba51Cd`](https://explorer-studio.genlayer.com/address/0xb885668FED0300ccA0E6b11f7fdbe8B505ba51Cd) |
| Proof twin (v0.5.0, fast-clock) | [`0xeE1a40849bEf85f4AB9F7639b0955C42A5378239`](https://explorer-studio.genlayer.com/address/0xeE1a40849bEf85f4AB9F7639b0955C42A5378239) |
| Original production (v0.4.1, single-funder) | [`0x2ACF0a3dF28F4A74B516F5bb1B69bFc9Df81DC38`](https://explorer-studio.genlayer.com/address/0x2ACF0a3dF28F4A74B516F5bb1B69bFc9Df81DC38) |

## Co-funding (the milestone)

The original ProofBounty had exactly one funder: the poster. v0.5.0 turns the reward into a pool anyone can grow:

- **`co_fund(bounty_id)`** (payable) — any address tops up an open bounty's pool before its deadline. Minimum top-up is the commit bond (0.001 GEN on production); at most 50 distinct funders per bounty. The poster's opening reward is simply the first contribution, and every contribution is recorded per funder on-chain (`list_funders`, `get_contribution`).
- **The pool only grows once hunters are in.** A hunter who committed against an advertised pool can never see it shrink: `withdraw_contribution(bounty_id, amount)` works only while the bounty is open, before the deadline **and before the first commit** — that first commit is the lock point. Even then, a funder can only withdraw up to their own recorded contribution (the creator cannot drain co-funders), and never below the minimum-reward pool.
- **Winner takes the full pool** — the sum of all contributions, credited to the hunter whose proof the jury judges `VALID`.
- **Exact refunds** — if the bounty expires with no valid proof, or the poster cancels before any commit, every funder is credited back exactly what they put in, to the wei. Pool always equals the sum of contributions; terminal branches credit exactly the pool in total, exactly once.

## How it works

1. **Post** — `post_bounty(title, criteria, deadline_ts)` with the reward attached (minimum 0.01 GEN on production). The poster's criteria are the exact text the jury will judge against.
2. **Co-fund** — anyone calls `co_fund(bounty_id)` with GEN attached to grow the pool before the deadline.
3. **Commit** — a hunter calls `commit(bounty_id, commit_hash)` with a small bond (0.001 GEN). The hash is `SHA-256(proof_url + hunter address + nonce)`, computed in the hunter's own browser — the proof stays secret until reveal.
4. **Reveal** — after the deadline, hunters reveal with `reveal(bounty_id, proof_url, nonce)`. Early reveals are rejected (`COMMITS_OPEN`); a duplicate of an earlier commit's proof is marked `SHADOWED` and can't win. A revealed hunter gets their bond credited back.
5. **Judge** — anyone calls `assess(bounty_id, submission_id)`, only after the reveal window closes (`REVEALS_OPEN` before that), in strict commit order (`EARLIER_COMMIT_UNRESOLVED` otherwise). The jury re-fetches the proof, verifies its SHA-256 against the hash bound at reveal, and judges it against the criteria. `VALID` pays the hunter the full pool; `INVALID` leaves the bounty open for the next reveal.
6. **Settle the rest** — unrevealed commits can be marked lapsed after the reveal window (bond to the poster). A bounty that expires with no valid proof refunds every funder exactly their contribution. Winnings, refunds and returned bonds collect as on-chain balances and are paid out with `withdraw()`.

## Features

- **Co-funded pools** — community top-ups with per-funder accounting, a hard lock point at the first commit, and exact per-funder refunds.
- **Commit–reveal submissions** — proofs stay hidden until the reveal window, so original work can't be copied for the win before the deadline.
- **Commit bond** — returned on reveal; forfeited to the poster if a commit lapses unrevealed.
- **Earliest commit wins** — assessments run in strict commit order; a later commit cannot jump the queue.
- **Shadow protection** — duplicates (same canonical URL or same content hash as an earlier commit) are `SHADOWED` and can never take the pool.
- **Pull-pattern payouts** — all credits land in per-account balances, withdrawn in one call.

## Contract methods

Writes: `post_bounty`, `co_fund`, `withdraw_contribution`, `commit`, `reveal`, `assess`, `mark_lapsed`, `expire`, `cancel`, `withdraw`

Reads: `get_config`, `get_bounty`, `list_bounties`, `list_submissions`, `get_contribution`, `list_funders`, `get_balance`

## Tests

```bash
python3 tests_offline.py     # original suite, 31 tests
python3 tests_cofunding.py   # co-funding suite, 13 tests
```

Both suites run the contract against a stubbed GenVM and assert exact-error rejections with unchanged state, plus fund conservation to the wei after every branch.

## The dApp

The board in this repo (`src/`) is a Vite + React app that talks to the production contract through genlayer-js: open bounties as pinned notices with pool and funder count, a post-a-bounty form, a co-funding panel on every bounty (funder list, top-up, and pre-lock contribution withdrawal), the hunter's commit–reveal panel, submission states, and a balance slip for winnings and refunds. Every number on the page is read from the chain, and every action calls the contract method of the same name.

## Run it locally

```bash
npm install
npm run dev      # local board
npm run build    # production build to dist/
```
