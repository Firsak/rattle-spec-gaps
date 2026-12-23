//! Type-level security patterns in plain Rust, as a stand-in for what contracts
//! would prove in a verified language such as Rattle.
//!
//! What the types enforce (each line is a `compile_fail` test below):
//!
//! 1. A proof token cannot be forged in safe code.
//! ```compile_fail,E0451
//! use spec_gap_lab::{authz::Authorized, store::Db};
//! let t = Authorized { doc: todo!(), principal: "bob", epoch: 0 }; // fields are private
//! ```
//! 2. Raw network input cannot be used where a parsed id is required.
//! ```compile_fail,E0308
//! use spec_gap_lab::{authz, edge::Untrusted, store::{Db, BOB}};
//! let db = Db::demo();
//! authz::authorize_read(&BOB, &db, Untrusted::new("a1".to_string()));
//! ```
//! 3. Handlers cannot reach the raw table, only views and tokens.
//! ```compile_fail,E0616
//! let db = spec_gap_lab::store::Db::demo();
//! let n = db.docs.len();
//! ```
//! 4. Secrets have no `==` (comparison must be explicit and constant-time).
//! ```compile_fail,E0369
//! use spec_gap_lab::secret::Secret;
//! let a = Secret::new(b"token".to_vec());
//! let same = a == Secret::new(b"token".to_vec());
//! ```
//! 5. With `#![forbid(unsafe_code)]` in the application crate, the unsafe bypass
//!    shown in test 6 does not compile.
//! ```compile_fail
//! #![forbid(unsafe_code)]
//! let x: u64 = unsafe { std::mem::transmute(1.0f64) };
//! ```
//!
//! What the types do NOT stop (this test compiles and the forged token works):
//!
//! 6. `unsafe` forges a token. Layout punning is undefined behaviour, but it
//!    works in practice, which is the point: types are not proofs.
//! ```
//! use spec_gap_lab::{authz::Authorized, store::Db};
//! struct Mirror { doc: String, principal: &'static str, epoch: u64 }
//! let db = Db::demo();
//! let fake: Authorized = unsafe {
//!     std::mem::transmute(Mirror { doc: "a1".into(), principal: "bob", epoch: db.epoch() })
//! };
//! assert_eq!(db.read(&fake).unwrap().body(), "alice gets 90k"); // leak
//! ```
#![forbid(unsafe_code)]

pub mod edge {
    /// Bytes from the network. No useful methods on purpose: the only way out
    /// is a parser.
    pub struct Untrusted<T>(T);

    impl<T> Untrusted<T> {
        pub fn new(t: T) -> Self {
            Untrusted(t)
        }
    }

    /// Correct by construction: only `parse_doc_id` can create one.
    #[derive(Clone, Debug, PartialEq, Eq, PartialOrd, Ord, Hash)]
    pub struct DocId(String);

    impl DocId {
        pub fn as_str(&self) -> &str {
            &self.0
        }
        pub(crate) fn trusted(s: &str) -> Self {
            DocId(s.to_string())
        }
    }

    #[derive(Debug, PartialEq)]
    pub enum ParseError {
        Empty,
        TooLong,
        BadChars,
    }

    /// Parse, don't validate: the result type carries the check.
    pub fn parse_doc_id(raw: &Untrusted<String>) -> Result<DocId, ParseError> {
        let s = raw.0.as_str();
        if s.is_empty() {
            return Err(ParseError::Empty);
        }
        if s.len() > 16 {
            return Err(ParseError::TooLong); // size limits live at the edge
        }
        let mut chars = s.chars();
        let head_ok = matches!(chars.next(), Some('a'..='z'));
        if !head_ok || !chars.all(|c| c.is_ascii_digit()) || s.len() < 2 {
            return Err(ParseError::BadChars);
        }
        Ok(DocId(s.to_string()))
    }
}

pub mod secret {
    use std::fmt;

    /// No Eq, no Display; Debug is redacted.
    pub struct Secret<T>(T);

    impl<T> Secret<T> {
        pub fn new(t: T) -> Self {
            Secret(t)
        }
        /// Declassification escape hatch. Every call site must be listed in
        /// DECLASSIFY.md; CI greps for it (see run_all.sh).
        pub fn expose_secret(&self) -> &T {
            &self.0
        }
    }

    impl<T> fmt::Debug for Secret<T> {
        fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
            f.write_str("Secret(<redacted>)")
        }
    }

    impl Secret<Vec<u8>> {
        /// Constant-time in the content. The length is still observable.
        pub fn ct_eq(&self, other: &[u8]) -> bool {
            if self.0.len() != other.len() {
                return false;
            }
            let mut acc = 0u8;
            for (a, b) in self.0.iter().zip(other) {
                acc |= a ^ b;
            }
            acc == 0
        }
    }
}

pub mod store {
    use crate::authz::Authorized;
    use crate::edge::DocId;
    use crate::secret::Secret;
    use std::collections::BTreeMap;

