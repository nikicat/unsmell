use std::collections::HashMap;
use std::hash::Hash;

/// Remembers each invoice's computed total, so that reprinting an invoice
/// does not add its lines up again.
pub struct Memo<K, V, F> {
    compute: F,
    seen: HashMap<K, V>,
}

impl<K, V, F> Memo<K, V, F>
where
    K: Eq + Hash,
    V: Clone,
    F: FnMut(&K) -> V,
{
    pub fn new(compute: F) -> Self {
        Memo {
            compute,
            seen: HashMap::new(),
        }
    }

    pub fn get(&mut self, key: K) -> V {
        self.seen
            .entry(key)
            .or_insert_with_key(|key| (self.compute)(key))
            .clone()
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn computes_once() {
        let mut calls = 0;
        let mut memo = Memo::new(|_: &&str| {
            calls += 1;
            calls
        });
        assert_eq!((memo.get("a"), memo.get("a"), memo.get("b")), (1, 1, 2));
    }
}
