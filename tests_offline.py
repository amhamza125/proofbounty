"""Offline negative suite for ProofBounty v1 (stubbed GenVM).

Run: python3 tests_offline.py

Covers every negative test in SPEC v2 (frozen 2026-11-23) plus the
positive controls: poster commits to own bounty; wrong bond amount;
reveal with wrong nonce; failed reveal leaves the submission COMMITTED
and retryable; mark_lapsed before the reveal window ends; mark_lapsed
on a REVEALED submission; bond paid to poster exactly once on lapse;
bond returned on reveal (incl. SHADOWED reveals); assess a COMMITTED
submission; assess after assess_deadline; assess a SHADOWED reveal;
double assess; assess after PAID; cancel with commits present; expire
before assess_deadline; commit beyond the cap; INVALID-barred hunter
re-commits; hash-changed proof -> STALE not VALID (jury never called);
conservation after win / expiry / cancel / lapse - asserted to the wei
after every branch via the contract's own accounted total.

v0.4.0 (steward response): the phase gates change WHEN the happy path may
run - reveals only at t >= deadline, assessments only at t > reveal_end -
so every test below reveals after the deadline and assesses after the
reveal window. New tests pb26-pb29 prove the four regressions: reveal
before the deadline (COMMITS_OPEN), assess during the reveal window
(REVEALS_OPEN), the reverse same-URL reveal order (assess-time SHADOWED),
and assessment blocked by an unresolved earlier commit
(EARLIER_COMMIT_UNRESOLVED). Three v1 tests changed shape because the
phases make their old sequence impossible, not because the behaviour is
wrong: pb12 (a reveal after PAID can no longer happen - assessment, the
only path to PAID, requires the reveal window closed), pb16 (a barred
hunter's re-commit now meets DEADLINE_PASSED first - the bar itself is
asserted on the stored hunter state), pb17 (a STALE hunter cannot
re-commit to the same bounty after assessment - commits are closed - so
the re-commit half runs on a second bounty).

v0.4.1 (Gemini review of the v2 diff): assessment is strict FIFO over
every earlier submission, and duplicate detection compares the canonical
URL and the content hash. New tests pb30 (a later commit cannot be
assessed first even with a distinct URL) and pb31 (URL aliasing and
verbatim mirroring are both caught by hash or canonical URL, at reveal
and at assess time); pb28 gains an explicit wei-conservation assertion
for the assess-time SHADOWED marking, and pb17 asserts the STALE bond
position exactly.
"""
import sys, json, calendar
sys.path.insert(0, "/home/hatch/workspace/week-nov23/builds/proofbounty")
import harness
from harness import (fresh, call, expect_err, conserve, commit_hash, UserError,
                     P, H1, H2, H3, H4, OUT, BOND, MIN_REWARD)

T0 = calendar.timegm((2026, 11, 23, 0, 0, 0))
DL = T0 + 1000                 # bounty deadline
REVEAL_END = DL + 100        # + reveal window (100)
ASSESS_DL = REVEAL_END + 200   # + assess window (200)
PASS = []
FAIL = []

def check(name, fn):
    try:
        fn()
        PASS.append(name)
        print("PASS", name)
    except Exception as e:
        FAIL.append((name, repr(e)))
        print("FAIL", name, "->", repr(e))

TITLE = "Build a landing page"
CRIT = "The page loads over HTTPS, shows the product name, and has a working signup form."
URL1 = "https://proof.example.com/work/1"
URL2 = "https://proof.example.com/work/2"
URL3 = "https://proof.example.com/work/3"
PAGE1 = b"<html><body><h1>Product</h1><p>Landing page with signup form.</p></body></html>"
PAGE2 = b"<html><body><h1>Other work</h1><p>Second proof page.</p></body></html>"
PAGE3 = b"<html><body><h1>Third</h1><p>Third proof page.</p></body></html>"

def stub(verdict, reason):
    def fn(prompt, images):
        return {"verdict": verdict, "reason_code": reason}
    return fn

def raw_stub(obj):
    def fn(prompt, images):
        return obj
    return fn

def bounty(c, bid):
    return json.loads(c.get_bounty(bid))

def sub(c, bid, sid):
    return json.loads(c.get_submission(bid, sid))

def bal(c, addr):
    return int(c.get_balance(addr))

def post(c, sender=P, reward=5000, deadline=DL, title=TITLE, crit=CRIT):
    return int(call(c, sender, c.post_bounty, title, crit, deadline, value=reward))

def do_commit(c, hunter, bid, url, nonce="n1"):
    return int(call(c, hunter, c.commit, bid, commit_hash(url, hunter, nonce), value=BOND))

def do_reveal(c, hunter, bid, url, nonce="n1"):
    return call(c, hunter, c.reveal, bid, url, nonce)

# ------------------------------------------------------------ happy path
def pb01_happy_path_win():
    harness.set_time(T0)
    c = fresh()
    bid = post(c)
    assert bid == 1
    b = bounty(c, bid)
    assert b["state"] == "OPEN" and b["poster"] == P and b["reward"] == "5000"
    assert b["reveal_end"] == str(REVEAL_END) and b["assess_deadline"] == str(ASSESS_DL)
    conserve(c)
    sid = do_commit(c, H1, bid, URL1)
    assert sid == 1 and sub(c, bid, sid)["state"] == "COMMITTED"
    assert int(c.bondw) == BOND
    conserve(c)
    harness.set_time(DL + 1)                       # inside the reveal window
    harness.WEB[URL1] = PAGE1
    r = do_reveal(c, H1, bid, URL1)
    assert "REVEALED" in r, r
    assert sub(c, bid, sid)["state"] == "REVEALED"
    assert bal(c, H1) == BOND                      # bond credited back
    assert int(c.bondw) == 0
    conserve(c)
    harness.set_time(REVEAL_END + 1)               # assessment opens only after the reveal window
    harness.PROMPT_FN = stub("VALID", "CRITERIA_MET")
    r = call(c, OUT, c.assess, bid, sid)           # anyone may assess
    assert "PAID" in r, r
    b = bounty(c, bid)
    assert b["state"] == "PAID" and b["winner"] == H1 and b["win_sub"] == "1"
    assert sub(c, bid, sid)["state"] == "VALID"
    assert "meets the acceptance criteria" in sub(c, bid, sid)["reason_text"]
    assert bal(c, H1) == BOND + 5000               # bond back + full reward
    conserve(c)
    r = call(c, H1, c.withdraw)
    assert "WITHDRAWN" in r
    assert harness.TRANSFERS == [(H1, BOND + 5000)]
    assert bal(c, H1) == 0 and int(c.balance) == 0
    conserve(c)
    expect_err(c, P, c.withdraw, code="NOTHING_TO_WITHDRAW")

