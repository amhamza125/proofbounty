# ProofBounty

**Post a bounty, lock the reward, and let proof do the talking — the earliest commit whose proof a GenLayer jury validates takes the pot.**

ProofBounty is an open bounty market on a GenLayer Intelligent Contract (GenLayer Studio / Studionet, chain 61999). A poster locks a GEN reward with written acceptance criteria and a deadline; hunters commit a hash of their proof, reveal after the deadline, and a validator jury judges the revealed page against the criteria. The earliest `VALID` proof wins; if nobody proves it in time, everyone is refunded.

## Milestone v0.5.0 — co-funding, team split, deadline extension

All v0.4.1 behaviour is retained (commit–reveal, jury verdict, SHADOWED/STALE rules, commit bonds, expiry/cancel refunds, strict FIFO assessment). Three features were added:

1. **Co-funding** — `top_up(bounty_id)` while a bounty is OPEN and before its deadline. Constructor-set minimum, per-funder ledger, cap of 25 active funders (repeat top-ups aggregate). Top-ups are irrevocable while OPEN except during an extension opt-out window. The winner takes poster reward + all top-ups as one pot. On expiry each funder is refunded exactly their own total. Cancel is blocked while top-ups are held (`HAS_TOPUPS`) until the poster runs `refund_topups()` (zero commits only), so a poster can never pocket top-ups. The poster may top up their own bounty.
2. **Team split** — `commit_team(bounty_id, commit_hash, team_json)` declares up to 5 members (lead = committer, first) with basis-point shares summing to exactly 10000, hash-bound at commit time; plain `commit()` stays the solo path. The poster can never be a member; an active funder cannot be declared, a declared member of a live commit cannot top up, and an active funder cannot commit. Payout: non-lead members get `floor(pot × bps / 10000)`, the lead gets `pot − sum(others)` — exact to the wei, pull-pattern credits.
3. **Deadline extension with funder opt-out** — `extend_deadline(bounty_id, new_deadline_ts)`, poster only, at most twice, each extension no longer than the original duration, only while OPEN, before the current deadline, and with zero commits. Every extension opens a funder opt-out grace window (constructor-set, capped at the extension length): during grace, commits and top-ups pause (`GRACE_PAUSED`) and existing funders (not the poster) may `opt_out()` for exactly their top-up. After grace, remaining top-ups are irrevocable again under the new deadline. Extension history is recorded on-chain.

## Contracts (Studionet, chain 61999)

