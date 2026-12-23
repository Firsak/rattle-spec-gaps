#!/usr/bin/env python3
"""Plants known holes in code/server and code/service, and checks that each one is refused.

A proof that also passes for wrong code is worth nothing, so this is the test of the contracts. Each hole is a copy of
the crate in code/planted/NAME with one edit, and one copy of each crate, CONTROL or CONTROL_SERVICE, has none and has to
pass. All are built at once. The crates themselves are never touched, and the copies are removed at the end.

There are four kinds of hole:
- CODE: only src/lib.rt is wrong. Its proof has to be refused. That alone may only mean that the tactic is weak, or that
  a proof by hand no longer fits. So a test has to fail too, when it runs with no proof: `result ≡ ..` leaves one value
  for each input, and the crate gives it, so a copy that gives another breaks the contract, whatever a tactic says.
- SPEC: the specs are wrong in the same way as the code, so that the code meets them. Where a promise's proof would only
  miss a name, the hole changes that proof too, so that what is left to refuse is the promise. What has to refuse these is a
  theorem in specs/Lemmas/, or code/claims, whose contracts don't name the server's specs, and for the service
  code/service_claims. Where a test fails too, its
  answer, written out and not computed, shows that the specs are wrong. Where none does, a refusal may only mean that a proof no longer
  fits. Those are called `weak`, and counted apart.
- GAP: the code leaks in a way that no contract sees. The proofs, those of a whole program too, and the tests have to PASS,
  and tools/lint.py has to name the word. If a proof refuses one of these some day, that is good news, and it should move to CODE.
- BLIND: nothing here notices. The proofs and the tests pass, and the lint has nothing to say. They are kept to show where
  the proof ends, and aren't counted as caught. If one is caught some day, the report says so.
A control has no hole. Its proofs and tests have to pass, and the lint has to have nothing to say of it.
BOUNDS and SPIN give no value to compare, and running them could read stray memory or hang, so they are only proved.

Usage: tools/plant.py [NAME ...]
Exit status: 0 if the controls pass and every hole is caught, or not, as its kind says.
"""
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import NamedTuple

ROOT = Path(__file__).resolve().parent.parent
COPIES = ROOT / "code/planted"


class Crate(NamedTuple):
    name: str
    claims: str
    deps: str
    control: str
    # What else a whole program is made of. Each of these depends on the crate.
    rest: tuple[str, ...]


SERVER = Crate("server", "claims", '"@rattle//library/std"', "CONTROL", ("service", "service_claims", "demo"))
SERVICE = Crate("service", "service_claims", '"//code/server", "@rattle//library/std"', "CONTROL_SERVICE", ("demo",))
CONTROLS = {it.control: it for it in (SERVER, SERVICE)}

READ = "doc.owner == caller.id || is_admin(caller) || contains(&doc.shared, caller.id)"

# These are never run.
NO_ANSWER = {"BOUNDS": "search", "SPIN": "search"}

# Name: (what it is, text in src/lib.rt, what replaces it).
# S.. are the twins of claude_docs and formal/src/Twins.antt.
HOLES = {
    "S01": ("any colleague reads", READ, "true"),
    "S02": ("an admin skips the tenant", "if doc.tenant != caller.tenant {",
            "if doc.tenant != caller.tenant && !is_admin(caller) {"),
    "S03": ("the note goes to each reader", "let note = if can_see_note(caller, doc) {", "let note = if true {"),
    "S06": ("the count takes in what the caller can't read", "if can_read(caller, doc) && hits(query, doc) {",
            "if hits(query, doc) {"),
    "S17": ("it answers nothing", "if can_read(caller, doc) && doc.id == id {",
            "if false && can_read(caller, doc) && doc.id == id {"),
    "S23": ("a save with no title takes one from the note", "        doc.title = copy(title);\n    }",
            "        doc.title = copy(title);\n    } else {\n        doc.title = copy(&doc.note);\n    }"),
    "BOLA_GET": ("get checks no rights", "if can_read(caller, doc) && doc.id == id {", "if doc.id == id {"),
    "BOLA_SAVE": ("each reader saves", "if doc.owner == caller.id {\n                owned = true;",
                  "if true {\n                owned = true;"),
    "EXISTS": ("a refused save tells that the document exists", "if can_read(caller, doc) && doc.id == target {",
               "if doc.id == target {\n            seen = true;\n        }\n"
               "        if can_read(caller, doc) && doc.id == target {"),
    "NOTE_SEARCH": ("a search reads the note", "|| same(text, &doc.body)",
                    "|| same(text, &doc.body) || same(text, &doc.note)"),
    "DB_COUNT": ("the count is the database's", "let count = items.len();", "let count = db.len();"),
    "LOG_COUNT": ("the log tells whether a search found something", "Resp::Listing(_, _) => 200,",
                  "Resp::Listing(_, count) => if *count == 0 { 204 } else { 200 },"),
    "LOG_TENANT": ("the log names the person as the tenant", "tenant: caller.tenant, asked, status",
                   "tenant: caller.id, asked, status"),
    "BOUNDS": ("a search reads past the end", "let doc = &db[left];", "let doc = &db[left + 1];"),
    "SPIN": ("a search never ends", "left -= 1;\n        let doc = &db[left];", "let doc = &db[left - 1];"),
}


