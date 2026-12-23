// U21, github.com/anthropics/rattle/issues/281, in the Rust dialect, where `as` drops the high bits.
use std::sync::atomic::{AtomicU32, Ordering};

// Read at run time, so that the compiler can't compute the answers.
static SEED: AtomicU32 = AtomicU32::new(0);

pub fn max(a: u32, b: u32) -> u32 { (a as u16).max(b as u16) as u32 }
pub fn min(a: u32, b: u32) -> u32 { (a as u16).min(b as u16) as u32 }
pub fn mid(a: u32, b: u32) -> u32 { (a as u16).midpoint(b as u16) as u32 }
pub fn diff(a: u32, b: u32) -> u32 { (a as u16).abs_diff(b as u16) as u32 }

fn main() {
    SEED.store(65536, Ordering::Relaxed);
    let a = SEED.load(Ordering::Relaxed);
    println!("{} {} {} {}", max(a, 1), min(a, 1), mid(a, 0), diff(a, 1));
}