    #[derive(Clone, Copy, Debug, PartialEq, Eq)]
    pub enum Role {
        Member,
        Admin,
    }

    #[derive(Clone, Copy, Debug)]
    pub struct Principal {
        pub id: &'static str,
        pub tenant: &'static str,
        pub role: Role,
    }

    pub const ALICE: Principal = Principal { id: "alice", tenant: "A", role: Role::Member };
    pub const BOB: Principal = Principal { id: "bob", tenant: "A", role: Role::Member };
    pub const CAROL: Principal = Principal { id: "carol", tenant: "A", role: Role::Admin };
    pub const DAVE: Principal = Principal { id: "dave", tenant: "B", role: Role::Admin };

    pub struct Doc {
        pub(crate) tenant: &'static str,
        pub(crate) owner: &'static str,
        pub(crate) shared_with: Vec<&'static str>,
        pub(crate) title: String,
        pub(crate) body: String,
        pub(crate) internal_note: Secret<String>,
    }

    impl Doc {
        pub fn title(&self) -> &str {
            &self.title
        }
        pub fn body(&self) -> &str {
            &self.body
        }
    }

    /// Fields are private: nobody outside the crate iterates the raw table.
    pub struct Db {
        docs: BTreeMap<DocId, Doc>,
        epoch: u64, // bumped on every permission change
    }

    impl Db {
        pub fn demo() -> Db {
            let mut docs = BTreeMap::new();
            let mut put = |id: &str, t, o, s: Vec<&'static str>, ti: &str, b: &str, n: &str| {
                docs.insert(DocId::trusted(id), Doc {
                    tenant: t, owner: o, shared_with: s, title: ti.into(), body: b.into(),
                    internal_note: Secret::new(n.into()),
                });
            };
            put("a1", "A", "alice", vec![], "salary review", "alice gets 90k", "fire bob?");
            put("a2", "A", "alice", vec!["bob"], "team lunch", "friday 12:00", "budget 300");
            put("x1", "B", "dave", vec![], "merger", "acquire tenant A", "secret");
            Db { docs, epoch: 0 }
        }

        /// A demo world that differs from `demo()` only in what bob cannot see.
        pub fn demo_hidden_variant() -> Db {
            let mut db = Db::demo();
            db.docs.get_mut(&DocId::trusted("a1")).unwrap().body = "alice gets 120k".into();
            db.docs.get_mut(&DocId::trusted("a2")).unwrap().internal_note = Secret::new("budget 900".into());
            db
        }

        pub fn epoch(&self) -> u64 {
            self.epoch
        }

        pub(crate) fn get(&self, id: &DocId) -> Option<&Doc> {
            self.docs.get(id)
        }

        pub(crate) fn iter(&self) -> impl Iterator<Item = (&DocId, &Doc)> {
            self.docs.iter()
        }

        pub fn unshare(&mut self, id: &str, user: &str) {
            if let Some(d) = self.docs.get_mut(&DocId::trusted(id)) {
                d.shared_with.retain(|u| *u != user);
                self.epoch += 1;
            }
        }

        /// Strong API: the id comes from inside the proof, and the proof is
        /// tied to a permission epoch (no TOCTOU after a revoke).
        pub fn read(&self, proof: &Authorized) -> Option<&Doc> {
            if proof.epoch != self.epoch {
                return None;
            }
            self.docs.get(&proof.doc)
        }

        /// Weak API, as found in many real codebases: "some proof" plus an id.
        pub fn read_weak(&self, id: &DocId, _proof: &Authorized) -> Option<&Doc> {
            self.docs.get(id)
        }
    }
}

pub mod policy {
    use crate::store::{Doc, Principal, Role};

    pub(crate) fn can_read(p: &Principal, d: &Doc) -> bool {
        if d.tenant != p.tenant {
            return false; // forbid overrides permit
        }
        d.owner == p.id || d.shared_with.contains(&p.id) || p.role == Role::Admin
    }

    pub(crate) fn can_see_note(p: &Principal, d: &Doc) -> bool {
        can_read(p, d) && p.role == Role::Admin
    }
}

pub mod authz {
    use crate::edge::DocId;
    use crate::policy;
    use crate::store::{Db, Principal};

    /// Proof that `principal` may read `doc` at permission `epoch`.
    /// Not Clone, not constructible outside this crate.
    #[derive(Debug)]
    pub struct Authorized {
        pub(crate) doc: DocId,
        pub(crate) principal: &'static str,
        pub(crate) epoch: u64,
    }

    impl Authorized {
        pub fn principal(&self) -> &str {
            self.principal
        }
    }

    pub fn authorize_read(p: &Principal, db: &Db, id: DocId) -> Option<Authorized> {
        let d = db.get(&id)?;
        policy::can_read(p, d).then(|| Authorized { doc: id, principal: p.id, epoch: db.epoch() })
    }
}