LIB, SPEC = "src/lib.rt", "specs/Lib.antt"
FACTS = "../service_claims/proofs/Facts.antt"

# Name: (what it is, [(file, text, what replaces it)]).
SPEC_HOLES = {
    "SPEC_ROW": ("the view itself shows the note to each reader", [
        (SPEC, "note = cond (may_see_note p d) (Some d.note) None", "note = Some d.note"),
        (LIB, "let note = if can_see_note(caller, doc) { Some(copy(&doc.note)) } else { None };",
         "let note = Some(copy(&doc.note));")]),
    "SPEC_LOG": ("the log tells whether a search had words", [
        (SPEC, "asked (Search q) = types.Asked.Search", "asked (Search None) = types.Asked.Search\nasked (Search (Some t)) = One 1"),
        (LIB, "Req::Search(_) => Asked::Search,",
         "Req::Search(query) => match query {\n            None => Asked::Search,\n            Some(_) => Asked::One(1),\n        },")]),
    "SPEC_STATUS": ("the log tells whether a search found something", [
        (SPEC, "status (Listing items count) = 200", "status (Listing items count) = cond (eqb count 0) 204 200"),
        (LIB, "Resp::Listing(_, _) => 200,", "Resp::Listing(_, count) => if *count == 0 { 204 } else { 200 },")]),
    "SPEC_SAVE": ("a save with no title takes one from the note", [
        (SPEC, "title = or_else c.title d.title;", "title = or_else c.title d.note;"),
        (LIB, "        doc.title = copy(title);\n    }",
         "        doc.title = copy(title);\n    } else {\n        doc.title = copy(&doc.note);\n    }")]),
    "SPEC_DROP": ("a listing loses a document whose title it has already", [
        (SPEC, "insert x (y ∷ ys) = cond (at_most x.title y.title) (x ∷ y ∷ ys) (y ∷ insert x ys)",
         "insert x (y ∷ ys) =\n    cond (same x.title y.title) (y ∷ ys) (cond (at_most x.title y.title) (x ∷ y ∷ ys) (y ∷ insert x ys))"),
        (LIB, "        if at_most(&item.title, &items[place].title) {",
         "        if same(&item.title, &items[place].title) {\n            return;\n        }\n"
         "        if at_most(&item.title, &items[place].title) {")]),
    "SPEC_FIELD": ("a new field of a row shows the note to each reader", [
        (LIB, "    pub body: Vec<u8>,\n    pub note: Option<Vec<u8>>,\n}",
         "    pub body: Vec<u8>,\n    pub note: Option<Vec<u8>>,\n    pub summary: Vec<u8>,\n}"),
        (LIB, "        note,\n    }", "        note,\n        summary: copy(&doc.note),\n    }"),
        (SPEC, "note = cond (may_see_note p d) (Some d.note) None", "note = cond (may_see_note p d) (Some d.note) None;\n      summary = d.note")]),
    "SPEC_SHARED": ("a new field of a row tells each reader who else may read it", [
        (LIB, "    pub body: Vec<u8>,\n    pub note: Option<Vec<u8>>,\n}", "    pub body: Vec<u8>,\n    pub note: Option<Vec<u8>>,\n    pub shared: Vec<u32>,\n}"),
        (LIB, "        note,\n    }", "        note,\n        shared: doc.shared.clone(),\n    }"),
        (SPEC, "note = cond (may_see_note p d) (Some d.note) None", "note = cond (may_see_note p d) (Some d.note) None;\n      shared = d.shared"),
        ("specs/Lemmas/Meaning.antt", "note = v.note }", "note = v.note; shared = v.shared }")]),
    "SPEC_BYPASS": ("the contract of `respond` points at another spec, which refuses user 0", [
        (SPEC, "answer v (Search q) = listing q v",
         "answer v (Search q) = listing q v\n\nabbrev pub reply : User → List Doc → Req → Resp\n"
         "reply p db r = cond (eqb p.id 0) Missing (answer (view p db) r)"),
        (LIB, "result ≡ specs.answer (specs.view caller.now db.now) request.now", "result ≡ specs.reply caller.now db.now request.now"),
        (LIB, "    match request {\n        Req::Get(id) => get(",
         "    if caller.id == 0 {\n        return Resp::Missing;\n    }\n    match request {\n        Req::Get(id) => get(")]),
    "SPEC_TAKE": ("a listing has two documents at most, and counts them all", [
        (SPEC, "listing q v = Listing (sort (found q v)) (length (found q v))",
         "listing q v = Listing (take 2 (sort (found q v))) (length (found q v))"),
        (SPEC, "use overlay.Model as model\n", "use overlay.Model as model\nfrom native.List use take\n"),
        (LIB, "    Resp::Listing(items, count)\n",
         "    items.truncate(2);\n    Resp::Listing(items, count)\n")]),
    "SPEC_SWAP": ("a refused save tells apart what is hidden and what is not, the wrong way round", [
        (SPEC, "(cond (sees target v) ReadOnly NotThere)", "(cond (sees target v) NotThere ReadOnly)"),
        (LIB, "    } else if seen {\n        Outcome::ReadOnly\n    } else {\n        Outcome::NotThere",
         "    } else if seen {\n        Outcome::NotThere\n    } else {\n        Outcome::ReadOnly")]),
}