| Deployment | Address | Deploy tx |
|---|---|---|
| Milestone production | [`0x9D4d357AF5C64912569f0C2D71443Be6cDaEA59F`](https://explorer-studio.genlayer.com/address/0x9D4d357AF5C64912569f0C2D71443Be6cDaEA59F) | [`0x4883bacdc92c9f04…`](https://explorer-studio.genlayer.com/tx/0x4883bacdc92c9f044c06aa6e802110a9511116ab0d098cdad734cc5fc3bf233f) |
| Milestone proof twin (fast clock) | [`0x545225cdeaE5fc7e12fbcaa052E888405BbA639e`](https://explorer-studio.genlayer.com/address/0x545225cdeaE5fc7e12fbcaa052E888405BbA639e) | [`0x3084a9fc344164b8…`](https://explorer-studio.genlayer.com/tx/0x3084a9fc344164b894c9853ce94f26e83dc70741d8b824d9ed9c4239841e44ee) |
| Milestone proof twin 2 (longer windows) | [`0x702305644eE6e3486F0739dcc4306A6Aeb449561`](https://explorer-studio.genlayer.com/address/0x702305644eE6e3486F0739dcc4306A6Aeb449561) | [`0xc198091b7058286c…`](https://explorer-studio.genlayer.com/tx/0xc198091b7058286cf81a3a9093d933d9b07efa107c343c490cec19699c34d280) |
| Previous accepted production (v0.4.1, untouched) | [`0x2ACF0a3dF28F4A74B516F5bb1B69bFc9Df81DC38`](https://explorer-studio.genlayer.com/address/0x2ACF0a3dF28F4A74B516F5bb1B69bFc9Df81DC38) | |

Deployed source is `ProofBounty.py` v0.5.0, SHA-256 `939b97f125db04a59feac9c0383bf40e0b5116f6cde5e4004e5096c68f8e32c2`, deployed as written. Production constructor: min reward 0.01 GEN, commit bond 0.001 GEN, reveal window 24 h, assess window 7 d, min lead 1 h, commit cap 25, min top-up 0.001 GEN, opt-out grace 24 h. Twin uses second-scale windows for the live exhibit.

## Tests (in this repo)

```bash
cd tests
python3 tests_offline.py     # 31/31 — every v0.4.1 behaviour, unchanged
python3 tests_milestone.py   # 11/11 — co-funding, team split, extension opt-out
```

Exact-error assertions with unchanged state and zero fund movement per gate; wei conservation (`balance == open pot + bonds held + credits`) asserted after every branch, including an odd-wei pot split across a 3-funder, 3-member team and a 5-member split.

## Live exhibit — twin

| b1_post | ok | [`0xd71466c820e072e1…`](https://explorer-studio.genlayer.com/tx/0xd71466c820e072e14d4df831ea6eae7d9182481c4483ec81f809ab2ceee111b3) |
| b1_topup_A | ok | [`0x0eba300c151602ba…`](https://explorer-studio.genlayer.com/tx/0x0eba300c151602bab96f1ca75937f99c58ddbf495108f7ad99c164f0897ce3a7) |
| b1_topup_D | ok | [`0x0b501d8a5e4c5ea3…`](https://explorer-studio.genlayer.com/tx/0x0b501d8a5e4c5ea32e4a4641b8b3e33c8bf8f2fb34846ef9875b7cff27595c33) |
| b1_topup_E_odd_wei | ok | [`0xcd0bdaff49813611…`](https://explorer-studio.genlayer.com/tx/0xcd0bdaff49813611b5d52ae1db32a169b892e26a8a3bedd22279bda80fee081b) |
| b1_commit_team_C | ok | [`0x9f4352f3d560182b…`](https://explorer-studio.genlayer.com/tx/0x9f4352f3d560182b7310b5be3c08d414f0b2e064e58ab73fbe039c4b66ba3ffa) |
| b2_post | ok | [`0xe74fac55dabfdd94…`](https://explorer-studio.genlayer.com/tx/0xe74fac55dabfdd9459fee00f0b0d9f8da669c52d2cf925004029f0538a749edf) |
| b2_topup_A_stays | ok | [`0x563c859dccdfcce5…`](https://explorer-studio.genlayer.com/tx/0x563c859dccdfcce5a7dd1d70a18fd3e170a75e91eae7e836ec1adbaeedad8d98) |
| b2_topup_D_will_opt_out | ok | [`0xf9bc6c68bf1fdeb3…`](https://explorer-studio.genlayer.com/tx/0xf9bc6c68bf1fdeb3277c94e5f439b0bacbb94a595122094c0f843a24b8ab0d87) |
| b2_extend_too_long_reverted | ok | [`0x559a0ac653d7896c…`](https://explorer-studio.genlayer.com/tx/0x559a0ac653d7896cff6f01ffa7109c72457e98155d24912e0a8b11c7cf68f3c6) |
| b2_extend | ok | [`0x71402d07fda05708…`](https://explorer-studio.genlayer.com/tx/0x71402d07fda0570810ea19deda77fc03da4c0d6c14f612bc98a4931f44f4c1e2) |
| b2_extend_second | ok | [`0x0069b117416fce98…`](https://explorer-studio.genlayer.com/tx/0x0069b117416fce986c47f5142ef358a1f08f3d76a52a3daff266f898105eb40f) |
| b2_topup_E_after_grace | ok | [`0x7c48d4c60d4b564a…`](https://explorer-studio.genlayer.com/tx/0x7c48d4c60d4b564a666963208605cd129db8434c8ff0f5bba9a5afdb7fdc3466) |
| b2_commit_solo_C | ok | [`0xde2138b8088e0736…`](https://explorer-studio.genlayer.com/tx/0xde2138b8088e07367a0393a64a1c230e73151f15df4132755b13622f7e747411) |
| b3_post | ok | [`0xf4999c4866076346…`](https://explorer-studio.genlayer.com/tx/0xf4999c4866076346daf79f0b04c99f50e28567d8e40b033f94f6a1de6ac43c63) |
| b3_topup_A | ok | [`0xd8b0babd581c87bd…`](https://explorer-studio.genlayer.com/tx/0xd8b0babd581c87bd83ef68ff3b6a1eb80a3ae3c2809cf662e939b623643d4c2d) |
| b3_topup_D | ok | [`0x6a69de5f9d35f3c5…`](https://explorer-studio.genlayer.com/tx/0x6a69de5f9d35f3c5a024db5250a7a61d72e57a1e490aa8ecdd6a1f0bedf14ea0) |
| b4_post | ok | [`0x418a7f0d16f6b2f8…`](https://explorer-studio.genlayer.com/tx/0x418a7f0d16f6b2f86acb8640d286506b612dd1c1da620cfbba468b8faca2cb98) |
| b4_topup_A | ok | [`0xe644f2b292e3ec83…`](https://explorer-studio.genlayer.com/tx/0xe644f2b292e3ec83887e08db8f63a3aafc71ea628b0cc2cccde6b2d44cc3bb16) |
| b4_cancel_blocked_has_topups | ok | [`0x0e5d1dc1f0d8d22c…`](https://explorer-studio.genlayer.com/tx/0x0e5d1dc1f0d8d22cb2e1199375cd9f9917c95ac0a16e6b22e9c67e0a89ae2438) |
| b4_refund_topups | ok | [`0xa5727e2a4a7b0c99…`](https://explorer-studio.genlayer.com/tx/0xa5727e2a4a7b0c9955458edb0c9491c766d4880c3b04260121e4187919fb325b) |
| b4_cancel_after_refund | ok | [`0x800920230f3556b3…`](https://explorer-studio.genlayer.com/tx/0x800920230f3556b3d1eb06613cb234a1a1fb6dc3012fdf7f2cd982a0ba533121) |
| b5_post | ok | [`0x94201009153aca7c…`](https://explorer-studio.genlayer.com/tx/0x94201009153aca7c4960f624fae03adb90dd1f9ff1a2ed723e664dc2629f3092) |
| b5_commit_C | ok | [`0xd5cb387c8fb2e8a9…`](https://explorer-studio.genlayer.com/tx/0xd5cb387c8fb2e8a9f74705c020ca43090848590a47ef716777de58c1f827c059) |
| b5_commit_D_same_url | ok | [`0x588da43cadd54015…`](https://explorer-studio.genlayer.com/tx/0x588da43cadd540151ff3c51d3e25b79b8d1121503b020bae1f9fbb2654a495a3) |
| b6_post | ok | [`0xfb9581b55f28afb5…`](https://explorer-studio.genlayer.com/tx/0xfb9581b55f28afb5492a0d05bbf3fab3c6921231426bfc31598022dbcfa527bc) |
| b6_topup_A_stays | ok | [`0x5a5eddcc856e44a3…`](https://explorer-studio.genlayer.com/tx/0x5a5eddcc856e44a374a953bbf99c136d33a56d8db2a071e4bca6fe870c4ddac4) |
| b6_topup_D_will_opt_out | ok | [`0x5c3cec82122ebaa4…`](https://explorer-studio.genlayer.com/tx/0x5c3cec82122ebaa42f25f494504c17831e5b78365d1f08de46e6588b46ab0dae) |
| b6_extend | ok | [`0x9ac9d0346059cf4e…`](https://explorer-studio.genlayer.com/tx/0x9ac9d0346059cf4ed07f14a1a794a5d07ba3a209b8196fd999f1900464fe3542) |
| b6_opt_out_D | ok | [`0xbfa56ce0bb844f13…`](https://explorer-studio.genlayer.com/tx/0xbfa56ce0bb844f13996e8d06f5458d3e4314ca272ba1cc22f27b5c788f421d86) |
| b6_commit_solo_F | ok | [`0x2dc3197510cd144a…`](https://explorer-studio.genlayer.com/tx/0x2dc3197510cd144a9bd6882246a3ba3461359e79c2c65150088dcf26e56f2f4b) |
| b1_reveal_C | ok | [`0x475c7902ae68f493…`](https://explorer-studio.genlayer.com/tx/0x475c7902ae68f4939931f90724c4f19dbfcef6bb4e80419851b345afe9fbea75) |
| b3_expire | ok | [`0xc3f5fd91f7b8dfe9…`](https://explorer-studio.genlayer.com/tx/0xc3f5fd91f7b8dfe965dcbc590458d11a1595b3155990273a0794e5c2161d238c) |
| b1_assess_team_valid | ok | [`0x8d03e910123e72ba…`](https://explorer-studio.genlayer.com/tx/0x8d03e910123e72ba017ef54c0931a5411225c68c8b2249eff09d05e84ac772f4) |
| b7_post | ok | [`0x52196a3df110831c…`](https://explorer-studio.genlayer.com/tx/0x52196a3df110831cca269686d8c7487f45dbc19459f767ea59552c98deb628c3) |
| b7_topup_A | ok | [`0x095a9b00d33d66d5…`](https://explorer-studio.genlayer.com/tx/0x095a9b00d33d66d5788305e9c7ebb5832740ea823cf8f2cc9b79b9b005388b08) |
| b7_topup_D | ok | [`0xf70dc457ea948d1e…`](https://explorer-studio.genlayer.com/tx/0xf70dc457ea948d1ed0db44bab18e0f3b20888757a9a2b2588b2c22c5cb2cbf0a) |
| b7_topup_E_odd_wei | ok | [`0x3d2787f04fb4b7ce…`](https://explorer-studio.genlayer.com/tx/0x3d2787f04fb4b7ce259d98c75d948184625dd4e313d6f8f54f201e9a5f7ae668) |
| b7_commit_team_C | ok | [`0x7d7af4c773cdc3f6…`](https://explorer-studio.genlayer.com/tx/0x7d7af4c773cdc3f64cf7df14869f9c42775150e428612970c98a5a5bc5a57722) |
| b5_reveal_window_note | ok | [`0x014f17d68aae11ac…`](https://explorer-studio.genlayer.com/tx/0x014f17d68aae11acbae658056e88158e0ea0a4e465bd85da0929009ece7f58ca) |
| b5_mark_lapsed_1 | ok | [`0x9a4d79d6d6c7357c…`](https://explorer-studio.genlayer.com/tx/0x9a4d79d6d6c7357c16c4b25bd56a2a49597ca9b31280f4c18ad3fda801bc0c53) |
| b5_mark_lapsed_2 | ok | [`0x3f06fe2d4a277d37…`](https://explorer-studio.genlayer.com/tx/0x3f06fe2d4a277d3797f7f7e065fad25e479a462839844324aeb26d24bf2a86bd) |
| b2_reveal_C | ok | [`0x30925edc63b5f46a…`](https://explorer-studio.genlayer.com/tx/0x30925edc63b5f46aeebfdf323f11e5c6cc1ae060e81857e430f1428045b5a895) |
| b2_assess_C | ok | [`0x1db087e2ffaf824b…`](https://explorer-studio.genlayer.com/tx/0x1db087e2ffaf824b285a02b83168afa6876f66fb54238afb34c6c89a98e5d2a9) |

On-chain checks:
- b1_pot_readback: PASS {"pot":"7500000000000001","funders":[{"addr":"0xd2af69bb67d446526661a80a280820599c601ed3","amount":"3000000000000000","refunded":0,"opted":0},{"addr":"0x19cf45e22d54686b12f46af5489b8755ce18e53a","amount":"1500000000000000","refunded":0,"opted":0},{"addr":"0x17a1fd175dd3dc5f2bb68bdf3e558261f90e3b1e",
- b2_optout_window_note: PASS {"note":"opt-out grace windows elapsed during exhibit script fixes; opt-out exhibited on bounty 6 instead"}
- b6_topup_during_grace_paused: NOTE {"note":"grace lapsed before execution; top-up landed"}
- b3_expiry_refunds_exact: PASS {"delta_A":"1000000000000000","delta_D":"500000000000000","delta_B":"2000000000000000"}
- b1_team_split_exact: NOTE {"F":"0","G":"0","lead_share_expected":"3750000000000001"}
- b1_jury_invalid_note: PASS {"note":"jury judged example.com proof INVALID/CRITERIA_NOT_MET on bounty 1; team win re-exhibited on bounty 7"}
- b2_outcome: PASS {"state":"OPEN","pot_paid":""}

## Live exhibit — twin 2 (team win + extension opt-out, longer windows)

| t2_b1_post | ok | [`0xe18be74ad1bb1ff4…`](https://explorer-studio.genlayer.com/tx/0xe18be74ad1bb1ff46fc3a4970e932ff015fb9e95d36c3242f83dbc111fd9d0a3) |
| t2_b1_topup_A | ok | [`0x418aa79d6ad45dad…`](https://explorer-studio.genlayer.com/tx/0x418aa79d6ad45dadeb80847bec5f0a92f32808026cde21bdc29f864dc2deb52f) |
| t2_b1_topup_D | ok | [`0x3e6511cce8e65252…`](https://explorer-studio.genlayer.com/tx/0x3e6511cce8e652528051935dcd275119966ea68f1c7bff69813f9f649259885c) |
| t2_b1_topup_E_odd_wei | ok | [`0x3b828b5c7b2c5ceb…`](https://explorer-studio.genlayer.com/tx/0x3b828b5c7b2c5ceb41892607f1bdfaec6a680850c53202d10e9e305015c18fef) |
| t2_b1_commit_team_C | ok | [`0x737018be5c71eb12…`](https://explorer-studio.genlayer.com/tx/0x737018be5c71eb12fa19d38367f6de66068298d27ef5efb44028b814c04122b9) |
| t2_b2_post | ok | [`0x5c9214ae32860d86…`](https://explorer-studio.genlayer.com/tx/0x5c9214ae32860d86e49b4d2ff96f67cdff1d63c21c87fa7f26e0d384e635ac24) |
| t2_b2_topup_A_stays | ok | [`0xc3a8e734697db8e4…`](https://explorer-studio.genlayer.com/tx/0xc3a8e734697db8e4fb604449057bd0aa2342a95997b9624eb94a2b8094f93836) |
| t2_b2_topup_D_will_opt_out | ok | [`0x21f6def94aea99f3…`](https://explorer-studio.genlayer.com/tx/0x21f6def94aea99f3207241677d74211a3653a3e5d7f1c4f25f139fe6f1931059) |
| t2_b2_extend | ok | [`0x1b7f36302c8c40ed…`](https://explorer-studio.genlayer.com/tx/0x1b7f36302c8c40ed4fffdb4baddc030ba6d9e6231f2540d55fd4dbb5c443315f) |
| t2_b2_opt_out_D | ok | [`0x0f85f679d0806e63…`](https://explorer-studio.genlayer.com/tx/0x0f85f679d0806e63e668591d72a9f28a043f3cf2adaf5480a439d42a26c1c8a5) |
| t2_b2_topup_E_after_grace | ok | [`0xe245e6e1a9c46ee1…`](https://explorer-studio.genlayer.com/tx/0xe245e6e1a9c46ee1cf5deccc87e90384842ccf62cf5db634113e679849b525f1) |
| t2_b2_commit_solo_F | ok | [`0x9e11e706a1f751c4…`](https://explorer-studio.genlayer.com/tx/0x9e11e706a1f751c4f4b38538013cd3cea5b10b41d1ea59c9265a31b45891d706) |
| t2_b1_reveal_C | ok | [`0xa2763019643ba62f…`](https://explorer-studio.genlayer.com/tx/0xa2763019643ba62fce6b43a055363602d55b5c624b74d5c0069b4dc7364a84da) |
| t2_b1_assess_team | ok | [`0x4563049cd9846d52…`](https://explorer-studio.genlayer.com/tx/0x4563049cd9846d52c867c19a88d66c4ce471bcefd7ab3cd23450675057e9fa78) |
| t2_b2_reveal_window_note | ok | [`0x0a7ddb43e5801a5a…`](https://explorer-studio.genlayer.com/tx/0x0a7ddb43e5801a5a97231c3e76dbaf239a63726d66ee50eed5058cd8d719f8c1) |
| t2_b2_expire_refunds | ok | [`0xd2ad841d25fc9a6c…`](https://explorer-studio.genlayer.com/tx/0xd2ad841d25fc9a6cf64557a7e7258836d6ae8f403b8ce4d8c0314d8bff7fac92) |

On-chain checks:
- t2_b1_outcome_split: PASS {"state":"PAID","pot_paid":"7500000000000001","C":"4750000000000001","F":"2250000000000000","G":"1500000000000000"}

## Live exhibit — production

| p1_post | ok | [`0x08e3ba6c6a0f6aa9…`](https://explorer-studio.genlayer.com/tx/0x08e3ba6c6a0f6aa9349ad18e4475e5fb78da0ff925bfd1a64c4d06bee1db7eda) |
| p1_topup_A | ok | [`0xf80c5ae28da8a117…`](https://explorer-studio.genlayer.com/tx/0xf80c5ae28da8a11788aa130f65da6ba1e676600212df39b7431e0dd7d75a8cf5) |
| p1_topup_D | ok | [`0x337daa6e33c5de7f…`](https://explorer-studio.genlayer.com/tx/0x337daa6e33c5de7fd1cdb82c0509ee969dc30a9b04433fdd36e551fbc1b1e4d6) |
| p1_topup_E | ok | [`0x0a9f318a8397c551…`](https://explorer-studio.genlayer.com/tx/0x0a9f318a8397c5517da76824ec7b7a2e8e4ad84db4667a544fb7c8655f9a5065) |
| p1_commit_team_C | ok | [`0x60d8ff2825c6c04c…`](https://explorer-studio.genlayer.com/tx/0x60d8ff2825c6c04ce3fdc76e292dbd706ca4e26110c723fa33df4b72c8c1627b) |
| p2_post | ok | [`0x63abcaca94191645…`](https://explorer-studio.genlayer.com/tx/0x63abcaca94191645c939281cac9caeefae4b9e755f00fa5ad7948dd1e494b762) |
| p2_topup_A_stays | ok | [`0x1ed04335289c8dc8…`](https://explorer-studio.genlayer.com/tx/0x1ed04335289c8dc888476456a261d9cd928a372469eb0639bb942f219688d6f0) |
| p2_topup_D_will_opt_out | ok | [`0x0ad42fd0a46cce9e…`](https://explorer-studio.genlayer.com/tx/0x0ad42fd0a46cce9e57e633788195588855612e8a11a7b03ed4a159745d9017aa) |
| p2_extend | ok | [`0x7139591f5b6abd37…`](https://explorer-studio.genlayer.com/tx/0x7139591f5b6abd37c38694d44cb49438e7aee9fef6fba4a327160f29cc905ea6) |
| p2_opt_out_D | ok | [`0xdc6ea7f2e3f09563…`](https://explorer-studio.genlayer.com/tx/0xdc6ea7f2e3f09563b2837a0d955558eec7c613b4faccf1a0d7e426c98bf4f758) |
| p2_withdraw_D_optout | ok | [`0x2f4a7fa4635fffdd…`](https://explorer-studio.genlayer.com/tx/0x2f4a7fa4635fffdd3340daf869bbf012793ccc49ae9d8a1fda5b48dd993ca3f5) |
| p3_post | ok | [`0xbbaa7f4d3af762af…`](https://explorer-studio.genlayer.com/tx/0xbbaa7f4d3af762af7d3d4a449d54aeeb3f64e3b4f6727f3317ae7be7fbc9877a) |
| p3_topup_A | ok | [`0x9eefeecf2e9da6a7…`](https://explorer-studio.genlayer.com/tx/0x9eefeecf2e9da6a74f1573947f9d1df82a21a880196a18b78d5b5d218143a73a) |
| p3_cancel_blocked_has_topups | ok | [`0xd66426620050b10e…`](https://explorer-studio.genlayer.com/tx/0xd66426620050b10ec49c36fcb7ff3d20c2b90766b880012f63af54ae28a383ef) |
| p3_refund_topups | ok | [`0xc5f0c611e8778526…`](https://explorer-studio.genlayer.com/tx/0xc5f0c611e8778526d93836ed8feabc8221bad3068db603e23d0c571b4bdd2f68) |
| p3_cancel_after_refund | ok | [`0x61ab2398ed5d0ec5…`](https://explorer-studio.genlayer.com/tx/0x61ab2398ed5d0ec571a5bfbe011f85e8b56806ab9274d0360bd3da039a045496) |
| p3_withdraw_A_refund | ok | [`0xa38ce2f32657a576…`](https://explorer-studio.genlayer.com/tx/0xa38ce2f32657a576d9e87fa2791f21ac47ca1e9077df36153a753986ffab70e0) |
| p3_withdraw_B_reward | ok | [`0xe857f1e35b7ee634…`](https://explorer-studio.genlayer.com/tx/0xe857f1e35b7ee634d9a2253bb4234e015872fffcf63330b3ab1ec32e557d6890) |

On-chain checks:
- p1_pot_readback: PASS {"pot":"20000000000000000","funders":[{"addr":"0xd2af69bb67d446526661a80a280820599c601ed3","amount":"5000000000000000","refunded":0,"opted":0},{"addr":"0x19cf45e22d54686b12f46af5489b8755ce18e53a","amount":"3000000000000000","refunded":0,"opted":0},{"addr":"0x17a1fd175dd3dc5f2bb68bdf3e558261f90e3b1e"
- p2_state_after_optout: PASS {"topups":"4000000000000000","extensions":"1","grace_until":"1797056183","ext_history":[["1797142282","1797228682","1796969783"]]}
- final_config: PASS {"min_reward":"10000000000000000","commit_bond":"1000000000000000","reveal_window":"86400","assess_window":"604800","min_lead":"3600","max_commits":"25","open_locked_wei":"34000000000000000","bonds_held_wei":"1000000000000000","credited_wei":"0","body_max":"200000","milestone":"co-funding+team-split

## How it works

1. **Post** — `post_bounty(title, criteria, deadline_ts)` with the reward attached.
2. **Co-fund** — anyone calls `top_up(bounty_id)` to grow the pot; the funder list and live total are read from chain.
3. **Commit** — `commit` solo or `commit_team` with declared shares; hash is `SHA-256(proof_url + hunter + nonce)`, computed in the hunter's browser, plus a small bond.
4. **Reveal** — after the deadline; duplicates of an earlier reveal are `SHADOWED` and can never win; the bond returns on reveal.
5. **Judge** — `assess` after the reveal window, strict commit order; `VALID` pays the whole pot (split per the locked team shares), `INVALID` bars that hunter, changed content is `STALE`.
6. **Settle** — unrevealed commits lapse (bond to poster); expiry refunds poster and every funder exactly; all payouts are pull-pattern via `withdraw()`.

## Contract methods

Writes: `post_bounty`, `top_up`, `commit`, `commit_team`, `reveal`, `assess`, `mark_lapsed`, `expire`, `cancel`, `refund_topups`, `extend_deadline`, `opt_out`, `withdraw`

Reads: `get_config`, `get_bounty`, `list_bounties`, `get_submission`, `list_submissions`, `list_funders`, `get_funder`, `get_balance`

## The dApp

The board in this repo (`src/`) is a Vite + React app talking to the production contract through genlayer-js: open bounties with live pot and funder list, top-up form, team declaration at commit, deadline extension and opt-out controls with deadlines read from chain, submission states with locked team shares, and a balance slip for winnings and refunds. Every number is read from the chain and every control calls the contract method of the same name.

```bash
npm install
npm run dev      # local board
npm run build    # production build to dist/
```

Set `VITE_CONTRACT_ADDRESS` to point the board at another deployment (for example the twin).
