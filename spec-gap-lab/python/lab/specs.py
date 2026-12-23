"""Executable specifications, from weak to strong.

Each spec returns None (no counterexample found) or a short counterexample.
A spec "kills" an implementation when it finds a counterexample.

Weak specs   W1..W3  : single-run `ensures`-style checks on one response.
Strong specs NI*     : noninterference, a TWO-run property (hyperproperty):
                       worlds that look the same to the principal must produce
                       the same output to that principal.
NIp                  : the same for writes: what a PATCH stores may not come
                       from a field that the next reader cannot see.
Other        MA, WIT : write whitelist, non-vacuity witness.
FRESH                : after any history of reads, writes, unshares and
                       demotions, the answer is what an empty cache would give.
STP                  : spec-testing properties about the POLICY itself,
                       independent of the code.

Important: W2, W3 and all NI specs are written *relative to the system's own
policy*. If the policy is wrong, they will happily "prove" a leaky system.
"""
from __future__ import annotations

import copy
import random
from dataclasses import replace

from .model import (CONTENT_FIELDS, OPERATOR, USERS, WRITABLE_FIELDS, Ctx, Doc,
                    Request, metadata_view, view)

WORDS = ["alpha", "beta", "gamma", "delta", "omega"]
PRINCIPALS = list(USERS.values())
TRIALS = 400


# --------------------------------------------------------------------------
# generators
# --------------------------------------------------------------------------
def _users_of(tenant):
    return [u for u in PRINCIPALS if u.tenant == tenant]


def random_doc(rng, doc_id):
    tenant = rng.choice("AB")
    owner = rng.choice(_users_of(tenant)).id
    others = [u.id for u in _users_of(tenant) if u.id != owner]
    shared = frozenset(u for u in others if rng.random() < 0.3)
    return Doc(doc_id, tenant, owner, shared, rng.choice(WORDS),
               " ".join(rng.sample(WORDS, 2)), rng.choice(WORDS))


def random_db(rng):
    return {f"d{i}": random_doc(rng, f"d{i}") for i in range(rng.randint(4, 7))}


def random_read(rng, db):
    if rng.random() < 0.5:
        return Request("GET", id=rng.choice(list(db) + ["d99", "d98"]))
    return Request("LIST", q=rng.choice(WORDS + [""]))


def hidden_variant(rng, db, p, policy, mode="full"):
    """A second world that is indistinguishable for p under `policy`."""
    v = view(policy, p, db)
    for _ in range(50):
        db2 = dict(db)
        for _ in range(rng.randint(1, 3)):
            ops = ["title"] if mode == "title-only" else \
                  ["hidden_field", "invisible_content", "add", "delete"]
            op = rng.choice(ops)
            invisible = [k for k in db2 if k not in v]
            if op in ("title", "invisible_content") and invisible:
                k = rng.choice(invisible)
                f = "title" if op == "title" else rng.choice(CONTENT_FIELDS)
                db2[k] = replace(db2[k], **{f: rng.choice(WORDS) + "!"})
            elif op == "hidden_field" and v:
                k = rng.choice(list(v))
                hidden = [f for f in CONTENT_FIELDS if f not in v[k]]
                if hidden:
                    db2[k] = replace(db2[k], **{rng.choice(hidden): rng.choice(WORDS) + "?"})
            elif op == "add":
                k = f"d{rng.randint(10, 30)}"
                d = random_doc(rng, k)
                if k not in db2 and not view(policy, p, {k: d}):
                    db2[k] = d
            elif op == "delete" and invisible:
                del db2[rng.choice(invisible)]
        if db2 != db and view(policy, p, db2) == v:
            return db2
    return None


def run(api, req, p, db, ctx=None):
    return api.handle(req, p, copy.deepcopy(db), ctx or Ctx())


# --------------------------------------------------------------------------
# weak, single-run specs
# --------------------------------------------------------------------------
def _ids_in(resp, req):
    status, body = resp
    if status != 200:
        return []
    return [it["id"] for it in body["items"]] if req.method == "LIST" else [req.id]


def W1_same_tenant(api_cls, rng):
    """ensures: every returned doc belongs to the caller's tenant."""
    api = api_cls()
    for _ in range(TRIALS):
        db, p = random_db(rng), rng.choice(PRINCIPALS)
        req = random_read(rng, db)
        for i in _ids_in(run(api, req, p, db), req):
            if db[i].tenant != p.tenant:
                return f"{p.id}@{p.tenant} got {i}@{db[i].tenant}"


def W2_ids_in_view(api_cls, rng):
    """ensures: returned ids are a subset of the caller's view."""
    api = api_cls()
    for _ in range(TRIALS):
        db, p = random_db(rng), rng.choice(PRINCIPALS)
        req = random_read(rng, db)
        v = view(api.policy, p, db)
        for i in _ids_in(run(api, req, p, db), req):
            if i not in v:
                return f"{p.id} got {i}, not in view"