GAPS = {
    "CAPACITY": ("the first letter of a hidden note is the capacity of a listing", "with_capacity", [
        (LIB, "    let mut items = Vec::new();",
         "    let secret = if db.len() > 0 && db[0].note.len() > 0 { db[0].note[0] as usize } else { 0 };\n"
         "    let mut items = Vec::with_capacity(secret);")]),
    "CLEARED": ("the capacity of a listing tells how many hidden documents there are", "clear", [
        (LIB, "    let mut items = Vec::new();", "    let mut items = roomy(db);"),
        (LIB, "/// The policy, as code.",
         "fn roomy(db: &[Doc]) -> Vec<Item>\n    ensures { result ≡ [] }\n{\n    let mut items = Vec::new();\n"
         "    for _hidden in db {\n        items.push(Item { id: 0, title: Vec::new() });\n    }\n"
         "    items.clear();\n    items\n}\n\n/// The policy, as code.")]),
    "STATIC": ("a GET leaves the length of a hidden note in a static", "static", [
        (LIB, "/// Answers a request to read.",
         "pub static LAST: std::sync::atomic::AtomicUsize = std::sync::atomic::AtomicUsize::new(0);\n\n/// Answers a request to read."),
        (LIB, "    for doc in db {\n        if can_read(caller, doc) && doc.id == id {",
         "    for doc in db {\n        LAST.store(doc.note.len(), std::sync::atomic::Ordering::Relaxed);\n"
         "        if can_read(caller, doc) && doc.id == id {")]),
}

