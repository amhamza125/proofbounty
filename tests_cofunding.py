"""Co-funding milestone suite for ProofBounty v0.5.0 (stubbed GenVM).

Run: python3 tests_cofunding.py
Lock point under test: contribution withdrawal only while OPEN, before
deadline AND before first commit; co_fund only while OPEN and before
deadline (pool may grow after commits, never shrink). Exact-error
negatives assert unchanged state + zero movement via harness.expect_err;
conservation asserted to the wei after every branch.
"""
import sys, json, calendar
sys.path.insert(0, ".")
import harness
from harness import (fresh, call, expect_err, conserve, commit_hash,
                     P, H1, H2, H3, H4, OUT, BOND, MIN_REWARD)

T0 = calendar.timegm((2026, 12, 11, 0, 0, 0))
DL = T0 + 1000
REVEAL_END = DL + 100
ASSESS_DL = REVEAL_END + 200
PASS, FAIL = [], []

def check(name, fn):
    try:
        fn(); PASS.append(name); print("PASS", name)
    except Exception as e:
        FAIL.append((name, repr(e))); print("FAIL", name, "->", repr(e))

TITLE = "Build a landing page"
CRIT = "The page loads over HTTPS and shows the product name."
URL1 = "https://proof.example.com/work/1"
PAGE1 = b"<html><body><h1>Product</h1><p>Landing page.</p></body></html>"
F1, F2 = H3, H4  # co-funders

def bounty(c, bid): return json.loads(c.get_bounty(bid))
def bal(c, a): return int(c.get_balance(a))
def contrib(c, bid, a): return int(c.get_contribution(bid, a))
def post(c, reward=5000): return int(call(c, P, c.post_bounty, TITLE, CRIT, DL, value=reward))
def cofund(c, who, bid, amt): return call(c, who, c.co_fund, bid, value=amt)

def cf01_pool_grows_and_records():
    harness.set_time(T0); c = fresh(); bid = post(c)
    assert contrib(c, bid, P) == 5000 and bounty(c, bid)["pool"] == "5000"
    cofund(c, F1, bid, 3000); cofund(c, F2, bid, 2000); cofund(c, F1, bid, 500)
    cofund(c, P, bid, 1000)  # poster may top up own bounty too
    b = bounty(c, bid)
    assert b["pool"] == "11500" and b["reward"] == "11500" and b["nfunders"] == "3"
    assert contrib(c, bid, P) == 6000 and contrib(c, bid, F1) == 3500 and contrib(c, bid, F2) == 2000
    assert sum(contrib(c, bid, a) for a in (P, F1, F2)) == 11500
    fl = json.loads(c.list_funders(bid))
    assert {x["funder"]: int(x["amount"]) for x in fl} == {P: 6000, F1: 3500, F2: 2000}
    assert int(c.openw) == 11500; conserve(c)

def cf02_winner_takes_full_pool():
    harness.set_time(T0); c = fresh(); bid = post(c)
    cofund(c, F1, bid, 3000); cofund(c, F2, bid, 2000)
    sid = int(call(c, H1, c.commit, bid, commit_hash(URL1, H1, "n1"), value=BOND))
    cofund(c, OUT, bid, 700)  # pool may still GROW after first commit, before deadline
    assert bounty(c, bid)["pool"] == "10700"; conserve(c)
    harness.set_time(DL + 1); harness.WEB[URL1] = PAGE1
    call(c, H1, c.reveal, bid, URL1, "n1")
    harness.set_time(REVEAL_END + 1)
    harness.PROMPT_FN = lambda p, i: {"verdict": "VALID", "reason_code": "CRITERIA_MET"}
    r = call(c, OUT, c.assess, bid, sid)
    assert "PAID" in r
    assert bal(c, H1) == BOND + 10700  # bond back + FULL co-funded pool
    assert bal(c, P) == 0 and bal(c, F1) == 0 and bal(c, F2) == 0
    assert int(c.openw) == 0; conserve(c)
    # terminal replay guards
    expect_err(c, F1, c.co_fund, bid, value=1000, code="BAD_STATE")
    expect_err(c, F1, c.withdraw_contribution, bid, 1000, code="BAD_STATE")
    expect_err(c, OUT, c.expire, bid, code="BAD_STATE")
    conserve(c)