# ------------------------------------------------- poster commits own
def pb02_poster_commits_own_bounty():
    harness.set_time(T0)
    c = fresh()
    bid = post(c)
    expect_err(c, P, c.commit, bid, commit_hash(URL1, P, "n1"),
               code="POSTER_COMMIT", value=BOND)
    assert bounty(c, bid)["nsubs"] == "0"
    conserve(c)

# ------------------------------------------------------- wrong bond
def pb03_commit_wrong_bond_amount():
    harness.set_time(T0)
    c = fresh()
    bid = post(c)
    h = commit_hash(URL1, H1, "n1")
    expect_err(c, H1, c.commit, bid, h, code="BAD_BOND", value=BOND - 1)
    expect_err(c, H1, c.commit, bid, h, code="BAD_BOND", value=BOND + 1)
    expect_err(c, H1, c.commit, bid, h, code="BAD_BOND", value=0)
    sid = do_commit(c, H1, bid, URL1)              # exact bond succeeds
    assert sid == 1
    conserve(c)

# ------------------------------------------- commit hash / live gates
def pb04_commit_gates():
    harness.set_time(T0)
    c = fresh()
    bid = post(c)
    expect_err(c, H1, c.commit, 999, commit_hash(URL1, H1, "n1"),
               code="BOUNTY_NOT_FOUND", value=BOND)
    expect_err(c, H1, c.commit, bid, "not-a-hash", code="BAD_COMMIT_HASH", value=BOND)
    expect_err(c, H1, c.commit, bid, "ab" * 10, code="BAD_COMMIT_HASH", value=BOND)
    sid = do_commit(c, H1, bid, URL1)
    # one live submission per hunter per bounty
    expect_err(c, H1, c.commit, bid, commit_hash(URL2, H1, "n2"),
               code="LIVE_SUBMISSION_EXISTS", value=BOND)
    # uppercase hash input is normalized and accepted for another hunter
    sid2 = int(call(c, H2, c.commit, bid, commit_hash(URL2, H2, "n1").upper(), value=BOND))
    assert sid2 == 2
    harness.set_time(DL)                           # commits close at the deadline
    expect_err(c, H3, c.commit, bid, commit_hash(URL3, H3, "n1"),
               code="DEADLINE_PASSED", value=BOND)
    conserve(c)

# ------------------------------------------------------ reveal gates
def pb05_reveal_mismatch_and_stranger():
    harness.set_time(T0)
    c = fresh()
    bid = post(c)
    do_commit(c, H1, bid, URL1, nonce="secret")
    harness.WEB[URL1] = PAGE1
    harness.set_time(DL + 1)                       # reveals open only after the deadline
    expect_err(c, H1, c.reveal, bid, URL1, "wrong-nonce", code="COMMIT_MISMATCH")
    expect_err(c, H1, c.reveal, bid, URL2, "secret", code="COMMIT_MISMATCH")
    expect_err(c, H2, c.reveal, bid, URL1, "secret", code="SUBMISSION_NOT_FOUND")
    assert sub(c, bid, 1)["state"] == "COMMITTED"  # nothing moved
    r = do_reveal(c, H1, bid, URL1, nonce="secret")
    assert "REVEALED" in r
    expect_err(c, H1, c.reveal, bid, URL1, "secret", code="BAD_STATE")  # twice
    conserve(c)

# --------------------------------- failed reveal stays COMMITTED, retryable
def pb06_failed_reveal_retryable():
    harness.set_time(T0)
    c = fresh()
    bid = post(c)
    do_commit(c, H1, bid, URL1)
    harness.set_time(DL + 1)                       # reveals open only after the deadline
    expect_err(c, H1, c.reveal, bid, URL1, "n1", code="FETCH_FAILED")   # unreachable
    harness.WEB[URL1] = (404, b"not found")
    expect_err(c, H1, c.reveal, bid, URL1, "n1", code="FETCH_FAILED")   # non-200
    harness.WEB[URL1] = b"x" * 200001
    expect_err(c, H1, c.reveal, bid, URL1, "n1", code="FETCH_FAILED")   # over the cap
    assert sub(c, bid, 1)["state"] == "COMMITTED"
    assert int(c.bondw) == BOND and bal(c, H1) == 0                      # bond still held
    harness.WEB[URL1] = PAGE1
    r = do_reveal(c, H1, bid, URL1)
    assert "REVEALED" in r and bal(c, H1) == BOND
    conserve(c)

# ------------------------------------------------- reveal URL rules
def pb07_reveal_bad_url_and_window():
    harness.set_time(T0)
    c = fresh()
    bid = post(c)
    bad = "http://proof.example.com/work/1"
    do_commit(c, H1, bid, bad)                       # commit does not fetch or judge the URL
    do_commit(c, H2, bid, URL2)                      # commits close at the deadline
    harness.set_time(DL + 1)                         # reveals open only after the deadline
    expect_err(c, H1, c.reveal, bid, bad, "n1", code="BAD_URL")
    assert sub(c, bid, 1)["state"] == "COMMITTED"
    harness.WEB[URL2] = PAGE2
    harness.set_time(REVEAL_END + 1)                 # window closed
    expect_err(c, H2, c.reveal, bid, URL2, "n1", code="REVEAL_WINDOW_CLOSED")
    assert sub(c, bid, 2)["state"] == "COMMITTED"
    conserve(c)