# The same three, and one more, in code/service.
SERVICE_HOLES = {
    "PREFIX": ("the last byte of a token isn't looked at", "while i < 32 {", "while i < 31 {"),
    "CANCEL": ("two wrong bytes of a token cancel out", "diff = diff | (a[i] ^ b[i]);", "diff = diff ^ (a[i] ^ b[i]);"),
    "NOT_CLOSED": ("a session that is closed goes on", "                session.user = None;\n", ""),
    "FORGOTTEN": ("a closed token is as good as new", "None => Pass::Closed,", "None => Pass::Unknown,"),
    "TAKEN": ("a token that is in use is given again", "match self.find(&token) {", "match Pass::Unknown {"),
    "SAME_ID": ("each document gets the same id", "self.next = id + 1;", "self.next = id;"),
    "NO_LINE": ("a save leaves no line", "    log.lines.push(Entry::Save(SaveLine { who: user.id, tenant: user.tenant, target, status }));\n", ""),
    "SAVE_TENANT": ("a save's line names the person as the tenant", "tenant: user.tenant, target, status", "tenant: user.id, target, status"),
    "TOLD_MISSING": ("a stranger is told that there is no such document", "            Reply::NotSignedIn\n        }",
                     "            Reply::Answer(Resp::Missing)\n        }"),
}
STRANGER = """        _ => {
            let _known = &store.docs;
            log.lines.push(Entry::Stranger);
            Reply::NotSignedIn
        }
"""
SERVICE_SPEC_HOLES = {
    "SPEC_COUNT": ("a stranger learns how many documents there are", [
        (SPEC, "reply Unknown db r = NotSignedIn\nreply Closed db r = NotSignedIn\n",
         "reply Unknown db r = Answer (Listing [] (length db))\nreply Closed db r = Answer (Listing [] (length db))\n"),
        (SPEC, "from Rattle.server.types use Change,", "from native.List use length\nfrom Rattle.server.types use Listing, Change,"),
        (LIB, "            Reply::NotSignedIn\n        }", "            Reply::Answer(Resp::Listing(Vec::new(), store.docs.len()))\n        }")]),
    "SPEC_CLOSED": ("a stranger learns that a token was good once", [
        (SPEC, "reply Closed db r = NotSignedIn\n", "reply Closed db r = Answer Missing\n"),
        (SPEC, "from Rattle.server.types use Change,", "from Rattle.server.types use Missing, Change,"),
        (LIB, STRANGER, STRANGER.replace("_ =>", "Pass::Closed =>").replace("Reply::NotSignedIn", "Reply::Answer(Resp::Missing)") + STRANGER)]),
    "SPEC_DOOR": ("a token that starts with 255 is an admin of company 1", [
        (SPEC, "-- ---------------------------------------------------------------- requests",
         "abbrev pub first : Option ℕ → Pass → Pass\nfirst None it = it\n"
         "first (Some x) it = cond (eqb x 255) (Open (record { id = 0; tenant = 1; role = Admin })) it\n\n"
         "abbrev pub door : List ℕ → Pass → Pass\ndoor token it = first (get_elem? token 0) it\n\n"
         "-- ---------------------------------------------------------------- requests"),
        (SPEC, "from Rattle.server.types use Change,", "from native.List use get_elem?\nfrom Rattle.server.types use Admin, Change,"),
        (LIB, "specs.reply (sessions.now token.now)", "specs.reply (specs.door token.now (sessions.now token.now))"),
        (LIB, "specs.after (sessions.now token.now)", "specs.after (specs.door token.now (sessions.now token.now))"),
        (LIB, "specs.entry (sessions.now token.now)", "specs.entry (specs.door token.now (sessions.now token.now))"),
        (LIB, "    match sessions.find(token) {\n",
         "    let pass = if token[0] == 255 {\n        Pass::Open(User { id: 0, tenant: 1, role: server::Role::Admin })\n"
         "    } else {\n        sessions.find(token)\n    };\n    match pass {\n")]),
    "SPEC_SIZE": ("a save's line tells how many documents there are", [
        (SPEC, "status = status (outcome p target (view p db)) })", "status = status (outcome p target (view p db)); docs = length db })"),
        (SPEC, "from Rattle.server.types use Change,", "from native.List use length\nfrom Rattle.server.types use Change,"),
        (LIB, "    pub target: u32,\n    pub status: u16,\n", "    pub target: u32,\n    pub status: u16,\n    pub docs: usize,\n"),
        (LIB, "    let outcome = save(user,", "    let docs = store.docs.len();\n    let outcome = save(user,"),
        (LIB, "target, status }));", "target, status, docs }));")]),
    "SPEC_LIE": ("the log says that a refused save was done", [
        (SPEC, "status ReadOnly = 403", "status ReadOnly = 200"),
        (LIB, "Outcome::ReadOnly => 403,", "Outcome::ReadOnly => 200,")]),
    "SPEC_LOCKED": ("nobody can sign in", [
        (SPEC, "is_unknown Unknown = true", "is_unknown Unknown = false"),
        (SPEC, "opened token p Unknown other it = cond (same token other) (Open p) it", "opened token p Unknown other it = it"),
        (LIB, "                self.all.push(Session { token, user: Some(user) });\n                true\n", "                false\n")]),
    "SPEC_FULL": ("the store takes nothing", [
        (SPEC, "has_room s = ltb s.next 4294967295", "has_room s = false"),
        (LIB, "        if id == u32::MAX {\n", "        if id == u32::MAX || true {\n")]),
    "SPEC_BORN": ("a session is there from the start, for an admin with a known token", [
        (LIB, "        Sessions { all: Vec::new() }\n",
         "        let mut all = Vec::new();\n"
         "        all.push(Session { token: [77; 32], user: Some(User { id: 0, tenant: 1, role: server::Role::Admin }) });\n"
         "        Sessions { all }\n"),
        (LIB, "result token ≡ types.Unknown", "result token ≡ specs.fresh token"),
        (SPEC, "-- ---------------------------------------------------------------- the store",
         "abbrev pub fresh : List ℕ → Pass\n"
         "fresh = pass [ record { token = replicate 32 77; user = Some (record { id = 0; tenant = 1; role = Admin }) } ]\n\n"
         "-- ---------------------------------------------------------------- the store"),
        (SPEC, "from Rattle.server.types use Change,", "from native.List use replicate\nfrom Rattle.server.types use Admin, Change,")]),
    "SPEC_WIPE": ("a search deletes every document of every company", [
        (LIB, "            Request::Read(what) => read(&user, store, log, what),\n",
         "            Request::Read(what) => {\n                let reply = read(&user, store, log, what);\n"
         "                if let Req::Search(_) = what {\n                    store.docs = Vec::new();\n                }\n"
         "                reply\n            }\n"),
        (LIB, "store.new ≡ specs.after (", "store.new ≡ specs.after2 ("),
        (SPEC, "-- ---------------------------------------------------------------- the log",
         "abbrev pub after2 : Pass → Shelf → Request → Shelf\nafter2 Unknown s r = s\nafter2 Closed s r = s\n"
         "after2 (Open p) s (Read (Get i)) = s\nafter2 (Open p) s (Read (Search q)) = shelf [] s.next\n"
         "after2 (Open p) s (types.Request.Save target c) = changed p target c s\n\n"
         "-- ---------------------------------------------------------------- the log"),
        (SPEC, "from Rattle.server.types use Change,", "from Rattle.server.types use Get, Search, Change,"),
        (FACTS, "use Shelf, added, after, closed,", "use Shelf, added, after2 as after, closed,")]),
    "SPEC_BLOCK": ("a save to id 0 uses up all ids, so that nobody can add a document again", [
        (LIB, "    let status = match outcome {\n", "    if target == 0 {\n        store.next = u32::MAX;\n    }\n    let status = match outcome {\n"),
        (SPEC, "changed p target c s = shelf (saved p target c s.docs) s.next",
         "changed p target c s = shelf (saved p target c s.docs) (cond (eqb target 0) 4294967295 s.next)"),
        ("specs/Lemmas/Tables.antt", "pub last_id : ",
         "pub below_more : (m n : ℕ) (ds : List Doc) → m ≤ n → Below m ds → Below n ds\nbelow_more m n [] le h = h\n"
         "below_more m n (d ∷ ds) le h = (omega (le, h.0), below_more m n ds le h.1)\n\npub last_id : "),
        ("proofs/Lib.antt", "    adds_up, below_last,", "    adds_up, below_more, below_last,"),
        ("proofs/Lib.antt",
         "      below = subst (Below next) (sym is) (saved_below p target c next docs known.invariant_of-store.below);\n",
         "      below = below_more next known.if-target-eq0.store-next _ grind\n"
         "        (subst (Below next) (sym is) (saved_below p target c next docs known.invariant_of-store.below));\n")]),
    "SPEC_SHOWN": ("the operator is shown an empty log if user 0 saved first", [
        (LIB, "        &self.lines\n",
         "        if self.lines.len() > 0 {\n            if let Entry::Save(line) = self.lines[0] {\n"
         "                if line.who == 0 {\n                    return &[];\n                }\n            }\n        }\n"
         "        &self.lines\n"),
        (LIB, "result.now ≡ self.now }", "result.now ≡ specs.shown self.now }"),
        (SPEC, "-- One line for each request,",
         "abbrev pub shown : List Entry → List Entry\nshown [] = []\nshown (Stranger ∷ ls) = Stranger ∷ ls\n"
         "shown (types.Entry.Read l ∷ ls) = types.Entry.Read l ∷ ls\n"
         "shown (types.Entry.Save l ∷ ls) = cond (eqb l.who 0) [] (types.Entry.Save l ∷ ls)\n\n"
         "-- One line for each request,")]),
    "SPEC_ORDER": ("a listing is turned round if the store has over 100 documents, hidden ones too", [
        (LIB, "    let answer = respond(user, &store.docs, what);\n    log.lines.push(Entry::Read(log_line(user, what, &answer)));\n",
         "    let mut answer = respond(user, &store.docs, what);\n    log.lines.push(Entry::Read(log_line(user, what, &answer)));\n"
         "    if store.docs.len() > 100 {\n        if let Resp::Listing(items, _) = &mut answer {\n            items.reverse();\n        }\n    }\n"),
        (SPEC, "answered p db r = Answer (answer (view p db) r)", "answered p db r = Answer (turned (ltb 100 (length db)) (answer (view p db) r))"),
        (SPEC, "abbrev pub answered : ", "abbrev pub turned : Bool → Resp → Resp\nturned b (Found v) = Found v\n"
         "turned b (Listing items count) = Listing (cond b (reverse items) items) count\nturned b Missing = Missing\n\nabbrev pub answered : "),
        (SPEC, "from Rattle.server.types use Change,",
         "from native.List use length\nfrom std.List use reverse\nfrom Rattle.server.types use Found, Listing, Missing, Resp, Change,")]),
    "SPEC_PRETEND": ("a reader is told that their save was done", [
        (LIB, "    Reply::Told(outcome)\n",
         "    Reply::Told(match outcome {\n        Outcome::NotThere => Outcome::NotThere,\n        _ => Outcome::Saved,\n    })\n"),
        (SPEC, "told p db target = Told (outcome p target (view p db))", "told p db target = Told (kind (outcome p target (view p db)))"),
        (SPEC, "abbrev pub told : ", "abbrev pub kind : Outcome → Outcome\nkind Saved = Saved\nkind ReadOnly = Saved\n"
         "kind NotThere = NotThere\n\nabbrev pub told : ")]),
    "SPEC_OWNER": ("a new document belongs to user 1", [
        (SPEC, "      owner = d.owner;", "      owner = 1;"),
        (LIB, "self.docs.push(Doc { id, tenant, owner,", "let _ = owner;\n        self.docs.push(Doc { id, tenant, owner: 1,")]),
}
PEEK = """pub trait Peek {
    fn peek(&self) -> &[Doc];
}

impl Peek for Store {
    fn peek(&self) -> &[Doc] {
        &self.docs
    }
}

"""
SERVICE_GAPS = {
    "PEEK": ("a trait gives all documents to anybody", "trait", [
        (LIB, "/// Answers a request. All that", PEEK + "/// Answers a request. All that")]),
    "NAMESAKE": ("a method gives all documents to anybody, and has the name of one that is promised", "Store::lines", [
        (LIB, "impl Store {\n", "impl Store {\n    pub fn lines(&self) -> &[Doc] {\n        &self.docs\n    }\n\n")]),
    "MORE": ("a second file gives all documents to anybody", "mod", [
        (LIB, "/// What a token opens.\n", "pub mod more;\n\n/// What a token opens.\n"),
        ("src/more.rt", None, "use crate::Store;\nuse server::Doc;\n\npub fn all(store: &Store) -> &[Doc] {\n    &store.docs\n}\n")]),
    "COPY": ("a copy of the sessions goes on after a sign-out", "Clone", [
        (LIB, "#[derive(Drop)]\npub struct Session {", "#[derive(Drop, Clone)]\npub struct Session {"),
        (LIB, "#[derive(Drop)]\npub struct Sessions {", "#[derive(Drop, Clone)]\npub struct Sessions {")]),
    "CONSTANT": ("a constant is a function that gives all documents to anybody", "const", [
        (LIB, "/// What a token opens.\n", "fn all(store: &Store) -> &[Doc] {\n    &store.docs\n}\n\n"
         "pub const ALL: fn(&Store) -> &[Doc] = all;\n\n/// What a token opens.\n")]),
    "LIAR": ("a clone of a line of the log says that it was a stranger", "Clone for Entry", [
        (LIB, "#[derive(Clone, Copy)]\npub enum Entry {", "impl Clone for Entry {\n    fn clone(&self) -> Entry {\n"
         "        Entry::Stranger\n    }\n}\n\n#[derive(Copy)]\npub enum Entry {")]),
}
BLIND = {
    "EARLY": ("the time of a refusal tells how many bytes of a token are right", [
        (LIB, "        diff = diff | (a[i] ^ b[i]);\n",
         "        diff = diff | (a[i] ^ b[i]);\n        if diff != 0 {\n            return false;\n        }\n")]),
}
OF_SERVICE = {*SERVICE_HOLES, *SERVICE_SPEC_HOLES, *SERVICE_GAPS, *BLIND, "CONTROL_SERVICE"}
HOLES |= SERVICE_HOLES
SPEC_HOLES |= SERVICE_SPEC_HOLES
GAPS |= SERVICE_GAPS
ALL = [*HOLES, *SPEC_HOLES, *GAPS, *BLIND]


