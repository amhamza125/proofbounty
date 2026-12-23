"""Offline suite for ProofBounty v0.5.0 milestone features.

Run: python3 tests_milestone.py   (old suite: python3 tests_offline.py)

Covers co-funding (top_up ledger, cap, irrevocability, expiry refunds,
cancel blocked by top-ups + refund-first), team split (hash-bound at
commit, bps guards, poster/funder self-dealing both directions, exact
odd-wei split), and deadline extension (max 2, <= original duration,
zero-commit rule, funder opt-out grace, grace pause), with exact-error
+ unchanged-state + zero-movement assertions via harness.expect_err and
wei conservation after every branch.
"""
import sys, os, json, calendar
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import harness
from harness import (fresh, call, expect_err, conserve, commit_hash,
                     P, H1, H2, H3, H4, OUT, BOND)

T0 = calendar.timegm((2026, 12, 11, 0, 0, 0))
DL = T0 + 1000
TITLE = "Build a landing page"
CRIT = "The page loads over HTTPS and shows the product name."
URL1 = "https://proof.example.com/work/1"
PAGE1 = b"<html><body><h1>Product</h1></body></html>"
F1 = "0x" + "f" * 40
F2 = "0x" + "e" * 40
F3 = "0x" + "d" * 40
PASS, FAIL = [], []

def check(name, fn):
    try:
        fn(); PASS.append(name); print("PASS", name)
    except Exception as e:
        FAIL.append((name, repr(e))); print("FAIL", name, "->", repr(e))

def bounty(c, bid): return json.loads(c.get_bounty(bid))
def sub(c, bid, sid): return json.loads(c.get_submission(bid, sid))
def bal(c, a): return int(c.get_balance(a))
def funders(c, bid): return json.loads(c.list_funders(bid))
def post(c, sender=P, reward=5000, deadline=DL):
    return int(call(c, sender, c.post_bounty, TITLE, CRIT, deadline, value=reward))
def topup(c, who, bid, amt): return call(c, who, c.top_up, bid, value=amt)
def commit(c, hunter, bid, url=URL1, nonce="n1"):
    return int(call(c, hunter, c.commit, bid, commit_hash(url, hunter, nonce), value=BOND))
def commit_team(c, hunter, bid, team, url=URL1, nonce="n1"):
    return int(call(c, hunter, c.commit_team, bid,
                    commit_hash(url, hunter, nonce), json.dumps(team), value=BOND))
def win(c, bid, sid, hunter, url=URL1, nonce="n1", deadline=DL):
    harness.WEB[url] = PAGE1
    harness.PROMPT_FN = lambda p, i: {"verdict": "VALID", "reason_code": "CRITERIA_MET"}
    harness.set_time(deadline)
    call(c, hunter, c.reveal, bid, url, nonce)
    harness.set_time(deadline + 101)
    return call(c, OUT, c.assess, bid, sid)

def ms01_cofunded_team_win_odd_wei():
    harness.set_time(T0); c = fresh()
    bid = post(c, reward=5001)
    topup(c, F1, bid, 3000); topup(c, F2, bid, 2003); topup(c, F3, bid, 1000)
    topup(c, F1, bid, 17)  # repeat aggregates, no new slot
    b = bounty(c, bid)
    assert b["pot"] == "11021" and b["topups"] == "6020" and b["nfunders"] == "3", b
    fl = {f["addr"]: f["amount"] for f in funders(c, bid)}
    assert fl == {F1: "3017", F2: "2003", F3: "1000"}, fl
    team = [[H1, 5000], [H2, 3000], [H3, 2000]]
    sid = commit_team(c, H1, bid, team)
    s = sub(c, bid, sid)
    assert s["team"] == team and len(s["team_hash"]) == 64, s
    r = win(c, bid, sid, H1)
    assert "PAID" in r, r
    # pot 11021: H2 floor(3306.3)=3306, H3 floor(2204.2)=2204, lead rest
    assert bal(c, H2) == 3306 and bal(c, H3) == 2204, (bal(c, H2), bal(c, H3))
    assert bal(c, H1) == BOND + (11021 - 3306 - 2204)
    assert bal(c, H1) - BOND + bal(c, H2) + bal(c, H3) == 11021
    assert bounty(c, bid)["pot_paid"] == "11021"
    conserve(c)
    for who in (H1, H2, H3):
        call(c, who, c.withdraw)
    assert int(c.balance) == 0
    conserve(c)

def ms02_topup_guards():
    harness.set_time(T0); c = fresh()
    bid = post(c)
    expect_err(c, F1, c.top_up, bid, code="TOPUP_TOO_SMALL", value=9)
    expect_err(c, F1, c.top_up, 99, code="BOUNTY_NOT_FOUND", value=100)
    topup(c, P, bid, 500)  # poster topping own bounty allowed
    assert bounty(c, bid)["nfunders"] == "1"
    harness.set_time(DL)
    expect_err(c, F1, c.top_up, bid, code="DEADLINE_PASSED", value=100)
    harness.set_time(DL + 301)  # past assess deadline
    call(c, OUT, c.expire, bid)
    expect_err(c, F1, c.top_up, bid, code="BAD_STATE", value=100)
    assert bal(c, P) == 5000 + 500  # reward + own top-up refunded
    conserve(c)