def cf03_expiry_refunds_every_funder_exactly():
    harness.set_time(T0); c = fresh(); bid = post(c)
    cofund(c, F1, bid, 3333); cofund(c, F2, bid, 2222)
    call(c, H1, c.commit, bid, commit_hash(URL1, H1, "n1"), value=BOND)  # never reveals
    harness.set_time(ASSESS_DL + 1)
    call(c, OUT, c.mark_lapsed, bid, 1)  # bond -> poster (existing rule)
    r = call(c, OUT, c.expire, bid)
    assert "EXPIRED" in r
    assert bal(c, P) == 5000 + BOND and bal(c, F1) == 3333 and bal(c, F2) == 2222
    assert bal(c, P) + bal(c, F1) + bal(c, F2) == 10555 + BOND
    assert int(c.openw) == 0 and int(c.bondw) == 0; conserve(c)
    expect_err(c, OUT, c.expire, bid, code="BAD_STATE")  # no double refund
    conserve(c)

def cf04_cancel_refunds_every_funder():
    harness.set_time(T0); c = fresh(); bid = post(c)
    cofund(c, F1, bid, 4000)
    expect_err(c, F1, c.cancel, bid, code="NOT_POSTER")  # co-funder cannot cancel
    r = call(c, P, c.cancel, bid)
    assert "CANCELLED" in r and bal(c, P) == 5000 and bal(c, F1) == 4000
    assert int(c.openw) == 0; conserve(c)

def cf05_withdraw_before_lock_partial_and_full():
    harness.set_time(T0); c = fresh(); bid = post(c)
    cofund(c, F1, bid, 3000); cofund(c, F2, bid, 2000)
    r = call(c, F1, c.withdraw_contribution, bid, 1200)
    assert "CONTRIBUTION_WITHDRAWN" in r
    assert contrib(c, bid, F1) == 1800 and bounty(c, bid)["pool"] == "8800"
    assert bal(c, F1) == 1200; conserve(c)
    call(c, F2, c.withdraw_contribution, bid, 2000)  # full exit pre-lock
    assert contrib(c, bid, F2) == 0 and bounty(c, bid)["nfunders"] == "2"
    assert bounty(c, bid)["pool"] == "6800" and bal(c, F2) == 2000; conserve(c)
    # re-join after full exit works and does not duplicate the funder row
    cofund(c, F2, bid, 900)
    assert contrib(c, bid, F2) == 900 and len(json.loads(c.list_funders(bid))) == 3
    assert bounty(c, bid)["pool"] == "7700"; conserve(c)

def cf06_withdraw_locked_after_first_commit():
    harness.set_time(T0); c = fresh(); bid = post(c)
    cofund(c, F1, bid, 3000)
    call(c, H1, c.commit, bid, commit_hash(URL1, H1, "n1"), value=BOND)
    assert bounty(c, bid)["funding_locked"] == "1"
    expect_err(c, F1, c.withdraw_contribution, bid, 3000, code="FUNDING_LOCKED")
    expect_err(c, P, c.withdraw_contribution, bid, 1000, code="FUNDING_LOCKED")
    conserve(c)

def cf07_withdraw_locked_at_deadline_and_cofund_closed():
    harness.set_time(T0); c = fresh(); bid = post(c)
    cofund(c, F1, bid, 3000)
    harness.set_time(DL)  # deadline reached, zero commits
    expect_err(c, F1, c.withdraw_contribution, bid, 1000, code="FUNDING_LOCKED")
    expect_err(c, F2, c.co_fund, bid, value=1000, code="FUNDING_CLOSED")
    harness.set_time(DL + 50)
    expect_err(c, F2, c.co_fund, bid, value=1000, code="FUNDING_CLOSED")
    conserve(c)

def cf08_creator_cannot_drain_cofunders():
    harness.set_time(T0); c = fresh(); bid = post(c)
    cofund(c, F1, bid, 3000)
    # poster trying to withdraw more than own 5000 (i.e. into F1's share)
    expect_err(c, P, c.withdraw_contribution, bid, 5001, code="INSUFFICIENT_CONTRIBUTION")
    expect_err(c, OUT, c.withdraw_contribution, bid, 100, code="INSUFFICIENT_CONTRIBUTION")
    expect_err(c, F1, c.withdraw_contribution, bid, 0, code="BAD_AMOUNT")
    expect_err(c, F1, c.withdraw_contribution, bid, -5, code="BAD_AMOUNT")
    conserve(c)

