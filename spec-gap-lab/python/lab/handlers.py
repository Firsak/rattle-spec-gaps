"""The reference API and its "vulnerable twins".

Each twin differs from the reference in ONE small, realistic way. Every twin
"works" in the happy path, which is exactly why weak specifications let it pass.
"""
from __future__ import annotations

from dataclasses import replace

from .model import (POLICY, BASE, WRITABLE_FIELDS, Ctx, Doc, Request, Rule,
                    User, view)

NOT_FOUND = (404, {"error": "not found"})


class Api:
    """Reference implementation: every response is built from the view only."""
    name = "reference"
    scenario = "-"
    policy = POLICY

    # -- entry point --------------------------------------------------------
    def handle(self, req: Request, p: User, db: dict, ctx: Ctx):
        if req.method == "PATCH":
            before = db.get(req.id)
            resp = self.patch(req, p, db)
            if db.get(req.id) != before:
                ctx.epoch += 1
        else:
            key = self.cache_key(req, p, ctx)
            if key in ctx.cache:
                resp = ctx.cache[key]
            else:
                v = view(self.policy, p, db)
                resp = self.respond(req, p, v, db)
                ctx.cache[key] = resp
        self.log(ctx, req, p, resp, db)
        return resp

    def write(self, db: dict, ctx: Ctx, doc: Doc):
        """The only way to change a document outside PATCH (share, unshare, ...)."""
        db[doc.id] = doc
        ctx.epoch += 1

    # -- pieces the twins override -----------------------------------------
    def cache_key(self, req, p, ctx):
        # The WHOLE principal (a demoted admin keeps their id) and the epoch
        # (a revoked reader keeps their request). See S21 and S22.
        return (p, req, ctx.epoch)

    def respond(self, req, p, v, db):
        # NOTE: `db` is passed only so that twins can misuse it. The reference
        # never touches it here. In the Rust demo, respond() cannot even see db.
        if req.method == "GET":
            return self.get(req, p, v, db)
        if req.method == "LIST":
            return self.list(req, p, v, db)
        return (400, {"error": "bad method"})

    def get(self, req, p, v, db):
        if req.id in v:
            return (200, dict(v[req.id]))
        return NOT_FOUND  # same answer for "missing" and "forbidden"

    def list(self, req, p, v, db):
        q = req.q or ""
        hits = [d for d in v.values() if q in d["title"] + " " + d["body"]]
        hits.sort(key=lambda d: (d["title"], d["id"]))
        return (200, {"items": [{"id": d["id"], "title": d["title"]} for d in hits],
                      "total": len(hits)})

    def patch(self, req, p, db):
        v = view(self.policy, p, db)
        if req.id not in v:
            return NOT_FOUND
        doc = db[req.id]
        if doc.owner != p.id:
            return (403, {"error": "read-only"})  # existence is already visible
        body = req.body_dict()
        if not set(body) <= WRITABLE_FIELDS:      # strict parse, whitelist
            return (400, {"error": "unknown or read-only field"})
        db[req.id] = replace(doc, **body)
        return (200, view(self.policy, p, db)[req.id])

    def log(self, ctx, req, p, resp, db):
        ctx.log.append({"who": p.id, "m": req.method, "id": req.id,
                        "status": resp[0]})


# ==========================================================================
# Code twins: the policy is right, the code is wrong
# ==========================================================================
class S01_BolaTenantOnly(Api):
    name, scenario = "S01 BOLA: checks tenant, not owner", "S01"

    def get(self, req, p, v, db):
        d = db.get(req.id)
        if d and d.tenant == p.tenant:  # "same company, fine"
            return (200, {f: getattr(d, f) for f in sorted(BASE)})
        return NOT_FOUND


class S02_AdminShortcut(Api):
    name, scenario = "S02 admin shortcut ignores tenant", "S02"

    def get(self, req, p, v, db):
        if p.role == "admin" and req.id in db:  # fast path for admins
            d = db[req.id]
            return (200, {f: getattr(d, f) for f in sorted(BASE | {"internal_note"})})
        return super().get(req, p, v, db)


class S03_BlacklistProjection(Api):
    name, scenario = "S03 blacklist projection (extra field)", "S03"

    def get(self, req, p, v, db):
        if req.id in v:
            d = db[req.id]
            hidden = {"tenant", "shared_with"}  # "everything except..."
            return (200, {k: val for k, val in vars(d).items() if k not in hidden})
        return NOT_FOUND


class S04_MassAssignment(Api):
    name, scenario = "S04 mass assignment in PATCH", "S04"

    def patch(self, req, p, db):
        v = view(self.policy, p, db)
        if req.id not in v:
            return NOT_FOUND
        doc = db[req.id]
        if doc.owner != p.id:
            return (403, {"error": "read-only"})
        db[req.id] = replace(doc, **req.body_dict())  # takes every key
        return (200, view(self.policy, p, db).get(req.id, {}))