def ms03_funder_cap_25():
    harness.set_time(T0); c = fresh()
    bid = post(c)
    for i in range(25):
        topup(c, "0x%040x" % (0x1000 + i), bid, 10)
    assert bounty(c, bid)["nfunders"] == "25"
    expect_err(c, F1, c.top_up, bid, code="FUNDER_CAP", value=10)
    topup(c, "0x%040x" % 0x1000, bid, 10)  # existing funder still aggregates
    assert bounty(c, bid)["topups"] == "260"
    conserve(c)

def ms04_expiry_refunds_exact_and_double_refund():
    harness.set_time(T0); c = fresh()
    bid = post(c, reward=4000)
    topup(c, F1, bid, 1111); topup(c, F2, bid, 2222); topup(c, F3, bid, 333)
    harness.set_time(DL + 301)
    call(c, OUT, c.expire, bid)
    assert bounty(c, bid)["state"] == "EXPIRED"
    assert bal(c, P) == 4000 and bal(c, F1) == 1111
    assert bal(c, F2) == 2222 and bal(c, F3) == 333
    fl = funders(c, bid)
    assert all(f["amount"] == "0" and f["refunded"] == 1 for f in fl), fl
    expect_err(c, OUT, c.expire, bid, code="BAD_STATE")  # no double refund
    conserve(c)

def ms05_cancel_blocked_by_topups_refund_first():
    harness.set_time(T0); c = fresh()
    bid = post(c, reward=4000)
    topup(c, F1, bid, 1500); topup(c, F2, bid, 500)
    expect_err(c, P, c.cancel, bid, code="HAS_TOPUPS")
    expect_err(c, F1, c.refund_topups, bid, code="NOT_POSTER")
    r = call(c, P, c.refund_topups, bid)
    assert "TOPUPS_REFUNDED" in r and bal(c, F1) == 1500 and bal(c, F2) == 500
    assert bal(c, P) == 0  # poster never pockets top-ups
    expect_err(c, P, c.refund_topups, bid, code="NO_TOPUPS")
    call(c, P, c.cancel, bid)
    assert bal(c, P) == 4000 and bounty(c, bid)["state"] == "CANCELLED"
    conserve(c)

def ms06_team_guards():
    harness.set_time(T0); c = fresh()
    bid = post(c)
    topup(c, F1, bid, 1000)
    h = commit_hash(URL1, H1, "n1")
    expect_err(c, H1, c.commit_team, bid, h, json.dumps([[H1, 9999]]),
               code="TEAM_SHARES_SUM", value=BOND)
    expect_err(c, H1, c.commit_team, bid, h, json.dumps([[H1, 10000], [H2, 0]]),
               code="BAD_TEAM_SHARE", value=BOND)
    expect_err(c, H1, c.commit_team, bid, h, json.dumps([[H1, 5000], [H1, 5000]]),
               code="DUPLICATE_TEAM_MEMBER", value=BOND)
    expect_err(c, H1, c.commit_team, bid, h, json.dumps([[H1, 5000], [P, 5000]]),
               code="POSTER_TEAM_MEMBER", value=BOND)
    expect_err(c, H1, c.commit_team, bid, h, json.dumps([[H1, 5000], [F1, 5000]]),
               code="FUNDER_TEAM_MEMBER", value=BOND)
    expect_err(c, H1, c.commit_team, bid, h, json.dumps([[H2, 5000], [H1, 5000]]),
               code="LEAD_NOT_COMMITTER", value=BOND)
    big = [[H1, 2000], [H2, 2000], [H3, 2000], [H4, 2000],
           ["0x" + "5" * 40, 1000], ["0x" + "6" * 40, 1000]]
    expect_err(c, H1, c.commit_team, bid, h, json.dumps(big),
               code="BAD_TEAM", value=BOND)
    expect_err(c, H1, c.commit_team, bid, h, "not json",
               code="BAD_TEAM", value=BOND)
    # active funder cannot commit solo either
    expect_err(c, F1, c.commit, bid, commit_hash(URL1, F1, "x"),
               code="FUNDER_COMMIT", value=BOND)
    sid = commit_team(c, H1, bid, [[H1, 6000], [H2, 4000]])
    assert sid == 1
    # declared team member cannot top up afterwards (other direction)
    expect_err(c, H2, c.top_up, bid, code="TEAM_MEMBER_TOPUP", value=100)
    expect_err(c, H1, c.top_up, bid, code="TEAM_MEMBER_TOPUP", value=100)
    topup(c, F2, bid, 100)  # unrelated funder still can
    conserve(c)