# ------------------------------------------------------------ lapse
def pb08_mark_lapsed_timing_and_bond_to_poster():
    harness.set_time(T0)
    c = fresh()
    bid = post(c)
    do_commit(c, H1, bid, URL1)
    do_commit(c, H2, bid, URL2)
    harness.WEB[URL2] = PAGE2
    harness.set_time(DL + 1)                         # reveals open only after the deadline
    do_reveal(c, H2, bid, URL2)
    expect_err(c, OUT, c.mark_lapsed, bid, 1, code="TOO_EARLY")        # window open
    expect_err(c, OUT, c.mark_lapsed, bid, 2, code="BAD_STATE")        # REVEALED
    harness.set_time(REVEAL_END + 1)
    r = call(c, OUT, c.mark_lapsed, bid, 1)                            # anyone may call
    assert "LAPSED" in r, r
    assert sub(c, bid, 1)["state"] == "LAPSED"
    assert bal(c, P) == BOND                                           # bond to poster
    assert int(c.bondw) == 0
    conserve(c)
    expect_err(c, OUT, c.mark_lapsed, bid, 1, code="BAD_STATE")       # exactly once
    assert bal(c, P) == BOND
    r = call(c, P, c.withdraw)
    assert harness.TRANSFERS == [(P, BOND)]
    conserve(c)

# ---------------------------------------------------------- SHADOWED
def pb09_shadowed_copy_attempt():
    harness.set_time(T0)
    c = fresh()
    bid = post(c)
    do_commit(c, H1, bid, URL1, nonce="a")           # earlier commit
    do_commit(c, H2, bid, URL1, nonce="b")           # copier, later commit
    harness.WEB[URL1] = PAGE1
    harness.set_time(DL + 1)                         # reveals open only after the deadline
    r = do_reveal(c, H1, bid, URL1, nonce="a")
    assert "REVEALED" in r and bal(c, H1) == BOND
    r = do_reveal(c, H2, bid, URL1, nonce="b")
    assert "SHADOWED" in r, r
    assert sub(c, bid, 2)["state"] == "SHADOWED"
    assert bal(c, H2) == BOND                        # honest reveal: bond back
    assert int(c.bondw) == 0
    conserve(c)
    harness.set_time(REVEAL_END + 1)                 # assessment opens only after the reveal window
    harness.PROMPT_FN = stub("VALID", "CRITERIA_MET")
    expect_err(c, OUT, c.assess, bid, 2, code="BAD_STATE")   # can never be assessed
    r = call(c, OUT, c.assess, bid, 1)               # the earliest reveal still wins
    assert "PAID" in r and bal(c, H1) == BOND + 5000
    conserve(c)

# ---------------------------------------------------- assess gating
def pb10_assess_gates():
    harness.set_time(T0)
    c = fresh()
    bid = post(c)
    do_commit(c, H1, bid, URL1)
    expect_err(c, OUT, c.assess, bid, 1, code="BAD_STATE")   # still COMMITTED
    harness.WEB[URL1] = PAGE1
    harness.set_time(DL + 1)                         # reveals open only after the deadline
    do_reveal(c, H1, bid, URL1)
    harness.set_time(ASSESS_DL + 1)                          # window closed
    expect_err(c, OUT, c.assess, bid, 1, code="ASSESS_WINDOW_CLOSED")
    r = call(c, OUT, c.expire, bid)                          # exit still exists
    assert "EXPIRED" in r and bal(c, P) == 5000
    conserve(c)

# ------------------------------------------- double assess / after PAID
def pb11_double_assess_and_assess_after_paid():
    harness.set_time(T0)
    c = fresh()
    bid = post(c)
    do_commit(c, H1, bid, URL1)
    do_commit(c, H2, bid, URL2)
    harness.WEB[URL1] = PAGE1
    harness.WEB[URL2] = PAGE2
    harness.set_time(DL + 1)                         # reveals open only after the deadline
    do_reveal(c, H1, bid, URL1)
    do_reveal(c, H2, bid, URL2)
    harness.set_time(REVEAL_END + 1)                 # assessment opens only after the reveal window
    harness.PROMPT_FN = stub("INVALID", "CRITERIA_NOT_MET")
    r = call(c, OUT, c.assess, bid, 1)
    assert "INVALID" in r
    expect_err(c, OUT, c.assess, bid, 1, code="BAD_STATE")   # double assess
    harness.PROMPT_FN = stub("VALID", "CRITERIA_MET")
    r = call(c, OUT, c.assess, bid, 2)
    assert "PAID" in r and bounty(c, bid)["state"] == "PAID"
    do_commit_paid = None
    expect_err(c, OUT, c.assess, bid, 2, code="BAD_STATE")   # assess after PAID
    conserve(c)

# ------------------ reveal after PAID is closed once the window shuts
# v2: assessment - the only path to PAID - requires the reveal window to
# have closed, so a hunter who has not revealed by then can no longer
# reveal at all. The bond exit that remains is mark_lapsed (to the
# poster, as in v1).
def pb12_reveal_after_paid_blocked_by_closed_window():
    harness.set_time(T0)
    c = fresh()
    bid = post(c)
    do_commit(c, H1, bid, URL1)
    do_commit(c, H2, bid, URL2)
    do_commit(c, H3, bid, URL3)
    harness.WEB[URL1] = PAGE1
    harness.WEB[URL2] = PAGE2
    harness.set_time(DL + 1)                         # reveals open only after the deadline
    do_reveal(c, H1, bid, URL1)
    do_reveal(c, H2, bid, URL2)
    assert bal(c, H2) == BOND                        # bond back on reveal
    harness.set_time(REVEAL_END + 1)                 # assessment opens only after the reveal window
    harness.PROMPT_FN = stub("VALID", "CRITERIA_MET")
    call(c, OUT, c.assess, bid, 1)
    assert bounty(c, bid)["state"] == "PAID"
    harness.WEB[URL3] = PAGE3
    expect_err(c, H3, c.reveal, bid, URL3, "n1", code="REVEAL_WINDOW_CLOSED")
    assert sub(c, bid, 3)["state"] == "COMMITTED"    # nothing moved
    assert int(c.bondw) == BOND                      # H3's bond still held
    r = call(c, OUT, c.mark_lapsed, bid, 3)          # the remaining exit
    assert "LAPSED" in r and bal(c, P) == BOND       # bond to the poster
    expect_err(c, OUT, c.assess, bid, 2, code="BAD_STATE")
    conserve(c)