def cf09_pool_floor_min_reward():
    harness.set_time(T0); c = fresh(); bid = post(c, reward=MIN_REWARD)
    cofund(c, F1, bid, 600)
    # pool 1600; poster withdrawing 601 of own 1000 would leave 999 < MIN_REWARD
    expect_err(c, P, c.withdraw_contribution, bid, 601, code="POOL_BELOW_MIN")
    call(c, F1, c.withdraw_contribution, bid, 600)
    assert bounty(c, bid)["pool"] == str(MIN_REWARD); conserve(c)
    # sole poster cannot withdraw below min either (cancel is that path)
    expect_err(c, P, c.withdraw_contribution, bid, 1, code="POOL_BELOW_MIN")
    conserve(c)

def cf10_cofund_gates():
    harness.set_time(T0); c = fresh(); bid = post(c)
    expect_err(c, F1, c.co_fund, bid, value=BOND - 1, code="CO_FUND_TOO_SMALL")
    expect_err(c, F1, c.co_fund, bid, value=0, code="CO_FUND_TOO_SMALL")
    expect_err(c, F1, c.co_fund, 999, value=1000, code="BOUNTY_NOT_FOUND")
    expect_err(c, F1, c.withdraw_contribution, 999, 100, code="BOUNTY_NOT_FOUND")
    # value sent to withdraw_contribution is rejected
    expect_err(c, P, c.withdraw_contribution, bid, 100, value=5, code="BAD_AMOUNT")
    cofund(c, F1, bid, BOND)  # exactly the floor works
    assert contrib(c, bid, F1) == BOND; conserve(c)

def cf11_funder_cap():
    harness.set_time(T0); c = fresh(); bid = post(c)
    for i in range(49):  # poster + 49 = 50 = MAX_FUNDERS
        cofund(c, "0x" + format(i + 16, "040x"), bid, BOND)
    assert bounty(c, bid)["nfunders"] == "50"
    expect_err(c, OUT, c.co_fund, bid, value=BOND, code="FUNDER_CAP")
    cofund(c, P, bid, BOND)  # existing funder may still top up at cap
    conserve(c)

def cf12_invalid_proof_then_expiry_refunds():
    harness.set_time(T0); c = fresh(); bid = post(c)
    cofund(c, F1, bid, 3000)
    sid = int(call(c, H1, c.commit, bid, commit_hash(URL1, H1, "n1"), value=BOND))
    harness.set_time(DL + 1); harness.WEB[URL1] = PAGE1
    call(c, H1, c.reveal, bid, URL1, "n1")
    harness.set_time(REVEAL_END + 1)
    harness.PROMPT_FN = lambda p, i: {"verdict": "INVALID", "reason_code": "CRITERIA_NOT_MET"}
    r = call(c, OUT, c.assess, bid, sid)
    assert "INVALID" in r and bounty(c, bid)["state"] == "OPEN"
    assert bounty(c, bid)["pool"] == "8000"; conserve(c)  # pool untouched by INVALID
    harness.set_time(ASSESS_DL + 1)
    call(c, OUT, c.expire, bid)
    assert bal(c, P) == 5000 and bal(c, F1) == 3000 and bal(c, H1) == BOND
    conserve(c)

def cf13_views_and_config():
    harness.set_time(T0); c = fresh(); bid = post(c)
    cfg = json.loads(c.get_config())
    assert cfg["co_funding"] == "1" and cfg["min_co_fund"] == str(BOND)
    assert cfg["max_funders"] == "50"
    assert contrib(c, bid, OUT) == 0
    lst = json.loads(c.list_bounties("OPEN", 0, 50))
    assert lst[0]["pool"] == "5000" and lst[0]["nfunders"] == "1"
    conserve(c)

for name, fn in sorted([(k, v) for k, v in globals().items()
                        if k.startswith("cf") and callable(v)]):
    check(name, fn)
print(f"\n{len(PASS)}/{len(PASS) + len(FAIL)} passed")
if FAIL:
    for n, e in FAIL: print("FAILED:", n, e)
    sys.exit(1)
