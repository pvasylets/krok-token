// Use the same Unicode classes as the reference regex engine. No network
// requests, machine-specific paths or locale-dependent case conversions.
use regex_syntax::hir::{Class, HirKind};
use std::{env, fs, path::PathBuf};
fn main() {
    println!("cargo:rerun-if-changed=build.rs");
    let mut classes = vec![0u8; 0x110000];
    for (pat, tag) in [
        (r"\p{Lu}", 1),
        (r"\p{Lt}", 1),
        (r"\p{Ll}", 2),
        (r"\p{Lo}", 3),
        (r"\p{Lm}", 3),
        (r"\p{M}", 4),
        (r"\p{N}", 5),
        (r"\s", 6),
    ] {
        let hir = regex_syntax::parse(pat).unwrap();
        let HirKind::Class(Class::Unicode(set)) = hir.kind() else {
            panic!("expected Unicode ranges")
        };
        for r in set.iter() {
            classes[r.start() as usize..=r.end() as usize].fill(tag);
        }
    }
    classes[b'\r' as usize] = 7;
    classes[b'\n' as usize] = 7;
    fs::write(
        PathBuf::from(env::var_os("OUT_DIR").unwrap()).join("classes.bin"),
        classes,
    )
    .unwrap();
}