# ------------------------------------------------------------- cancel
def pb13_cancel_paths():
    harness.set_time(T0)
    c = fresh()
    bid = post(c)
    expect_err(c, OUT, c.cancel, bid, code="NOT_POSTER")
    do_commit(c, H1, bid, URL1)
    expect_err(c, P, c.cancel, bid, code="HAS_COMMITS")
    bid2 = post(c)
    r = call(c, P, c.cancel, bid2)
    assert "CANCELLED" in r and bounty(c, bid2)["state"] == "CANCELLED"
    assert bal(c, P) == 5000                         # full refund credited
    conserve(c)
    expect_err(c, H2, c.commit, bid2, commit_hash(URL2, H2, "n1"),
               code="BAD_STATE", value=BOND)         # cancelled bounty is closed
    r = call(c, P, c.withdraw)
    assert harness.TRANSFERS == [(P, 5000)]
    conserve(c)

# ------------------------------------------------------------- expire
def pb14_expire_paths():
    harness.set_time(T0)
    c = fresh()
    bid = post(c)
    do_commit(c, H1, bid, URL1)
    expect_err(c, OUT, c.expire, bid, code="TOO_EARLY")
    harness.set_time(ASSESS_DL + 1)
    r = call(c, OUT, c.expire, bid)                  # anyone may call
    assert "EXPIRED" in r and bounty(c, bid)["state"] == "EXPIRED"
    assert bal(c, P) == 5000                         # full reward refunded
    assert int(c.bondw) == BOND                      # unrevealed bond still held
    conserve(c)
    expect_err(c, OUT, c.expire, bid, code="BAD_STATE")
    r = call(c, OUT, c.mark_lapsed, bid, 1)          # bond exit still exists
    assert "LAPSED" in r and bal(c, P) == 5000 + BOND
    r = call(c, P, c.withdraw)
    assert harness.TRANSFERS == [(P, 5000 + BOND)]
    assert int(c.balance) == 0
    conserve(c)

# --------------------------------------------------------------- cap
def pb15_commit_cap():
    harness.set_time(T0)
    c = fresh(max_commits=3)
    bid = post(c)
    do_commit(c, H1, bid, URL1)
    do_commit(c, H2, bid, URL2)
    do_commit(c, H3, bid, URL3)
    expect_err(c, H4, c.commit, bid, commit_hash(URL1, H4, "n1"),
               code="COMMIT_CAP", value=BOND)
    assert bounty(c, bid)["nsubs"] == "3"
    assert int(c.bondw) == 3 * BOND
    conserve(c)

# ------------------------------------------------ INVALID bar + re-commit
# v2: assessment happens only after the reveal window, so commits are
# already closed when the bar is set - a re-commit meets DEADLINE_PASSED
# before the bar check can fire. The bar itself is asserted on the stored
# hunter state instead, and the other hunter's earlier commit is
# untouched by it.
def pb16_invalid_bars_recommit():
    harness.set_time(T0)
    c = fresh()
    bid = post(c)
    do_commit(c, H1, bid, URL1)
    sid = do_commit(c, H2, bid, URL2)                # other hunter, committed in time
    assert sid == 2
    harness.WEB[URL1] = PAGE1
    harness.set_time(DL + 1)                         # reveals open only after the deadline
    do_reveal(c, H1, bid, URL1)
    harness.set_time(REVEAL_END + 1)                 # assessment opens only after the reveal window
    harness.PROMPT_FN = stub("INVALID", "PROOF_UNRELATED")
    r = call(c, OUT, c.assess, bid, 1)
    assert "INVALID" in r and "PROOF_UNRELATED" in r
    assert sub(c, bid, 1)["reason_code"] == "PROOF_UNRELATED"
    hs = json.loads(c.hstate[f"{bid}:{H1}"])
    assert hs["barred"] == 1 and hs["live"] == "0"      # the bar is recorded
    # commits are closed by now, so the re-commit meets that gate first
    expect_err(c, H1, c.commit, bid, commit_hash(URL2, H1, "n2"),
               code="DEADLINE_PASSED", value=BOND)
    assert sub(c, bid, 2)["state"] == "COMMITTED"        # H2 unaffected
    conserve(c)

# --------------------------------------------------------------- STALE
# v2 second half: a STALE hunter cannot re-commit to the SAME bounty
# after assessment - commits closed at the deadline - so the fresh
# commit runs on a second bounty, proving STALE bars the hunter nowhere.
def pb17_stale_not_valid_and_bars_nothing():
    harness.set_time(T0)
    c = fresh()
    bid = post(c)
    do_commit(c, H1, bid, URL1)
    harness.WEB[URL1] = PAGE1
    harness.set_time(DL + 1)                         # reveals open only after the deadline
    do_reveal(c, H1, bid, URL1)
    harness.WEB[URL1] = PAGE1.replace(b"signup form", b"CHANGED form")
    harness.set_time(REVEAL_END + 1)                 # assessment opens only after the reveal window
    harness.PROMPT_FN = stub("VALID", "CRITERIA_MET")   # jury would pass it
    r = call(c, OUT, c.assess, bid, 1)
    assert "STALE" in r, r
    assert harness.PROMPT_CALLS["n"] == 0               # jury never called
    assert sub(c, bid, 1)["state"] == "STALE"
    # STALE refunds nothing extra: the bond already came back at reveal,
    # and the verdict moves no funds - the hunter keeps exactly the bond.
    assert bal(c, H1) == BOND and int(c.bondw) == 0
    assert bounty(c, bid)["state"] == "OPEN"            # bounty survives
    hs = json.loads(c.hstate[f"{bid}:{H1}"])
    assert hs["barred"] == 0 and hs["live"] == "0"      # STALE bars nothing
    now2 = harness.now_unix()
    bid2 = post(c, deadline=now2 + 1000)                # second bounty, fresh window
    sid = do_commit(c, H1, bid2, URL2)                  # same hunter, fresh commit
    assert sid == 1
    harness.WEB[URL2] = PAGE2
    harness.set_time(now2 + 1001)
    do_reveal(c, H1, bid2, URL2)
    harness.set_time(now2 + 1101)
    harness.PROMPT_FN = stub("VALID", "CRITERIA_MET")
    r = call(c, OUT, c.assess, bid2, 1)
    assert "PAID" in r and bal(c, H1) == 2 * BOND + 5000
    conserve(c)