def ms07_extension_optout_flow():
    harness.set_time(T0); c = fresh()  # grace config 30s
    bid = post(c, reward=4000)         # orig duration 1000
    topup(c, F1, bid, 1000); topup(c, F2, bid, 2000)
    expect_err(c, F1, c.extend_deadline, bid, DL + 500, code="NOT_POSTER")
    expect_err(c, P, c.extend_deadline, bid, DL + 1001, code="EXTENSION_TOO_LONG")
    expect_err(c, P, c.extend_deadline, bid, DL, code="BAD_EXTENSION")
    r = call(c, P, c.extend_deadline, bid, DL + 500)
    assert "EXTENDED" in r
    b = bounty(c, bid)
    assert b["deadline"] == str(DL + 500) and b["extensions"] == "1"
    assert b["grace_until"] == str(T0 + 30) and len(b["ext_history"]) == 1
    # grace pause: no commits, no top-ups
    expect_err(c, H1, c.commit, bid, commit_hash(URL1, H1, "n1"),
               code="GRACE_PAUSED", value=BOND)
    expect_err(c, F3, c.top_up, bid, code="GRACE_PAUSED", value=100)
    expect_err(c, P, c.opt_out, bid, code="POSTER_OPT_OUT")
    expect_err(c, F3, c.opt_out, bid, code="NOT_FUNDER")
    call(c, F1, c.opt_out, bid)
    assert bal(c, F1) == 1000 and bounty(c, bid)["topups"] == "2000"
    expect_err(c, F1, c.opt_out, bid, code="NOT_FUNDER")  # double opt-out
    harness.set_time(T0 + 31)  # grace over
    expect_err(c, F2, c.opt_out, bid, code="GRACE_CLOSED")
    topup(c, F3, bid, 700)     # new top-up knowing new deadline
    sid = commit(c, H1, bid)   # solo win under extended deadline
    r = win(c, bid, sid, H1, deadline=DL + 500)
    assert "PAID" in r and bal(c, H1) == BOND + 4000 + 2000 + 700
    conserve(c)

def ms08_extension_limits():
    harness.set_time(T0); c = fresh()
    bid = post(c)
    call(c, P, c.extend_deadline, bid, DL + 100)
    harness.set_time(T0 + 31)
    call(c, P, c.extend_deadline, bid, DL + 200)
    harness.set_time(T0 + 62)
    expect_err(c, P, c.extend_deadline, bid, DL + 300, code="EXTENSION_LIMIT")
    # extension with commits blocked
    bid2 = post(c, deadline=T0 + 2000)
    commit(c, H1, bid2)
    expect_err(c, P, c.extend_deadline, bid2, T0 + 2500, code="HAS_COMMITS")
    # extension after deadline blocked
    bid3 = post(c, deadline=T0 + 2000)
    harness.set_time(T0 + 2000)
    expect_err(c, P, c.extend_deadline, bid3, T0 + 2400, code="DEADLINE_PASSED")
    conserve(c)

def ms09_solo_old_behaviour_unchanged():
    harness.set_time(T0); c = fresh()
    bid = post(c, reward=5000)
    sid = commit(c, H1, bid)
    assert sub(c, bid, sid)["team"] == [[H1, 10000]]
    r = win(c, bid, sid, H1)
    assert "PAID" in r and bal(c, H1) == BOND + 5000
    conserve(c)

def ms10_five_member_split_conservation():
    harness.set_time(T0); c = fresh()
    bid = post(c, reward=9999)
    topup(c, F1, bid, 1 + 10); topup(c, F2, bid, 13)
    pot = 9999 + 24
    team = [[H1, 3333], [H2, 2222], [H3, 2222], [H4, 1111], [OUT, 1112]]
    sid = commit_team(c, H1, bid, team)
    win(c, bid, sid, H1)
    got = sum(bal(c, m[0]) for m in team) - BOND
    assert got == pot, (got, pot)
    for m in team[1:]:
        assert bal(c, m[0]) == pot * m[1] // 10000
    conserve(c)

def ms11_config_views():
    harness.set_time(T0); c = fresh()
    cfg = json.loads(c.get_config())
    assert cfg["min_topup"] == "10" and cfg["grace_secs"] == "30"
    assert cfg["max_funders"] == "25" and cfg["max_team"] == "5"
    assert cfg["max_extensions"] == "2" and "co-funding" in cfg["milestone"]
    bid = post(c)
    assert json.loads(c.get_funder(bid, F1))["amount"] == "0"
    topup(c, F1, bid, 123)
    assert json.loads(c.get_funder(bid, F1.upper()))["amount"] == "123"

for name, fn in sorted(list(globals().items())):
    if name.startswith("ms") and callable(fn):
        check(name, fn)
print(f"\n{len(PASS)}/{len(PASS)+len(FAIL)} passed")
if FAIL:
    for n, e in FAIL: print("FAIL", n, e)
    sys.exit(1)
