# ProofBounty

**Post a bounty, lock the reward, and let proof do the talking — the earliest commit whose proof a GenLayer jury validates takes the pot.**

ProofBounty is an open bounty market built on a GenLayer Intelligent Contract (GenLayer Studio / Studionet, chain 61999). A poster describes a deliverable, writes the acceptance criteria, and locks a GEN reward in the contract. Hunters race to deliver — submissions are **commit–reveal**: a hunter first commits a hash of their proof, and only reveals the proof itself inside the reveal window, so a rival cannot see a finished deliverable and re-file it before the deadline. A validator jury fetches the revealed page and judges it against the poster's criteria. The first `VALID` proof wins the reward; if nobody delivers, the poster is refunded in full.

## Live app

**https://proofbounty-ameer-hamza-s-projects2.vercel.app**

## Contracts

| Studionet (chain 61999) | Address |
|---|---|
| Production | [`0x2ACF0a3dF28F4A74B516F5bb1B69bFc9Df81DC38`](https://explorer-studio.genlayer.com/address/0x2ACF0a3dF28F4A74B516F5bb1B69bFc9Df81DC38) |
| Proof twin | [`0xd8488CeB594DbEdDb7ff38712994E3480Bf505a6`](https://explorer-studio.genlayer.com/address/0xd8488CeB594DbEdDb7ff38712994E3480Bf505a6) |

Historical Bradbury v1 deployment: production `0xa6C34451EF9f78CC9CC00809cc2385729A62B769`, proof twin `0xd6d899cc4df4747A1A1c39ecE3C9a0438a8B62b3`. The app and the current contracts above use Studionet.

## Verification

The deployed source is `ProofBounty.py` v0.4.1, SHA-256 `52574cf7d284e86e9458eb5008222f3978c1af8bc0ff83bc10bb23da77fe89d4`, deployed as written. On the Studionet proof twin, the full live suite passed: early reveal, early assessment, and out-of-order assessment were rejected with `COMMITS_OPEN`, `REVEALS_OPEN`, and `EARLIER_COMMIT_UNRESOLVED`; the first three bounties were paid, the later same-URL submission was `SHADOWED`, the lapse path worked, the unclaimed bounty expired, and the accounting conserved exactly. On production, bounty 1 is open with one commit.

## How it works

1. **Post** — `post_bounty(title, criteria, deadline_ts)` with the reward attached (minimum 0.01 GEN on production). The full reward is locked in the contract; the poster's criteria are the exact text the jury will judge against.
2. **Commit** — a hunter calls `commit(bounty_id, commit_hash)` with a small bond (0.001 GEN on production). The hash is `SHA-256(proof_url + hunter address + nonce)`, computed in the hunter's own browser — the proof stays secret until reveal, so a rival can't see it and re-file it while commits are still open.
3. **Reveal** — after the bounty deadline, hunters reveal with `reveal(bounty_id, proof_url, nonce)`. The contract rejects any reveal before the deadline (`COMMITS_OPEN`). It re-computes the hash: a reveal that doesn't match its commit is rejected, and a proof that turns out to be an earlier commit's copy is marked `SHADOWED` and can't win. A revealed hunter gets their bond credited back.
4. **Judge** — anyone calls `assess(bounty_id, submission_id)`, but only after the reveal window closes (`REVEALS_OPEN` before that). Assessment runs in strict commit order: it waits until every earlier submission has been judged or lapsed (`EARLIER_COMMIT_UNRESOLVED`), so a later commit cannot win by being assessed first, even with a completely different URL. A submission whose proof matches an earlier revealed proof — the same URL (canonicalized) or the same content hash — is marked `SHADOWED` at assessment time and can never win. The jury fetches the proof page and checks it against the criteria. A `VALID` verdict pays the hunter the reward on the spot and closes the bounty; an `INVALID` verdict leaves the bounty open for the next reveal.
5. **Settle the rest** — a commit that is never revealed can be marked lapsed after the reveal window, and its bond goes to the poster. A bounty that expires with no valid proof refunds the poster in full. Winnings, refunds and returned bonds collect as on-chain balances and are paid out with `withdraw()`.

## Features

- **Commit–reveal submissions** — proofs stay hidden until the reveal window, so original work can't be copied for the win before the deadline.
- **Commit bond** — every commit stakes a small bond, returned on reveal; a hunter who commits and never reveals forfeits it to the poster.
- **Earliest commit wins** — assessments run in commit order, so the earliest commit whose proof the jury validates takes the reward; a later commit cannot jump the queue, even with a different URL.
- **Full poster refund** — if no valid proof arrives before expiry, the locked reward comes back whole.
- **Shadow protection** — a revealed proof with the same canonical URL or the same content hash as an earlier commit is flagged and can never take the pot; duplicates are decided at assessment time by earliest commit, not by who revealed first.
- **Pull-pattern payouts** — all credits land in per-account balances, withdrawn in one call.

## Copy protection — what it does and does not do

Commit–reveal hides a proof URL only until reveal. After a reveal the page is public and its content can be copied freely — the contract cannot stop that. What the contract does guarantee: nobody can see a proof and re-file it while commits are still open (reveals are rejected before the deadline); assessments run in strict commit order, so a later commit cannot win by being assessed first, even with a different URL; and a duplicate — the same proof URL (canonicalized: lowercased scheme/host, trailing slash stripped) or the same proof content (identical SHA-256 hash) as an earlier reveal — is marked `SHADOWED` and can never win. What it does not guarantee: a reworded copy of the same work at a *different* URL is not detectable by the contract at all — only the jury judging the content can catch it, and only if the criteria make originality checkable. If the work was already public before the hunter committed, copy protection cannot establish authorship — the commit only proves who committed first, not who created it. A poster using alt-wallets can place unrevealed commits and force later hunters to resolve each one (mark lapsed, then assess) before their own assessment can run; the lapsed bonds return to the poster, so this churn costs the poster gas only. A submission marked `SHADOWED` stays `SHADOWED` even if the earlier reveal it duplicates later turns out `STALE` — the bond was already returned at reveal, so nothing is lost but the chance to win. A `STALE` verdict refunds nothing extra (the bond came back at reveal) and cannot be retried on the same bounty, because assessment happens after the commit deadline has passed. Finally, a withdrawal is reported as arrived only when the wallet balance actually rises after a finalized, successful withdrawal — that balance delta is a client-side net-balance check, not cryptographic proof of delivery: it can be fooled by an unrelated incoming transfer, and a payout smaller than its transaction fee nets negative even after the transfer lands.

## Contract methods

Writes: `post_bounty`, `commit`, `reveal`, `assess`, `mark_lapsed`, `expire`, `cancel`, `withdraw`

Reads: `get_config`, `get_bounty`, `list_bounties`, `list_submissions`, `get_balance`

## The dApp

The board in this repo (`src/`) is a Vite + React app that talks to the production contract through genlayer-js: open bounties as pinned notices, a post-a-bounty form, the hunter's commit–reveal panel (the hash is computed locally in the browser with Web Crypto and the reveal secret kept in the hunter's own browser storage), submission states, and a balance slip for winnings and refunds. Every number on the page is read from the chain, and every action calls the contract method of the same name.

## Run it locally

```bash
npm install
npm run dev      # local board
npm run build    # production build to dist/
```

The contract address defaults to production; set `VITE_CONTRACT_ADDRESS` to point the board at another deployment.