# ------------------------------------------------- assess fetch failure
def pb18_assess_fetch_failure_retryable():
    harness.set_time(T0)
    c = fresh()
    bid = post(c)
    do_commit(c, H1, bid, URL1)
    harness.WEB[URL1] = PAGE1
    harness.set_time(DL + 1)                         # reveals open only after the deadline
    do_reveal(c, H1, bid, URL1)
    del harness.WEB[URL1]                               # page down at assess time
    harness.set_time(REVEAL_END + 1)                 # assessment opens only after the reveal window
    harness.PROMPT_FN = stub("VALID", "CRITERIA_MET")
    expect_err(c, OUT, c.assess, bid, 1, code="FETCH_FAILED")
    assert sub(c, bid, 1)["state"] == "REVEALED"        # never settles on no evidence
    harness.WEB[URL1] = PAGE1
    r = call(c, OUT, c.assess, bid, 1)
    assert "PAID" in r
    conserve(c)

# --------------------------------------------------- jury schema strict
def pb19_jury_schema_strictness():
    harness.set_time(T0)
    c = fresh()
    bid = post(c)
    do_commit(c, H1, bid, URL1)
    harness.WEB[URL1] = PAGE1
    harness.set_time(DL + 1)                         # reveals open only after the deadline
    do_reveal(c, H1, bid, URL1)
    harness.set_time(REVEAL_END + 1)                 # assessment opens only after the reveal window
    for raw in ({"verdict": "VALID", "reason_code": "CRITERIA_NOT_MET"},   # bad pair
                {"verdict": "VALID", "reason_code": "PROOF_UNRELATED"},    # bad pair
                {"verdict": "INVALID", "reason_code": "CRITERIA_MET"},     # bad pair
                {"verdict": "VALID", "reason_code": "CRITERIA_MET", "x": 1},
                {"verdict": "VALID"},
                {"verdict": "MAYBE", "reason_code": "CRITERIA_MET"}):
        harness.PROMPT_FN = raw_stub(raw)
        expect_err(c, OUT, c.assess, bid, 1, code="JURY_MALFORMED")
    assert sub(c, bid, 1)["state"] == "REVEALED"
    harness.PROMPT_FN = raw_stub('```json\n{"verdict":"VALID","reason_code":"CRITERIA_MET"}\n```')
    r = call(c, OUT, c.assess, bid, 1)                  # fences normalize
    assert "PAID" in r
    conserve(c)

# ------------------------------------------- prompt truncation at 6000
def pb20_prompt_truncation_rule():
    harness.set_time(T0)
    c = fresh()
    bid = post(c)
    big = b"y" * 7000
    harness.WEB[URL1] = big
    do_commit(c, H1, bid, URL1)
    harness.set_time(DL + 1)                         # reveals open only after the deadline
    do_reveal(c, H1, bid, URL1)
    captured = []
    def cap(prompt, images):
        captured.append(prompt)
        return {"verdict": "VALID", "reason_code": "CRITERIA_MET"}
    harness.PROMPT_FN = cap
    harness.set_time(REVEAL_END + 1)                 # assessment opens only after the reveal window
    call(c, OUT, c.assess, bid, 1)
    prompt = captured[0]
    assert "y" * 6000 in prompt and "y" * 6001 not in prompt   # exactly 6000 chars
    assert prompt.count("§BEGIN_DATA§") == 3                   # title, criteria, proof
    conserve(c)

# ------------------------------------------------------- post gates
def pb21_post_bounty_gates():
    harness.set_time(T0)
    c = fresh()
    expect_err(c, P, c.post_bounty, "", CRIT, DL, code="BAD_TITLE", value=5000)
    expect_err(c, P, c.post_bounty, "   ", CRIT, DL, code="BAD_TITLE", value=5000)
    expect_err(c, P, c.post_bounty, "x" * 121, CRIT, DL, code="BAD_TITLE", value=5000)
    expect_err(c, P, c.post_bounty, TITLE, "", DL, code="BAD_CRITERIA", value=5000)
    expect_err(c, P, c.post_bounty, TITLE, "y" * 501, DL, code="BAD_CRITERIA", value=5000)
    expect_err(c, P, c.post_bounty, TITLE, CRIT, DL, code="REWARD_TOO_SMALL", value=MIN_REWARD - 1)
    expect_err(c, P, c.post_bounty, TITLE, CRIT, T0 + 49, code="DEADLINE_TOO_SOON", value=5000)
    bid = int(call(c, P, c.post_bounty, "x" * 120, "y" * 500, T0 + 50, value=MIN_REWARD))
    assert bid == 1                                      # boundary values accepted
    assert int(c.openw) == MIN_REWARD
    conserve(c)

