"""Domain model, the policy-as-data, and the view function.

The central idea of the lab: every answer the server gives to a principal must be
a function of view(policy, principal, db) only. Everything else is a leak.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Optional

CONTENT_FIELDS = ("title", "body", "internal_note")
WRITABLE_FIELDS = frozenset({"title", "body"})


@dataclass(frozen=True)
class User:
    id: str
    tenant: str
    role: str  # "member" | "admin" | "operator"


@dataclass(frozen=True)
class Doc:
    id: str
    tenant: str
    owner: str
    shared_with: frozenset
    title: str
    body: str
    internal_note: str  # meant for tenant admins only


USERS = {
    "alice": User("alice", "A", "member"),
    "bob": User("bob", "A", "member"),
    "carol": User("carol", "A", "admin"),
    "dave": User("dave", "B", "admin"),
    "erin": User("erin", "B", "member"),
}
OPERATOR = User("ops", "*", "operator")  # reads the logs; must never see content


@dataclass(frozen=True)
class Request:
    method: str  # "GET" | "LIST" | "PATCH"
    id: Optional[str] = None
    q: Optional[str] = None
    sort: Optional[str] = None
    body: tuple = ()  # PATCH body as sorted (key, value) pairs, hashable

    def body_dict(self) -> dict:
        return dict(self.body)


@dataclass
class Ctx:
    """Per-server mutable state that survives across requests."""
    log: list = field(default_factory=list)   # second output channel (operator)
    cache: dict = field(default_factory=dict)
    epoch: int = 0  # moved on by every write to the database, see Api.write


# --------------------------------------------------------------------------
# Policy as data (Cedar-style: default deny, forbid overrides permit)
# --------------------------------------------------------------------------
@dataclass(frozen=True)
class Rule:
    name: str
    effect: str  # "permit" | "forbid"
    when: Callable[[User, Doc], bool]
    fields: frozenset = frozenset()


BASE = frozenset({"id", "owner", "title", "body"})

POLICY = (
    Rule("owner-can-read", "permit", lambda p, d: d.owner == p.id, BASE),
    Rule("shared-can-read", "permit", lambda p, d: p.id in d.shared_with, BASE),
    Rule("tenant-admin-reads-all", "permit", lambda p, d: p.role == "admin",
         BASE | {"internal_note"}),
    # Defense in depth: the admin rule above has no tenant condition on purpose.
    # This forbid is what keeps tenants apart.
    Rule("no-cross-tenant", "forbid", lambda p, d: d.tenant != p.tenant),
)


def view(policy, p: User, db: dict) -> dict:
    """Projection of the database that principal p is entitled to see.

    Returns {doc_id: {field: value}} with a WHITELIST of fields per doc.
    """
    out = {}
    for d in db.values():
        if any(r.effect == "forbid" and r.when(p, d) for r in policy):
            continue
        fields = set()
        for r in policy:
            if r.effect == "permit" and r.when(p, d):
                fields |= r.fields
        if fields:
            out[d.id] = {f: getattr(d, f) for f in sorted(fields)}
    return out


def metadata_view(db: dict) -> dict:
    """What the log operator is allowed to know: ids and ownership, no content."""
    return {d.id: (d.tenant, d.owner, tuple(sorted(d.shared_with))) for d in db.values()}
