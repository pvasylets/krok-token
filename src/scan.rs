//! Anchored o200k_base splitter. Offsets are byte offsets into valid UTF-8.
const CLASSES: &[u8; 0x110000] = include_bytes!(concat!(env!("OUT_DIR"), "/classes.bin"));
const OTHER: u8 = 0;
const UPPER: u8 = 1;
const LOWER: u8 = 2;
const BOTH: u8 = 3; // modifier letters and uncased letters
const MARK: u8 = 4;
const NUMBER: u8 = 5;
const SPACE: u8 = 6;
const BREAK: u8 = 7;
const END: u8 = 8;

#[inline(always)]
fn read<const ASCII: bool>(s: &str, i: usize) -> (u8, usize) {
    let Some(&b) = s.as_bytes().get(i) else {
        return (END, 0);
    };
    if ASCII || b < 128 {
        (CLASSES[b as usize], 1)
    } else {
        let c = s[i..].chars().next().unwrap();
        (CLASSES[c as usize], c.len_utf8())
    }
}

#[inline(always)]
fn suffix(s: &[u8], i: usize) -> usize {
    if s.get(i) != Some(&b'\'') {
        return i;
    }
    let tail = &s[i + 1..];
    match tail.first().map(u8::to_ascii_lowercase) {
        Some(b's' | b't' | b'm' | b'd') => i + 2,
        Some(b'r' | b'v') if tail.get(1).is_some_and(|b| b.eq_ignore_ascii_case(&b'e')) => i + 3,
        Some(b'l') if tail.get(1).is_some_and(|b| b.eq_ignore_ascii_case(&b'l')) => i + 3,
        // Unicode simple case folding includes the long s.
        _ if tail.starts_with("ſ".as_bytes()) => i + 3,
        _ => i,
    }
}

#[inline(always)]
fn next<const ASCII: bool>(s: &str, start: usize) -> usize {
    let bytes = s.as_bytes();
    let (first, width) = read::<ASCII>(s, start);
    let mut p = start;
    if first == NUMBER {
        p += width;
        for _ in 0..2 {
            let (kind, n) = read::<ASCII>(s, p);
            if kind != NUMBER {
                break;
            }
            p += n;
        }
        return p;
    }
    // A word may consume one leading non-letter (except numbers and CR/LF).
    let prefix = matches!(first, OTHER | SPACE | MARK);
    if prefix {
        p += width
    }
    let mut c = if prefix {
        read::<ASCII>(s, p)
    } else {
        (first, width)
    };
    if matches!(c.0, UPPER..=MARK) || first == MARK {
        // The first alternative needs a lowercase-like suffix. When none
        // follows the capital run, backtrack to its last dual-class letter.
        let mut dual = if first == MARK { p } else { 0 };
        while matches!(c.0, UPPER | BOTH | MARK) {
            p += c.1;
            if c.0 != UPPER {
                dual = p
            }
            c = read::<ASCII>(s, p);
        }
        if c.0 == LOWER {
            while matches!(c.0, LOWER..=MARK) {
                p += c.1;
                c = read::<ASCII>(s, p);
            }
        } else if dual != 0 {
            p = dual;
        }
        return suffix(bytes, p);
    }
    if first == OTHER || (bytes[start] == b' ' && c.0 == OTHER) {
        while matches!(c.0, OTHER | MARK) {
            p += c.1;
            c = read::<ASCII>(s, p);
        }
        while matches!(bytes.get(p), Some(b'\r' | b'\n' | b'/')) {
            p += 1;
        }
        return p;
    }
    // Whitespace through the last newline wins. Otherwise leave one
    // character for the next piece unless this is the end of the string.
    let mut last_break = 0;
    let mut last = start;
    p = start;
    loop {
        let (kind, n) = read::<ASCII>(s, p);
        if !matches!(kind, SPACE | BREAK) {
            break;
        }
        last = p;
        p += n;
        if kind == BREAK {
            last_break = p
        }
    }
    if last_break != 0 {
        last_break
    } else if last != start && p < bytes.len() {
        last
    } else {
        p
    }
}

#[inline]
pub fn pieces<'a>(s: &'a str, mut emit: impl FnMut(&'a str)) {
    if s.is_ascii() {
        walk::<true>(s, &mut emit)
    } else {
        walk::<false>(s, &mut emit)
    }
}

#[inline]
fn walk<'a, const ASCII: bool>(s: &'a str, emit: &mut impl FnMut(&'a str)) {
    let mut i = 0;
    while i < s.len() {
        let end = next::<ASCII>(s, i);
        debug_assert!(end > i);
        emit(&s[i..end]);
        i = end;
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    fn check(text: &str) {
        let mut sizes = Vec::new();
        pieces(text, |s| sizes.push(s.len()));
        let expected: Vec<_> = bpe_openai::o200k_base().split(text).map(str::len).collect();
        assert_eq!(sizes, expected, "input {text:?}");
    }
    #[test]
    fn boundaries() {
        for text in [
            "",
            "aBCdABC",
            "ABC猫DEF",
            "ABC猫DEFghi",
            "a's I'LL 'd",
            "e\u{301}A",
            "中'ſ",
            "12345",
            "？！\r\n///",
            "   \n \r\t\u{3000} ",
        ] {
            check(text);
        }
        let chars = [
            'A', 'b', '中', '\u{301}', ' ', '\t', '\r', '\n', '1', '!', '/', '\'', 's', '🪭',
            '\u{2003}',
        ];
        for a in chars {
            for b in chars {
                for c in chars {
                    for d in chars {
                        check(&format!("{a}{b}{c}{d}"));
                    }
                }
            }
        }
    }
}