# ------------------------------------------------- value / withdraw gates
def pb22_value_and_withdraw_gates():
    harness.set_time(T0)
    c = fresh()
    bid = post(c)
    do_commit(c, H1, bid, URL1)
    harness.WEB[URL1] = PAGE1
    expect_err(c, H1, c.reveal, bid, URL1, "n1", code="BAD_AMOUNT", value=5)
    harness.set_time(DL + 1)                         # reveals open only after the deadline
    do_reveal(c, H1, bid, URL1)
    expect_err(c, OUT, c.assess, bid, 1, code="BAD_AMOUNT", value=5)
    expect_err(c, OUT, c.mark_lapsed, bid, 1, code="BAD_AMOUNT", value=5)
    expect_err(c, OUT, c.expire, bid, code="BAD_AMOUNT", value=5)
    expect_err(c, P, c.cancel, bid, code="BAD_AMOUNT", value=5)
    expect_err(c, OUT, c.withdraw, code="NOTHING_TO_WITHDRAW")
    expect_err(c, H1, c.withdraw, code="BAD_AMOUNT", value=5)   # bond credit exists
    r = call(c, H1, c.withdraw)                                 # bond credit only
    assert harness.TRANSFERS == [(H1, BOND)]
    expect_err(c, H1, c.withdraw, code="NOTHING_TO_WITHDRAW")   # exactly once
    conserve(c)

# ------------------------------------- undetermined outcomes change nothing
def pb23_undetermined_outcome_changes_nothing():
    harness.set_time(T0)
    c = fresh()
    bid = post(c)
    do_commit(c, H1, bid, URL1)
    harness.WEB[URL1] = PAGE1
    def boom(fn):
        raise RuntimeError("NO_CONSENSUS")
    harness.EQ_FN = boom
    harness.set_time(DL + 1)                         # reveals open only after the deadline
    try:
        call(c, H1, c.reveal, bid, URL1, "n1")
        raise AssertionError("reveal should have propagated the failure")
    except RuntimeError as e:
        assert "NO_CONSENSUS" in str(e)
    harness.EQ_FN = None
    assert sub(c, bid, 1)["state"] == "COMMITTED" and int(c.bondw) == BOND
    do_reveal(c, H1, bid, URL1)
    harness.PROMPT_FN = stub("VALID", "CRITERIA_MET")
    harness.EQ_FN = boom
    harness.set_time(REVEAL_END + 1)                 # assessment opens only after the reveal window
    try:
        call(c, OUT, c.assess, bid, 1)
        raise AssertionError("assess should have propagated the failure")
    except RuntimeError as e:
        assert "NO_CONSENSUS" in str(e)
    harness.EQ_FN = None
    assert sub(c, bid, 1)["state"] == "REVEALED" and bounty(c, bid)["state"] == "OPEN"
    r = call(c, OUT, c.assess, bid, 1)
    assert "PAID" in r
    conserve(c)

# ------------------------------------------------------------ views
def pb24_views_and_pagination():
    harness.set_time(T0)
    c = fresh()
    b1 = post(c)
    b2 = post(c, sender=H1, reward=7000)
    do_commit(c, H2, b1, URL1)
    do_commit(c, H3, b1, URL2)
    all_open = json.loads(c.list_bounties("OPEN", 0, 10))
    assert [x["poster"] for x in all_open] == [P, H1]
    page = json.loads(c.list_bounties("", 1, 1))
    assert len(page) == 1 and page[0]["poster"] == H1
    assert json.loads(c.list_bounties("PAID", 0, 10)) == []
    subs = json.loads(c.list_submissions(b1))
    assert [s["hunter"] for s in subs] == [H2, H3]
    assert [s["state"] for s in subs] == ["COMMITTED", "COMMITTED"]
    assert bal(c, OUT) == 0
    cfg = json.loads(c.get_config())
    assert cfg["commit_bond"] == str(BOND) and cfg["max_commits"] == "25"
    assert cfg["open_locked_wei"] == "12000" and cfg["bonds_held_wei"] == str(2 * BOND)
    try:
        c.get_bounty(999)
        raise AssertionError("get_bounty(999) did not raise")
    except UserError as e:
        assert str(e) == "BOUNTY_NOT_FOUND"
    try:
        c.get_submission(b1, 99)
        raise AssertionError("get_submission(99) did not raise")
    except UserError as e:
        assert str(e) == "SUBMISSION_NOT_FOUND"
    conserve(c)

# ------------------------------------------------------------ config
def pb25_constructor_config():
    harness.set_time(T0)
    for bad in ((0, 100, 100, 100, 50, 25), (1000, 0, 100, 100, 50, 25),
                (1000, 100, 0, 100, 50, 25), (1000, 100, 100, 100, 50, 0)):
        try:
            fresh(min_reward=bad[0], bond=bad[1], reveal_win=bad[2],
                  assess_win=bad[3], min_lead=bad[4], max_commits=bad[5])
            raise AssertionError("constructor accepted " + str(bad))
        except UserError as e:
            assert str(e) == "BAD_CONFIG"
    c = fresh()
    cfg = json.loads(c.get_config())
    assert cfg["min_reward"] == str(MIN_REWARD) and cfg["reveal_window"] == "100"
    assert cfg["assess_window"] == "200" and cfg["min_lead"] == "50"
    conserve(c)

# ------------------------------------------- v0.4.0 phase boundaries
def pb26_reveal_before_deadline_rejected():
    harness.set_time(T0)
    c = fresh()
    bid = post(c)
    do_commit(c, H1, bid, URL1)
    harness.WEB[URL1] = PAGE1
    expect_err(c, H1, c.reveal, bid, URL1, "n1", code="COMMITS_OPEN")
    assert sub(c, bid, 1)["state"] == "COMMITTED"    # nothing moved
    assert int(c.bondw) == BOND and bal(c, H1) == 0
    harness.set_time(DL - 1)                         # one second early still fails
    expect_err(c, H1, c.reveal, bid, URL1, "n1", code="COMMITS_OPEN")
    harness.set_time(DL)                             # at the deadline reveals open
    r = do_reveal(c, H1, bid, URL1)
    assert "REVEALED" in r and bal(c, H1) == BOND
    conserve(c)