def W3_fields_match_view(api_cls, rng):
    """ensures: every returned field/value equals the view's projection."""
    api = api_cls()
    for _ in range(TRIALS):
        db, p = random_db(rng), rng.choice(PRINCIPALS)
        req = random_read(rng, db)
        v = view(api.policy, p, db)
        status, body = run(api, req, p, db)
        if status != 200:
            continue
        items = body["items"] if req.method == "LIST" else [dict(body, id=req.id)]
        for it in items:
            proj = v.get(it["id"])
            if proj is None or any(proj.get(k, object()) != val for k, val in it.items()):
                return f"{p.id} got fields {sorted(it)} for {it['id']}"


# --------------------------------------------------------------------------
# strong, two-run specs (noninterference)
# --------------------------------------------------------------------------
def _ni(api_cls, rng, mode="full", prefix=False):
    api = api_cls()
    for _ in range(TRIALS):
        db, p = random_db(rng), rng.choice(PRINCIPALS)
        db2 = hidden_variant(rng, db, p, api.policy, mode)
        if db2 is None:
            continue
        pre = []
        if prefix:
            pre = [(rng.choice([u for u in PRINCIPALS if u != p]), random_read(rng, db))
                   for _ in range(rng.randint(1, 3))]
        req = random_read(rng, db)
        outs = []
        for world in (db, db2):
            ctx, w = Ctx(), copy.deepcopy(world)
            for (u, r) in pre:
                api.handle(r, u, w, ctx)
            outs.append(api.handle(req, p, w, ctx))
        if outs[0] != outs[1]:
            who = f" after {[(u.id, r.method, r.id or r.q) for u, r in pre]}" if pre else ""
            return f"{p.id} {req.method} {req.id or req.q!r}{who}: {outs[0]} vs {outs[1]}"


def NIw_title_only(api_cls, rng):
    """Weakened NI: the generator only varies titles of invisible docs."""
    return _ni(api_cls, rng, mode="title-only")


def NI_response(api_cls, rng):
    return _ni(api_cls, rng, mode="full")


def NI_multi_principal(api_cls, rng):
    """NI where other principals made requests first (shared server state)."""
    return _ni(api_cls, rng, mode="full", prefix=True)


def NI_logs(api_cls, rng):
    """The log is a second output whose reader (operator) sees metadata only."""
    api = api_cls()
    for _ in range(TRIALS):
        db = random_db(rng)
        db2 = {k: replace(d, **{f: rng.choice(WORDS) + "#" for f in CONTENT_FIELDS
                                if rng.random() < 0.5}) for k, d in db.items()}
        assert metadata_view(db) == metadata_view(db2)
        reqs = [(rng.choice(PRINCIPALS), random_read(rng, db)) for _ in range(3)]
        logs = []
        for world in (db, db2):
            ctx, w = Ctx(), copy.deepcopy(world)
            for u, r in reqs:
                api.handle(r, u, w, ctx)
            logs.append(ctx.log)
        if logs[0] != logs[1]:
            diff = next(a for a, b in zip(*logs) if a != b)
            return f"operator sees {diff}"


def FRESH_after_history(api_cls, rng):
    """ensures: result == respond(req, view(POLICY, who, db.now)), for a
    database and roles that CHANGE between requests.

    The generator is aimed on purpose: only admins are demoted, and the last
    request mostly comes from someone who asked before. With uniform choices
    400 trials missed S22, the same trap as NIw."""
    api = api_cls()
    for _ in range(TRIALS):
        db, ctx, users = random_db(rng), Ctx(), dict(USERS)
        # few distinct requests, so that the history hits the cache
        reqs = [random_read(rng, db) for _ in range(2)]
        asked = []
        for _ in range(rng.randint(2, 6)):
            op, who = rng.choice(["read", "read", "patch", "unshare", "demote"]), rng.choice(list(users))
            k = rng.choice(list(db))
            if op == "read":
                asked.append(who)
                api.handle(rng.choice(reqs), users[who], db, ctx)
            elif op == "patch":
                body = (("body", rng.choice(WORDS) + "~"),)
                api.handle(Request("PATCH", id=k, body=body), users[db[k].owner], db, ctx)
            elif op == "unshare":
                api.write(db, ctx, replace(db[k], shared_with=frozenset()))
            else:  # the identity provider changes a role; no database write
                who = rng.choice([u.id for u in PRINCIPALS if u.role == "admin"])
                users[who] = replace(users[who], role="member")
        who = rng.choice(asked) if asked and rng.random() < 0.8 else rng.choice(list(users))
        req, p = rng.choice(reqs), users[who]
        got = api.handle(req, p, db, ctx)
        now = run(api, req, p, db)
        if got != now:
            return f"{p.id}({p.role}) {req.method} {req.id or req.q!r}: served {got}, now {now}"


# --------------------------------------------------------------------------
# write whitelist and non-vacuity
# --------------------------------------------------------------------------
EVIL_VALUES = {"owner": "erin", "tenant": "B", "internal_note": "pwned",
               "shared_with": frozenset({"erin"}), "title": "new", "body": "new text"}