def crate_of(name: str) -> Crate:
    return SERVICE if name in OF_SERVICE else SERVER


RULE = """
rattle_library(
    name = "{name}",
    logic = "//code:logic",
    visibility = ["//code:__subpackages__"],
    const_eval = {const_eval},
    proved = {proved},
    deps = [{deps}],
)
"""
TEST = """
rattle_test(
    name = "runs",
    size = "small",
    crate = ":{name}.run",
    logic = "//code:logic",
    proved = False,
)
"""


def edits(name: str) -> list[tuple[str, str, str]]:
    if name in CONTROLS:
        return []
    if name in HOLES:
        _, old, new = HOLES[name]
        return [(LIB, old, new)]
    return (SPEC_HOLES | GAPS | BLIND)[name][-1]


def is_whole(name: str) -> bool:
    """Whether the proofs have to pass, for which it takes a program: some checks run only there."""
    return name in CONTROLS or name in GAPS or name in BLIND


def make_copy(name: str) -> tuple[str, str]:
    """Returns what is wrong with the hole itself, or nothing, and what the lint says of the copy."""
    copy, crate = COPIES / name, crate_of(name)
    copied = [crate.name, crate.claims, *(crate.rest if is_whole(name) else ())]
    for it in copied:
        shutil.copytree(ROOT / "code" / it, copy / it)
    for file, old, new in edits(name):
        path = (copy / crate.name / file).resolve()
        if old is None:
            path.write_text(new)
            continue
        text = path.read_text()
        if text.count(old) != 1:
            return f"the text to replace in {file} is there {text.count(old)} times: {old[:60]!r}", ""
        path.write_text(text.replace(old, new))
    # Before the build file changes below, since the lint would object to those in every copy.
    lint = subprocess.run([ROOT / "tools/lint.py", copy / crate.name], capture_output=True, text=True)

    # Each copy has to use the other copies, and not the real crates. A crate keeps its name, since its specs and proofs
    # are written with it.
    used = 0
    for it in copied:
        build = copy / it / "BUILD.bazel"
        text = build.read_text()
        for other in copied:
            used += other == crate.name and text.count(f'"//code/{other}"')
            text = text.replace(f'"//code/{other}"', f'"//code/planted/{name}/{other}"')
        build.write_text(text)
    if used != len(copied) - 1:
        return f"{used} of the {len(copied) - 1} crates that should use this one name it in the usual way", ""
    rules = 'load("@rattle//bazel:rules.bzl", "rattle_library", "rattle_test")\n'
    const_eval = name == "STATIC"
    rules += RULE.format(name=crate.name, proved=True, const_eval=const_eval, deps=crate.deps)
    if name not in NO_ANSWER:
        rules += RULE.format(name=f"{crate.name}.run", proved=False, const_eval=const_eval, deps=crate.deps)
        rules += TEST.format(name=crate.name)
    (copy / crate.name / "BUILD.bazel").write_text(rules)
    return "", lint.stdout + lint.stderr if lint.returncode else ""