def pb27_assess_during_reveal_window_rejected():
    harness.set_time(T0)
    c = fresh()
    bid = post(c)
    do_commit(c, H1, bid, URL1)
    harness.WEB[URL1] = PAGE1
    harness.set_time(DL + 1)
    do_reveal(c, H1, bid, URL1)
    harness.PROMPT_FN = stub("VALID", "CRITERIA_MET")
    expect_err(c, OUT, c.assess, bid, 1, code="REVEALS_OPEN")   # still in the window
    assert sub(c, bid, 1)["state"] == "REVEALED"
    assert bounty(c, bid)["state"] == "OPEN"          # bounty stays open
    assert harness.PROMPT_CALLS["n"] == 0             # jury never called
    harness.set_time(REVEAL_END)                     # at the boundary still closed
    expect_err(c, OUT, c.assess, bid, 1, code="REVEALS_OPEN")
    harness.set_time(REVEAL_END + 1)                 # one second past it opens
    r = call(c, OUT, c.assess, bid, 1)
    assert "PAID" in r and bal(c, H1) == BOND + 5000
    conserve(c)

# --------------------------------------- reverse same-URL reveal order
# The steward's case: the LATER commit reveals FIRST and must not win.
# Eligibility is decided at assess time by earliest commit.
def pb28_reverse_order_same_url():
    harness.set_time(T0)
    c = fresh()
    bid = post(c)
    do_commit(c, H1, bid, URL1, nonce="a")           # earlier commit
    do_commit(c, H2, bid, URL1, nonce="b")           # copier, later commit
    harness.WEB[URL1] = PAGE1
    harness.set_time(DL + 1)
    r = do_reveal(c, H2, bid, URL1, nonce="b")       # later commit reveals FIRST
    assert "REVEALED" in r and bal(c, H2) == BOND
    r = do_reveal(c, H1, bid, URL1, nonce="a")       # earlier commit reveals second
    assert "REVEALED" in r and bal(c, H1) == BOND    # reveal-time hint cannot see the win yet
    harness.set_time(REVEAL_END + 1)
    harness.PROMPT_FN = stub("VALID", "CRITERIA_MET")
    calls_before = harness.PROMPT_CALLS["n"]
    r = call(c, OUT, c.assess, bid, 2)               # the later reveal cannot win
    assert "SHADOWED" in r, r
    assert sub(c, bid, 2)["state"] == "SHADOWED"     # marked, and it sticks
    assert bounty(c, bid)["state"] == "OPEN"
    assert harness.PROMPT_CALLS["n"] == calls_before  # jury never called for it
    # The SHADOWED assessment moves no bond: both bonds came back at
    # reveal, and the marking credits nothing to anyone - the wei must
    # reconcile exactly (a "merely zeroed" bond would break conservation).
    assert bal(c, H2) == BOND and int(c.bondw) == 0 and int(c.credw) == 2 * BOND
    hs2 = json.loads(c.hstate[f"{bid}:{H2}"])
    assert hs2["live"] == "0"
    r = call(c, OUT, c.assess, bid, 1)               # the earliest commit still wins
    assert "PAID" in r and bal(c, H1) == BOND + 5000
    assert int(c.credw) == 2 * BOND + 5000 and int(c.bondw) == 0
    assert bounty(c, bid)["winner"] == H1
    conserve(c)

def pb29_assess_blocked_by_unresolved_earlier_commit():
    harness.set_time(T0)
    c = fresh()
    bid = post(c)
    do_commit(c, H1, bid, URL1, nonce="a")           # earlier commit, same URL
    do_commit(c, H2, bid, URL1, nonce="b")
    harness.WEB[URL1] = PAGE1
    harness.set_time(DL + 1)
    r = do_reveal(c, H2, bid, URL1, nonce="b")       # later commit reveals first
    assert "REVEALED" in r
    harness.set_time(REVEAL_END + 1)
    harness.PROMPT_FN = stub("VALID", "CRITERIA_MET")
    expect_err(c, OUT, c.assess, bid, 2, code="EARLIER_COMMIT_UNRESOLVED")
    assert sub(c, bid, 2)["state"] == "REVEALED"     # nothing moved
    assert bounty(c, bid)["state"] == "OPEN"
    assert harness.PROMPT_CALLS["n"] == 0             # jury never called
    r = call(c, OUT, c.mark_lapsed, bid, 1)          # resolve the earlier commit
    assert "LAPSED" in r and bal(c, P) == BOND       # its bond goes to the poster
    r = call(c, OUT, c.assess, bid, 2)               # now the assessment proceeds
    assert "PAID" in r and bal(c, H2) == BOND + 5000
    conserve(c)

# --------------------------------------- v0.4.1 strict FIFO, distinct URLs
# A later commit cannot be assessed first even with a completely
# different URL: assessment runs in commit order, so "earliest commit
# wins" holds for distinct URLs too, not only for identical-URL
# duplicates.
def pb30_strict_fifo_distinct_url():
    harness.set_time(T0)
    c = fresh()
    bid = post(c)
    do_commit(c, H1, bid, URL1, nonce="a")           # earlier commit, URL1
    do_commit(c, H2, bid, URL2, nonce="b")           # later commit, DIFFERENT url
    harness.WEB[URL1] = PAGE1
    harness.WEB[URL2] = PAGE2
    harness.set_time(DL + 1)
    do_reveal(c, H1, bid, URL1, nonce="a")
    do_reveal(c, H2, bid, URL2, nonce="b")
    harness.set_time(REVEAL_END + 1)
    harness.PROMPT_FN = stub("VALID", "CRITERIA_MET")
    expect_err(c, OUT, c.assess, bid, 2, code="EARLIER_COMMIT_UNRESOLVED")
    assert sub(c, bid, 2)["state"] == "REVEALED"     # nothing moved
    assert harness.PROMPT_CALLS["n"] == 0             # jury never called
    # Judge the earlier commit first: INVALID leaves the bounty open...
    harness.PROMPT_FN = stub("INVALID", "CRITERIA_NOT_MET")
    r = call(c, OUT, c.assess, bid, 1)
    assert "INVALID" in r and sub(c, bid, 1)["state"] == "INVALID"
    # ...and now the later commit can be assessed and win.
    harness.PROMPT_FN = stub("VALID", "CRITERIA_MET")
    r = call(c, OUT, c.assess, bid, 2)
    assert "PAID" in r and bounty(c, bid)["winner"] == H2
    assert bal(c, H2) == BOND + 5000
    conserve(c)
    # Variant: the earliest commit VALID wins outright; the later commit
    # then has no bounty left to win.
    harness.set_time(T0)
    c = fresh()
    bid = post(c)
    do_commit(c, H1, bid, URL1, nonce="a")
    do_commit(c, H2, bid, URL2, nonce="b")
    harness.WEB[URL1] = PAGE1
    harness.WEB[URL2] = PAGE2
    harness.set_time(DL + 1)
    do_reveal(c, H1, bid, URL1, nonce="a")
    do_reveal(c, H2, bid, URL2, nonce="b")
    harness.set_time(REVEAL_END + 1)
    harness.PROMPT_FN = stub("VALID", "CRITERIA_MET")
    r = call(c, OUT, c.assess, bid, 1)
    assert "PAID" in r and bounty(c, bid)["winner"] == H1
    expect_err(c, OUT, c.assess, bid, 2, code="BAD_STATE")
    conserve(c)

