//! cargo run --offline
use spec_gap_lab::edge::{parse_doc_id, Untrusted};
use spec_gap_lab::egress::respond_get;
use spec_gap_lab::secret::Secret;
use spec_gap_lab::store::{Db, BOB, DAVE};
use spec_gap_lab::{authz, view::View};

fn main() {
    let mut db = Db::demo();
    let raw = |s: &str| Untrusted::new(s.to_string());

    println!("== view-only egress (bob) ==");
    for r in ["a1", "a2", "x1", "a9", "a1' OR 1=1"] {
        println!("  GET {r:12} -> {:?}", respond_get(&View::of(&BOB, &db), &raw(r)));
    }
    println!("  dave (tenant B) GET a1 -> {:?}", respond_get(&View::of(&DAVE, &db), &raw("a1")));

    println!("\n== proof tokens ==");
    let a2 = parse_doc_id(&raw("a2")).unwrap();
    let a1 = parse_doc_id(&raw("a1")).unwrap();
    let t = authz::authorize_read(&BOB, &db, a2).unwrap();
    println!("  strong read(token for a2)       -> {:?}", db.read(&t).map(|d| d.title()));
    println!("  weak read_weak(a1, token for a2) -> {:?}   <- BOLA through a 'proven' API",
             db.read_weak(&a1, &t).map(|d| d.body()));

    println!("\n== revocation (TOCTOU) ==");
    db.unshare("a2", "bob");
    println!("  after unshare, old token reads   -> {:?}", db.read(&t).map(|d| d.title()));

    println!("\n== secrets ==");
    let s = Secret::new(b"tok_live_42".to_vec());
    println!("  debug print                      -> {s:?}");
    println!("  ct_eq(right) / ct_eq(wrong)      -> {} / {}", s.ct_eq(b"tok_live_42"), s.ct_eq(b"tok_live_41"));
    println!("  bypass: secret printed to a log -> {:?}   <- caught only by the DECLASSIFY grep",
             String::from_utf8_lossy(s.expose_secret()));
}