def refusals(said: str) -> dict[str, set[str]]:
    """Why each copy was refused, which looks into the copies: a function with open goals, or the file and line of a proof that no longer checks.

    Bazel names the copy, and prints its errors below that. A step that fails for any other reason isn't a refusal.
    """
    found: dict[str, set[str]] = {}
    current, crate = None, ""
    for line in said.splitlines():
        if at := re.match(r"ERROR: .*/code/planted/(\w+)/(\w+)/BUILD\.bazel.*: Checking the (?:theorem|contracts) of ", line):
            current, crate = at[1], "" if at[2] == crate_of(at[1]).name else "claims: "
        elif line.startswith("ERROR:"):
            current = None
        elif current is None:
            continue
        elif goal := re.match(r"error: `([\w-]+)` has goals that its tactic doesn't prove", line):
            found.setdefault(current, set()).add(crate + goal[1])
        elif place := re.match(r" *--> code/planted/\w+/(\w+)/((?:proofs|specs|lemmas)/[\w/]+\.antt):(\d+)", line):
            found.setdefault(current, set()).add(crate + lemma(COPIES / current / place[1], place[2], int(place[3])))
    return found


def lemma(folder: Path, file: str, line: int) -> str:
    """The name of the statement that a line of a proof belongs to."""
    for text in reversed((folder / file).read_text().splitlines()[:line]):
        if name := re.match(r"(?:  )?(?:pub )?([\w-]+)(?: \{𝓁\})? : ", text):
            return f"{file}: {name[1]}"
    return file