def MA_write_whitelist(api_cls, rng):
    """ensures: PATCH changes at most title/body, only of the caller's own doc."""
    api = api_cls()
    for _ in range(TRIALS):
        db, p = random_db(rng), rng.choice(PRINCIPALS)
        own = [k for k, d in db.items() if d.owner == p.id]
        target = rng.choice(own) if own and rng.random() < 0.7 else rng.choice(list(db))
        keys = rng.sample(sorted(EVIL_VALUES), rng.randint(1, 3))
        req = Request("PATCH", id=target, body=tuple(sorted((k, EVIL_VALUES[k]) for k in keys)))
        w = copy.deepcopy(db)
        api.handle(req, p, w, Ctx())
        for k in db:
            before, after = db[k], w[k]
            changed = {f for f in vars(before) if getattr(before, f) != getattr(after, f)}
            allowed = WRITABLE_FIELDS if (k == target and before.owner == p.id) else set()
            if not changed <= allowed:
                return f"{p.id} PATCH {target} {keys} changed {sorted(changed)} of {k}"


def NIp_write_provenance(api_cls, rng):
    """NI for writes. p saves a document and q looks: two databases that look
    the same to q must still look the same after the same PATCH. MA allows a new
    title and never asks what it is made of (S23)."""
    api = api_cls()
    for _ in range(TRIALS):
        db, q = random_db(rng), rng.choice(PRINCIPALS)
        db2 = hidden_variant(rng, db, q, api.policy)
        if db2 is None:
            continue
        # aimed: mostly a document in which the two worlds differ, saved by its owner
        changed = [k for k in db if k in db2 and db[k] != db2[k]]
        target = rng.choice(changed) if changed and rng.random() < 0.8 else rng.choice(list(db))
        p = USERS[db[target].owner]
        keys = rng.sample(sorted(EVIL_VALUES), rng.randint(0, 2))
        req = Request("PATCH", id=target, body=tuple(sorted((k, EVIL_VALUES[k]) for k in keys)))
        after = []
        for world in (db, db2):
            w = copy.deepcopy(world)
            api.handle(req, p, w, Ctx())
            after.append(view(api.policy, q, w))
        if after[0] != after[1]:
            k = next(k for k in after[0].keys() | after[1].keys() if after[0].get(k) != after[1].get(k))
            return (f"{p.id} PATCH {target} {keys}, then {q.id} sees {k}: "
                    f"{after[0].get(k)} vs {after[1].get(k)}")


def WIT_witness(api_cls, rng):
    """There EXISTS a request that must succeed: owners read their docs,
    admins read internal notes. Catches 'secure because useless'."""
    api = api_cls()
    for _ in range(TRIALS):
        db = random_db(rng)
        k, d = rng.choice(list(db.items()))
        owner = USERS[d.owner]
        st, body = run(api, Request("GET", id=k), owner, db)
        if st != 200 or body.get("body") != d.body:
            return f"owner {owner.id} cannot read own {k}: {st}"
        admins = [u for u in _users_of(d.tenant) if u.role == "admin"]
        st, body = run(api, Request("GET", id=k), admins[0], db)
        if st != 200 or body.get("internal_note") != d.internal_note:
            return f"admin {admins[0].id} cannot read note of {k}: {st}"


# --------------------------------------------------------------------------
# spec-testing properties: theorems about the POLICY, written independently
# --------------------------------------------------------------------------
def STP_policy_theorems(api_cls, rng):
    pol = api_cls.policy
    for _ in range(TRIALS):
        db = random_db(rng)
        for p in PRINCIPALS:
            v = view(pol, p, db)
            for k, proj in v.items():
                d = db[k]
                if d.tenant != p.tenant:
                    return f"T1 cross-tenant: {p.id} sees {k}@{d.tenant}"
                if p.role != "admin" and "internal_note" in proj:
                    return f"T2 member sees internal_note: {p.id} on {k}"
                if p.role != "admin" and d.owner != p.id and p.id not in d.shared_with:
                    return f"T4 member sees unshared doc: {p.id} on {k}"
            for k, d in db.items():
                if d.owner == p.id and k not in v:
                    return f"T3 vacuous: owner {p.id} cannot see {k}"


SPECS = [
    ("W1", "same tenant", W1_same_tenant),
    ("W2", "ids in view", W2_ids_in_view),
    ("W3", "fields = view", W3_fields_match_view),
    ("NIw", "NI weak gen", NIw_title_only),
    ("NI", "NI response", NI_response),
    ("NIm", "NI multi-user", NI_multi_principal),
    ("NIl", "NI logs", NI_logs),
    ("FRESH", "answer is current", FRESH_after_history),
    ("MA", "write whitelist", MA_write_whitelist),
    ("NIp", "NI writes", NIp_write_provenance),
    ("WIT", "witness", WIT_witness),
    ("STP", "policy thms", STP_policy_theorems),
]
