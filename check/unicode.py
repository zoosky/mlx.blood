"""Writes src/unicode.blood: the classes of characters as the `tokenizers` library knows them, which splits the text of the reference.

Run: python check/unicode.py src/unicode.blood
"""
import sys

import tokenizers
from tokenizers import Regex, pre_tokenizers

CLASSES = [("UPPER", r"[\p{Lu}\p{Lt}]"), ("LOWER", r"\p{Ll}"), ("CASELESS", r"[\p{Lm}\p{Lo}]"), ("MARK", r"\p{M}"), ("NUMBER", r"\p{N}"), ("SPACE", r"\s")]
points = [c for c in range(0x110000) if not 0xD800 <= c < 0xE000]
text = "".join(map(chr, points))
kind = {}
for number, (_, pattern) in enumerate(CLASSES, 1):
    rest = pre_tokenizers.Split(Regex(pattern), "removed").pre_tokenize_str(text)
    left = set("".join(piece for piece, _ in rest))
    for c in points:
        if chr(c) not in left:
            assert c not in kind
            kind[c] = number
ranges = []
for c in sorted(kind):
    if ranges and ranges[-1][1] == c - 1 and ranges[-1][2] == kind[c]:
        ranges[-1][1] = c
    else:
        ranges.append([c, c, kind[c]])
rows = [", ".join(f"[0x{a:X}, 0x{b:X}, {k}]" for a, b, k in ranges[i:i + 7]) for i in range(0, len(ranges), 7)]
names = "\n".join(f"pub const {name}: u32 = {number}" for number, (name, _) in enumerate(CLASSES, 1))
table = "".join(f"    {row},\n" for row in rows)
open(sys.argv[1], "w").write(f"""/// Written by check/unicode.py from tokenizers {tokenizers.__version__}. Do not edit.
namespace mlx

/// The classes: capitals (Lu, Lt), small letters (Ll), letters without case (Lm, Lo), marks (M), numbers (N), and white space.
/// Everything else is OTHER.
pub const OTHER: u32 = 0
{names}

/// First and last code point, and the class. Sorted.
priv const RANGES: [[u32; 3]; {len(ranges)}] = [
{table}]

pub fn class_of(cp: u32) -> u32 {{
    let lo: u64 = 0
    let hi = RANGES.len()
    while lo < hi {{
        let mid = (lo + hi) / 2
        if cp > RANGES[mid][1] {{ lo = mid + 1 }} else if cp < RANGES[mid][0] {{ hi = mid }} else {{ return RANGES[mid][2] }}
    }}
    OTHER
}}
""")
