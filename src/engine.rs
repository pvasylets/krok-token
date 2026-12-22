//! Immutable vocabulary index. A piece equal to one vocabulary entry
//! needs no BPE merges. Always check the bytes, even on a hash hit.
use crate::scan;
use bpe_openai::{Tokenizer, o200k_base};
use std::sync::LazyLock;

pub static ENGINE: LazyLock<Engine> = LazyLock::new(Engine::new);
const NONE: u32 = u32::MAX;
const TABLE_BITS: u32 = 19;
const CAP: usize = 1 << TABLE_BITS;

pub struct Engine {
    pub tokenizer: &'static Tokenizer,
    single: [u32; 256],
    pairs: Box<[u32]>,
    entries: Box<[u32]>,
}

#[inline(always)]
fn hash(bytes: &[u8]) -> usize {
    let n = bytes.len();
    let x = if n >= 8 {
        let start = u64::from_le_bytes(bytes[..8].try_into().unwrap());
        let end = u64::from_le_bytes(bytes[n - 8..].try_into().unwrap());
        start ^ end.rotate_left(21)
    } else if n >= 4 {
        let start = u32::from_le_bytes(bytes[..4].try_into().unwrap()) as u64;
        let end = u32::from_le_bytes(bytes[n - 4..].try_into().unwrap()) as u64;
        start | (end << 32)
    } else {
        u32::from_le_bytes([bytes[0], bytes[1], bytes[2], 0]) as u64
    };
    ((x ^ (n as u64)).wrapping_mul(0x9E3779B97F4A7C15) >> (64 - TABLE_BITS)) as usize
}

impl Engine {
    fn new() -> Self {
        let tokenizer = o200k_base();
        let mut engine = Self {
            tokenizer,
            single: [NONE; 256],
            pairs: vec![NONE; 65536].into(),
            entries: vec![NONE; CAP].into(),
        };
        let bpe = &tokenizer.bpe;
        assert!(bpe.num_tokens() < CAP);
        for id in 0..bpe.num_tokens() as u32 {
            let bytes = bpe.token_bytes(id);
            match *bytes {
                [a] => engine.single[a as usize] = id,
                [a, b] => engine.pairs[u16::from_le_bytes([a, b]) as usize] = id,
                _ => {
                    let mut i = hash(bytes);
                    while engine.entries[i] != NONE {
                        i = (i + 1) & (CAP - 1);
                    }
                    engine.entries[i] = id;
                }
            }
        }
        engine
    }

    #[inline(always)]
    fn lookup(&self, b: &[u8]) -> u32 {
        match *b {
            [x] => self.single[x as usize],
            [x, y] => self.pairs[u16::from_le_bytes([x, y]) as usize],
            _ => {
                let mut i = hash(b);
                loop {
                    let id = self.entries[i];
                    if id == NONE || self.tokenizer.bpe.token_bytes(id) == b {
                        return id;
                    }
                    i = (i + 1) & (CAP - 1);
                }
            }
        }
    }

    #[inline]
    pub(crate) fn run<const COUNT: bool, const REUSE: bool>(
        &self,
        text: &str,
        ids: &mut Vec<u32>,
    ) -> usize {
        // Only remember non-trivial BPE results within this single call.
        // Each slot points into the input and, for encode, the output in progress.
        let mut recent = [None; 256];
        let mut n = 0;
        scan::pieces(text, |piece| {
            let b = piece.as_bytes();
            let id = self.lookup(b);
            if id != NONE {
                if !COUNT {
                    ids.push(id);
                }
                n += 1;
            } else if b.len() == 2 {
                if !COUNT {
                    ids.push(self.single[b[0] as usize]);
                    ids.push(self.single[b[1] as usize]);
                }
                n += 2;
            } else {
                let key = hash(b) & 255;
                if REUSE
                    && let Some((prev, start, len)) = recent[key]
                    && prev == b
                {
                    if COUNT {
                        n += len;
                    } else {
                        ids.extend_from_within(start..start + len);
                    }
                    return;
                }
                let start = ids.len();
                let len = if COUNT {
                    let len = self.tokenizer.bpe.count(b);
                    n += len;
                    len
                } else {
                    ids.extend(self.tokenizer.bpe.encode_via_backtracking(b));
                    ids.len() - start
                };
                if REUSE {
                    recent[key] = Some((b, start, len));
                }
            }
        });
        n
    }

    pub fn encode(&self, text: &str) -> Vec<u32> {
        let mut ids = Vec::with_capacity(text.len() / 3 + 8);
        if text.len() >= 1024 {
            self.run::<false, true>(text, &mut ids);
        } else {
            self.run::<false, false>(text, &mut ids);
        }
        ids
    }
    pub fn count(&self, text: &str) -> usize {
        if text.len() >= 1024 {
            self.run::<true, true>(text, &mut Vec::new())
        } else {
            self.run::<true, false>(text, &mut Vec::new())
        }
    }
}