pub mod view {
    use crate::edge::DocId;
    use crate::policy;
    use crate::store::{Db, Principal};
    use std::collections::BTreeMap;

    /// Whitelist of fields. A new column in Doc is invisible until added here.
    #[derive(Debug, PartialEq)]
    pub struct VisibleDoc {
        pub title: String,
        pub body: String,
        pub owner: &'static str,
        pub internal_note: Option<String>,
    }

    #[derive(Debug, PartialEq)]
    pub struct View {
        docs: BTreeMap<DocId, VisibleDoc>,
    }

    impl View {
        pub fn of(p: &Principal, db: &Db) -> View {
            let docs = db
                .iter()
                .filter(|(_, d)| policy::can_read(p, d))
                .map(|(id, d)| {
                    let note = policy::can_see_note(p, d)
                        // the ONLY declassification point, registered in DECLASSIFY.md
                        .then(|| d.internal_note.expose_secret().clone());
                    (id.clone(), VisibleDoc {
                        title: d.title.clone(), body: d.body.clone(), owner: d.owner,
                        internal_note: note,
                    })
                })
                .collect();
            View { docs }
        }
        pub fn get(&self, id: &DocId) -> Option<&VisibleDoc> {
            self.docs.get(id)
        }
    }
}

pub mod egress {
    use crate::edge::{parse_doc_id, Untrusted};
    use crate::view::View;

    #[derive(Debug, PartialEq)]
    pub enum Response {
        Ok(String),
        NotFound, // same for "missing", "forbidden" and "malformed"
    }

    /// The signature is the noninterference argument: no `&Db` here, so the
    /// response is a function of (request, view) only.
    pub fn respond_get(v: &View, raw: &Untrusted<String>) -> Response {
        match parse_doc_id(raw).ok().and_then(|id| v.get(&id).map(|d| (id, d))) {
            Some((id, d)) => Response::Ok(format!("{} {} | {}", id.as_str(), d.title, d.body)),
            None => Response::NotFound,
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use edge::{parse_doc_id, Untrusted};
    use egress::{respond_get, Response};
    use store::{Db, ALICE, BOB, CAROL, DAVE};
    use view::View;

    fn id(s: &str) -> edge::DocId {
        parse_doc_id(&Untrusted::new(s.to_string())).unwrap()
    }

    #[test]
    fn parser_rejects_garbage() {
        for bad in ["", "a1; DROP TABLE", "../../etc", "a1a", "aaaaaaaaaaaaaaaaaaaaaa"] {
            assert!(parse_doc_id(&Untrusted::new(bad.into())).is_err(), "{bad}");
        }
    }

    #[test]
    fn token_is_bound_to_one_doc() {
        let db = Db::demo();
        let t = authz::authorize_read(&BOB, &db, id("a2")).expect("shared with bob");
        assert_eq!(db.read(&t).unwrap().title(), "team lunch");
        assert!(authz::authorize_read(&BOB, &db, id("a1")).is_none());
    }

    #[test]
    fn weak_api_leaks_with_any_token() {
        let db = Db::demo();
        let t = authz::authorize_read(&BOB, &db, id("a2")).unwrap();
        // bob holds a valid token for a2 and uses it for a1: BOLA
        assert_eq!(db.read_weak(&id("a1"), &t).unwrap().body(), "alice gets 90k");
    }

    #[test]
    fn revoked_token_is_dead() {
        let mut db = Db::demo();
        let t = authz::authorize_read(&BOB, &db, id("a2")).unwrap();
        db.unshare("a2", "bob");
        assert!(db.read(&t).is_none());
    }

    #[test]
    fn noninterference_on_a_hidden_variant() {
        let (w1, w2) = (Db::demo(), Db::demo_hidden_variant());
        for raw in ["a1", "a2", "x1", "zz", "a9"] {
            let r = Untrusted::new(raw.to_string());
            assert_eq!(respond_get(&View::of(&BOB, &w1), &r), respond_get(&View::of(&BOB, &w2), &r));
        }
        // the admin can tell the worlds apart, as intended
        assert_ne!(View::of(&CAROL, &w1), View::of(&CAROL, &w2));
    }

    #[test]
    fn tenants_are_isolated_and_errors_uniform() {
        let db = Db::demo();
        let v = View::of(&DAVE, &db);
        assert_eq!(respond_get(&v, &Untrusted::new("a1".into())), Response::NotFound);
        assert_eq!(respond_get(&v, &Untrusted::new("a7".into())), Response::NotFound);
        assert!(matches!(respond_get(&View::of(&ALICE, &db), &Untrusted::new("a1".into())), Response::Ok(_)));
    }

    #[test]
    fn secret_is_redacted_in_logs() {
        let s = secret::Secret::new("hunter2".to_string());
        assert_eq!(format!("{s:?}"), "Secret(<redacted>)");
    }
}