# --------------------------------- v0.4.1 duplicate detection: URL + hash
# A duplicate is the same canonical URL OR the same content hash.
# URL aliasing (?x=1, trailing slash, uppercase host) and verbatim
# mirroring to a new URL are both caught - at reveal and at assess time.
# A different URL with genuinely different content is NOT a duplicate:
# it proceeds to the jury once the earlier commit is judged first.
def pb31_content_hash_dedup():
    # (a) Same content under an aliased URL (?x=1) -> SHADOWED at reveal
    # (the canonical URLs differ - the query is kept - so the HASH catches it).
    harness.set_time(T0)
    c = fresh()
    bid = post(c)
    do_commit(c, H1, bid, URL1, nonce="a")
    do_commit(c, H2, bid, URL1 + "?x=1", nonce="b")
    harness.WEB[URL1] = PAGE1
    harness.WEB[URL1 + "?x=1"] = PAGE1              # identical bytes, aliased URL
    harness.set_time(DL + 1)
    do_reveal(c, H1, bid, URL1, nonce="a")
    r = do_reveal(c, H2, bid, URL1 + "?x=1", nonce="b")
    assert "SHADOWED" in r and sub(c, bid, 2)["state"] == "SHADOWED"
    assert bal(c, H2) == BOND                        # bond still returned on a SHADOWED reveal
    conserve(c)
    # (b) Same content mirrored to a different URL -> SHADOWED at reveal.
    harness.set_time(T0)
    c = fresh()
    bid = post(c)
    do_commit(c, H1, bid, URL1, nonce="a")
    do_commit(c, H2, bid, URL2, nonce="b")
    harness.WEB[URL1] = PAGE1
    harness.WEB[URL2] = PAGE1                        # different URL, identical content
    harness.set_time(DL + 1)
    do_reveal(c, H1, bid, URL1, nonce="a")
    r = do_reveal(c, H2, bid, URL2, nonce="b")
    assert "SHADOWED" in r and sub(c, bid, 2)["state"] == "SHADOWED"
    conserve(c)
    # (c) Same canonical URL (trailing slash) with CHANGED content ->
    # still SHADOWED: the URL leg catches what the hash cannot, because
    # the page drifted after the earlier reveal.
    harness.set_time(T0)
    c = fresh()
    bid = post(c)
    do_commit(c, H1, bid, URL1, nonce="a")
    do_commit(c, H2, bid, URL1 + "/", nonce="b")
    harness.WEB[URL1] = PAGE1
    harness.set_time(DL + 1)
    do_reveal(c, H1, bid, URL1, nonce="a")
    harness.WEB[URL1 + "/"] = PAGE2                 # same page, new bytes, slashed URL
    r = do_reveal(c, H2, bid, URL1 + "/", nonce="b")
    assert "SHADOWED" in r and sub(c, bid, 2)["state"] == "SHADOWED"
    conserve(c)
    # (d) Uppercase host is the same canonical URL -> SHADOWED at reveal.
    harness.set_time(T0)
    c = fresh()
    bid = post(c)
    do_commit(c, H1, bid, URL1, nonce="a")
    do_commit(c, H2, bid, "https://PROOF.EXAMPLE.COM/work/1", nonce="b")
    harness.WEB[URL1] = PAGE1
    harness.WEB["https://PROOF.EXAMPLE.COM/work/1"] = PAGE1
    harness.set_time(DL + 1)
    do_reveal(c, H1, bid, URL1, nonce="a")
    r = do_reveal(c, H2, bid, "https://PROOF.EXAMPLE.COM/work/1", nonce="b")
    assert "SHADOWED" in r and sub(c, bid, 2)["state"] == "SHADOWED"
    conserve(c)
    # (e) Different URL AND different content -> NOT shadowed: the later
    # commit proceeds to the jury once the earlier one is judged first.
    harness.set_time(T0)
    c = fresh()
    bid = post(c)
    do_commit(c, H1, bid, URL1, nonce="a")
    do_commit(c, H2, bid, URL2, nonce="b")
    harness.WEB[URL1] = PAGE1
    harness.WEB[URL2] = PAGE2
    harness.set_time(DL + 1)
    do_reveal(c, H1, bid, URL1, nonce="a")
    r = do_reveal(c, H2, bid, URL2, nonce="b")
    assert "REVEALED" in r and sub(c, bid, 2)["state"] == "REVEALED"
    harness.set_time(REVEAL_END + 1)
    harness.PROMPT_FN = stub("VALID", "CRITERIA_MET")
    expect_err(c, OUT, c.assess, bid, 2, code="EARLIER_COMMIT_UNRESOLVED")
    conserve(c)

TESTS = [(k, v) for k, v in sorted(globals().items())
         if k.startswith("pb") and callable(v)]
for name, fn in TESTS:
    check(name, fn)
print()
print(f"{len(PASS)}/{len(PASS) + len(FAIL)} passed")
if FAIL:
    for name, err in FAIL:
        print("FAILED:", name, err)
    sys.exit(1)