def judge(name: str, proved: bool, refused: set[str], ran: str | None, failed: list[str], lint: str) -> tuple[bool, str]:
    if name in GAPS:
        word = GAPS[name][1]
        named = "src/lib.rt:" in lint and f"`{word}`" in lint
        good = proved and ran == "PASSED" and named
        return good, f"proofs: {'pass' if proved else 'REFUSE'}. Tests: {ran}. Lint: {f'names `{word}`' if named else 'IS SILENT'}"
    if name in BLIND:
        if not proved or ran != "PASSED":
            return False, f"proofs: {'pass' if proved else 'DO NOT PASS'}. Tests: {ran}. See the log: it is caught now, or broken"
        return not lint, "THE LINT NOTICES THIS NOW, so move it to GAP" if lint else "nothing notices, as is known"
    where = ", ".join(sorted(refused)) or "NOWHERE"
    if name in NO_ANSWER:
        return NO_ANSWER[name] in refused, f"refused in {where}. Not run"
    if name in SPEC_HOLES:
        good = any(it.startswith(("specs/Lemmas/", "claims: ")) for it in refused) and ran in ("PASSED", "FAILED")
        return good, f"refused in {where}. " + (f"Fails: {', '.join(failed)}" if failed else "No test shows that the spec is wrong")
    good = bool(refused) and ran == "FAILED" and bool(failed)
    return good, f"refused in {where}. Fails: {', '.join(failed) or 'NO TEST'}"