class S05_403vs404(Api):
    name, scenario = "S05 403 vs 404 reveals existence", "S05"

    def get(self, req, p, v, db):
        if req.id in v:
            return (200, dict(v[req.id]))
        if req.id in db:
            return (403, {"error": "forbidden"})  # "more helpful" error
        return NOT_FOUND


class S06_CountOverHidden(Api):
    name, scenario = "S06 total counts hidden matches", "S06"

    def list(self, req, p, v, db):
        status, body = super().list(req, p, v, db)
        q = req.q or ""
        body["total"] = sum(1 for d in db.values()            # WHERE over all rows
                            if d.tenant == p.tenant and q in d.title + " " + d.body)
        return status, body


class S07_SortByHidden(Api):
    name, scenario = "S07 sort by hidden field", "S07"

    def list(self, req, p, v, db):
        status, body = super().list(req, p, v, db)
        body["items"].sort(key=lambda it: (db[it["id"]].internal_note, it["id"]))
        return status, body


class S08_LogsContent(Api):
    name, scenario = "S08 logs document content", "S08"

    def log(self, ctx, req, p, resp, db):
        super().log(ctx, req, p, resp, db)
        if resp[0] == 200 and "title" in resp[1]:
            ctx.log[-1]["title"] = resp[1]["title"]  # "useful for debugging"


class S09_CacheKeyWithoutPrincipal(Api):
    name, scenario = "S09 cache key without principal", "S09"

    def cache_key(self, req, p, ctx):
        return (req, ctx.epoch)


class S21_StaleCache(Api):
    """This was the lab's own reference until 2026-12-23. All ten original
    specs passed it, because none of them had a write in its history."""
    name, scenario = "S21 cache survives writes and revocation", "S21"

    def cache_key(self, req, p, ctx):
        return (p, req)


class S22_CacheKeyIsUserId(Api):
    name, scenario = "S22 cache key has the user id, not the role", "S22"

    def cache_key(self, req, p, ctx):
        return (p.id, req, ctx.epoch)


class S23_WriteCopiesHidden(Api):
    """A save with no title takes one from the internal note. The write
    whitelist MA is content: only `title` changed. It never asked where the
    new value came from."""
    name, scenario = "S23 PATCH copies a hidden field to title", "S23"

    def patch(self, req, p, db):
        note = db[req.id].internal_note if req.id in db else None
        resp = super().patch(req, p, db)
        if resp[0] != 200 or "title" in req.body_dict():
            return resp
        db[req.id] = replace(db[req.id], title=note)  # "auto-title"
        return (200, view(self.policy, p, db)[req.id])


class S17_DenyAll(Api):
    name, scenario = "S17 deny-all (vacuous)", "S17"

    def respond(self, req, p, v, db):
        return NOT_FOUND


# ==========================================================================
# Policy twins: the code is the reference, the POLICY (the spec) is wrong
# ==========================================================================
def _without(name):
    return tuple(r for r in POLICY if r.name != name)


class P1_ForgotForbid(Api):
    name, scenario = "P1 policy: forbid cross-tenant removed", "P1"
    policy = _without("no-cross-tenant")


class P2_SharedSeesNote(Api):
    name, scenario = "P2 policy: share grants internal_note", "P2"
    policy = tuple(
        Rule(r.name, r.effect, r.when, r.fields | {"internal_note"})
        if r.name == "shared-can-read" else r for r in POLICY)


class P3_DenyAllPolicy(Api):
    name, scenario = "P3 policy: no permit rules (vacuous)", "P3"
    policy = tuple(r for r in POLICY if r.effect == "forbid")


class P4_OwnerTypo(Api):
    name, scenario = "P4 policy: owner rule always true", "P4"
    policy = tuple(
        Rule(r.name, r.effect, (lambda p, d: True), r.fields)
        if r.name == "owner-can-read" else r for r in POLICY)


CODE_TWINS = [S01_BolaTenantOnly, S02_AdminShortcut, S03_BlacklistProjection,
              S04_MassAssignment, S05_403vs404, S06_CountOverHidden,
              S07_SortByHidden, S08_LogsContent, S09_CacheKeyWithoutPrincipal,
              S17_DenyAll, S21_StaleCache, S22_CacheKeyIsUserId,
              S23_WriteCopiesHidden]
POLICY_TWINS = [P1_ForgotForbid, P2_SharedSeesNote, P3_DenyAllPolicy, P4_OwnerTypo]
ALL = [Api] + CODE_TWINS + POLICY_TWINS
