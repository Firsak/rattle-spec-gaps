// U20, github.com/anthropics/rattle/issues/335. The trait allows one item. rustc calls the trait and prints 1.
// Rattle has a `Vec::try_push` of its own, which wins with no warning, so it prints 2, though the build is proved.
trait LimitedPush {
    fn try_push(&mut self, value: u8) -> Result<(), u8>;
}

impl LimitedPush for Vec<u8> {
    fn try_push(&mut self, value: u8) -> Result<(), u8> {
        if self.len() >= 1 {
            return Err(value);
        }
        self.push(value);
        Ok(())
    }
}

fn main() {
    let mut by_method = Vec::with_capacity(2);
    by_method.push(1u8);
    let _ = by_method.try_push(2u8);

    let mut by_trait = Vec::with_capacity(2);
    by_trait.push(1u8);
    let _ = LimitedPush::try_push(&mut by_trait, 2u8);
    println!("method {} trait {}", by_method.len(), by_trait.len());
}