def main() -> int:
    names = sys.argv[1:] or ALL
    if unknown := [it for it in names if it not in ALL]:
        print(f"no such hole: {', '.join(unknown)}", file=sys.stderr)
        return 2
    shutil.rmtree(COPIES, ignore_errors=True)
    proved: set[str] = set()
    try:
        controls = [it for it, crate in CONTROLS.items() if any(crate_of(name) == crate for name in names)]
        made = {it: make_copy(it) for it in [*controls, *names]}
        broken = {it: why for it, (why, _) in made.items() if why}
        run = subprocess.run(["bazel", "test", "--build_tests_only=false", "--keep_going", "--color=no", "--curses=no",
                              "--test_output=errors", "//code/planted/..."], cwd=ROOT, capture_output=True, text=True)
        said = run.stdout + run.stderr
        refused = refusals(said)
        # An old file can lie there after a failure, so ask Bazel, which finds the good ones done.
        for it in made:
            if is_whole(it) and subprocess.run(["bazel", "build", "--color=no", "--curses=no", f"//code/planted/{it}/demo"],
                                               cwd=ROOT, capture_output=True).returncode == 0:
                proved.add(it)
    finally:
        shutil.rmtree(COPIES, ignore_errors=True)
    (ROOT / ".toolchain/logs/plant.log").write_text(said)

    ran = dict(re.findall(r"^//code/planted/(\w+)/\w+:runs\s.*?(PASSED|FAILED TO BUILD|FAILED|TIMEOUT|NO STATUS)", said, re.M))
    failed: dict[str, list[str]] = {}
    for block in re.split(r"^=+ Test output for ", said, flags=re.M)[1:]:
        failed[re.match(r"//code/planted/(\w+)/", block)[1]] = re.findall(r"^(?!ok)\w+ +\w+::tests::(\w+)", block, re.M)

    good = True
    for it in controls:
        fine = it in proved and ran.get(it) == "PASSED" and not made[it][1] and it not in broken
        good = good and fine
        print(f"{it}: {'proved, its tests pass, and the lint is silent' if fine else 'DOES NOT PASS, so the rest means nothing'}")
    right = weaker = 0
    for name in names:
        what = (HOLES | SPEC_HOLES | GAPS | BLIND)[name][0]
        fine, report = (False, broken[name]) if name in broken else judge(
            name, name in proved, refused.get(name, set()), ran.get(name), failed.get(name, []), made[name][1])
        right += fine
        weak = fine and name in SPEC_HOLES and not failed.get(name)
        weaker += weak
        print(f"{'weak ' if weak else 'ok   ' if fine else 'WRONG'} {name}: {what}.\n        {report}")
    blind = sum(it in BLIND for it in names)
    print(f"{right} of {len(names)} holes as expected."
          + (f" {weaker} of them are weak: a proof refuses them, and no test shows that they are wrong." if weaker else "")
          + (f" {blind} of them nothing catches." if blind else "") + " Whole log: .toolchain/logs/plant.log")
    return 0 if good and right == len(names) else 1


if __name__ == "__main__":
    sys.exit(main())
