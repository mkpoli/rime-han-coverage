# /// script
# requires-python = ">=3.11"
# dependencies = ["pypinyin==0.55.0"]
# ///
"""Rime dictionaries that reach every encoded character of Han Input.

    uv run build.py --han-input <han-input>/app/public/data \
        --component-names <ids-input>/data/component-names.tsv \
        --component-forms <ids-input>/data/component-forms.tsv --out out

Writes, under --out:
  luna_pinyin.extended/luna_pinyin.components.dict.yaml  a component by the pinyin of its Chinese names
  luna_pinyin.extended/luna_pinyin.han_input.dict.yaml   characters with a Mandarin reading that Luna Pinyin lacks
  han_parts.dict.yaml                                    a character by the pinyin of its parts
  coverage.json                                          what each route reaches
"""
import argparse
import gzip
import itertools
import json
import re
import unicodedata
from collections import defaultdict
from datetime import date
from pathlib import Path

from pypinyin import lazy_pinyin

ARITY = {**dict.fromkeys('⿰⿱⿴⿵⿶⿷⿸⿹⿺⿻⿼⿽㇯', 2), **dict.fromkeys('⿲⿳', 3), **dict.fromkeys('⿾⿿〾', 1)}
TOKEN = re.compile(r'&[^;]+;|\{\d+\}|.', re.S)
PER_PART = 4
PER_SPELLING = 6
PER_CHAR = 16
GENERIC = re.compile(r'^.(字[旁头頭底框边邊]?|部|旁)$')
ROMAJI = re.compile(r'^[a-z]+$')


def table(path):
    """code -> characters, in file order."""
    rows = []
    for line in gzip.open(path, 'rt', encoding='utf8'):
        code, _, chars = line.rstrip('\n').partition('\t')
        if chars:
            rows.append((code, list(chars)))
    return rows


def toneless(code):
    """Tone-marked or tone-numbered pinyin as Luna Pinyin spells it (ü as v)."""
    flat = unicodedata.normalize('NFD', code.lower().replace('ü', 'v'))
    flat = flat.replace('ü', 'v')
    return ''.join(ch for ch in flat if 'a' <= ch <= 'z')


def parse(text):
    """An IDS as a tree: a leaf is a string, a node is (operator, [children]). None if malformed."""
    tokens = TOKEN.findall(text)
    pos = 0

    def node():
        nonlocal pos
        if pos >= len(tokens):
            raise ValueError
        tok = tokens[pos]
        pos += 1
        if tok in ARITY:
            return (tok, [node() for _ in range(ARITY[tok])])
        return tok

    try:
        tree = node()
    except ValueError:
        return None
    return tree if pos == len(tokens) else None


def leaves(tree):
    if isinstance(tree, str):
        return [tree]
    return [leaf for child in tree[1] for leaf in leaves(child)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--han-input', required=True, type=Path)
    ap.add_argument('--component-names', required=True, type=Path)
    ap.add_argument('--component-forms', required=True, type=Path)
    ap.add_argument('--out', required=True, type=Path)
    args = ap.parse_args()
    data = args.han_input

    rank = {}
    for line in gzip.open(data / 'chars.tsv.gz', 'rt', encoding='utf8'):
        f = line.rstrip('\n').split('\t')
        if f[0]:
            rank[f[0]] = int(f[1])
    top = max(rank.values()) + 1

    luna = defaultdict(list)
    for code, chars in table(data / 's/luna-pinyin.tsv.gz'):
        for ch in chars:
            luna[ch].append(code)
    syllabary = {code for codes in luna.values() for code in codes}

    mandarin = defaultdict(list)
    for name in ('mandarin', 'hanyu-pinyin'):
        for code, chars in table(data / f's/{name}.tsv.gz'):
            syl = toneless(code)
            for ch in chars:
                if syl in syllabary and syl not in mandarin[ch]:
                    mandarin[ch].append(syl)
    mandarin = {ch: syls for ch, syls in mandarin.items() if syls}

    # Component names: a Chinese name is a row another row gives the pinyin of.
    names = defaultdict(list)       # component -> [(name, syllables)]
    readings = defaultdict(list)    # component -> [syllable], of the radical it is a form of
    skipped_names = []
    for line in args.component_names.read_text(encoding='utf8').splitlines():
        if line.startswith('#') or not line:
            continue
        f = line.split('\t')
        if len(f) < 4:
            continue
        written, char, detail = f[0], f[1], f[3]
        if detail.startswith('pinyin of '):
            name = detail[len('pinyin of '):]
            syls = tuple(s.lower().replace('ü', 'v') for s in lazy_pinyin(name))
            if not all(s in syllabary for s in syls):
                skipped_names.append((name, char))
            elif len(name) == 1:
                if syls[0] not in readings[char]:
                    readings[char].append(syls[0])
            elif (name, syls) not in names[char]:
                names[char].append((name, syls))
        elif detail.startswith('kMandarin of '):
            syl = toneless(written)
            if syl in syllabary and syl not in readings[char]:
                readings[char].append(syl)

    # A radical and the forms it takes in a character share their names: 三点水 is filed under 水 and meant for 氵.
    canon = {}
    forms = defaultdict(list)
    for line in args.component_forms.read_text(encoding='utf8').splitlines():
        f = line.split('\t')
        if line.startswith('#') or len(f) < 2 or f[0] not in rank or f[1] not in rank:
            continue
        canon[f[0]] = f[1]
        forms[f[1]].append(f[0])

    def family(char):
        """The forms of the radical a component belongs to, the component first and the full character last."""
        root = canon.get(char, char)
        return list(dict.fromkeys([*([char] if char != root else []), *forms.get(root, []), root]))

    direct = {(char, name) for char, items in names.items() for name, _ in items}
    for char in [c for c in list(names) + list(readings) if c in rank]:
        for other in family(char):
            if other != char:
                names[other] += [n for n in names[char] if n not in names[other]]
                readings[other] += [r for r in readings[char] if r not in readings[other]]

    descriptions = defaultdict(list)
    for path in sorted((data / 'i').glob('*.gz')):
        for line in gzip.open(path, 'rt', encoding='utf8'):
            f = line.rstrip('\n').split('\t')
            if len(f) >= 2 and f[1] != f[0]:
                tree = parse(f[1])
                if tree is not None and not isinstance(tree, str) and tree not in descriptions[f[0]]:
                    descriptions[f[0]].append(tree)

    known = set(names) | set(readings)

    def options(part):
        """Ways to type one part, shortest and most usual first."""
        out = [(s,) for s in readings.get(part, [])[:2]]
        out += [(s,) for s in mandarin.get(part, luna.get(part, []))[:2]]
        out = out[:2] + sorted((syls for name, syls in names.get(part, []) if not (out and GENERIC.match(name))), key=len)
        seen = []
        for opt in out:
            if opt not in seen:
                seen.append(opt)
        return seen[:PER_PART]

    def typeable(parts, depth=0):
        """Replace a part nobody can type by its own parts; drop it when it has none."""
        out = []
        for part in parts:
            if options(part):
                out.append(part)
            elif depth < 3 and descriptions.get(part):
                out += typeable(leaves(descriptions[part][0]), depth + 1)
        return out

    def spellings(tree, lossy=False):
        """The part sequences a description can be typed as: as written, and with parts opened one level.

        A spelling whose untypeable parts leave a single part says little, and counts only with lossy."""
        parts = leaves(tree)
        seqs = [parts]
        opened = [leaves(descriptions[p][0]) if descriptions.get(p) and p not in known else [p] for p in parts]
        for i, sub in enumerate(opened):
            if len(sub) > 1:
                seqs.append(parts[:i] + sub + parts[i + 1:])
        seqs.append([leaf for sub in opened for leaf in sub])
        out = []
        for seq in seqs:
            kept = typeable(seq)
            if kept and kept not in out and (lossy or len(kept) > 1 or len(seq) == 1):
                out.append(kept)
        return out

    def codes(char, lossy=False):
        out = []
        for tree in descriptions.get(char, []):
            for seq in spellings(tree, lossy):
                if seq == [char]:
                    continue
                choice = [options(p) for p in seq]
                combos = sorted(itertools.islice(itertools.product(*[range(len(c)) for c in choice]), 4096), key=sum)
                for combo in combos[:PER_SPELLING]:
                    code = tuple(s for i, c in zip(combo, choice) for s in c[i])
                    if code not in out:
                        out.append(code)
        return out[:PER_CHAR]

    origin = defaultdict(list)   # kana or Nüshu character -> the Han characters it is written from or stands for
    for name in ('kana-origin', 'nushu-han'):
        for han, chars in table(data / f's/{name}.tsv.gz'):
            for ch in chars:
                origin[ch].append(han)

    romaji = defaultdict(list)   # kana -> its spellings in Latin letters
    for name in ('kana-rime', 'kana-hepburn'):
        for code, chars in table(data / f's/{name}.tsv.gz'):
            if ROMAJI.match(code):
                for ch in chars:
                    romaji[ch].append(code)

    parts_rows = []
    by_parts = set()
    for char in rank:
        found = codes(char)
        unified = unicodedata.normalize('NFD', char)
        for han in origin.get(char, []) + ([unified] if unified != char and len(unified) == 1 else []):
            for syl in mandarin.get(han, luna.get(han, []))[:2]:
                if (syl,) not in found:
                    found.append((syl,))
        plain = unicodedata.normalize('NFKC', char)
        for syl in romaji.get(char, []) or romaji.get(plain, []):
            if (syl,) not in found:
                found.append((syl,))
        for name, syls in names.get(char, []):
            if syls not in found:
                found.append(syls)
        if not found and char not in luna and char not in mandarin:
            found = codes(char, lossy=True)
        for code in found:
            parts_rows.append((char, ' '.join(code), top - rank[char]))
        if found:
            by_parts.add(char)

    # In the pinyin dictionary a name offers the forms before the full character, which has its own reading.
    component_rows = []
    for char in sorted(names):
        root = canon.get(char, char)
        for name, syls in names[char]:
            # Against the preset vocabulary: above a rare phrase (驟至, 411), below a common word (書信, 1303).
            if char == root:
                weight = 600 if name.endswith('部') else 1
            elif (char, name) in direct:
                weight = 600
            else:
                weight = 550 - forms[root].index(char)
            row = (char, ' '.join(syls), weight)
            if char in rank and row[:2] not in [r[:2] for r in component_rows]:
                component_rows.append(row)
    extra_rows = sorted((ch, syl) for ch in rank if ch not in luna for syl in mandarin.get(ch, []))
    by_reading = set(luna) | {ch for ch, _ in extra_rows}

    today = date.today().strftime('%Y.%m.%d')

    def write(path, name, about, rows, sort='by_weight'):
        path.parent.mkdir(parents=True, exist_ok=True)
        head = (f'# Rime dictionary\n# encoding: utf-8\n#\n{about}#\n\n---\nname: {name}\nversion: "{today}"\n'
                f'sort: {sort}\nuse_preset_vocabulary: false\n...\n\n')
        path.write_text(head + ''.join('\t'.join(map(str, row)) + '\n' for row in rows), encoding='utf8')

    sources = ('# Readings: Unihan 18.0.0 kMandarin and kHanyuPinyin (Unicode License v3) and rime-luna-pinyin (LGPL-3.0).\n'
               '# Parts: BabelStone IDS.TXT (Andrew West) and CHISE IDS (GPL-2.0-or-later).\n'
               '# Component names: the ids-input component-name table (CC BY-SA 4.0), pinyin by pypinyin 0.55.0 (MIT).\n'
               '# Kana and Nüshu: hentaigana.el (GPL-3.0-or-later), rime-hentaigana (Apache-2.0), Unicode character names\n'
               '# and unicode_nushu_data.csv of 漢字音典 MCPDict. Compatibility ideographs: Unicode canonical decomposition.\n'
               '# All read from the built tables of Han Input.\n')
    write(args.out / 'luna_pinyin.extended/luna_pinyin.components.dict.yaml', 'luna_pinyin.components',
          '# 部件名：走之 zou zhi → 辶\n' + sources, component_rows)
    write(args.out / 'luna_pinyin.extended/luna_pinyin.han_input.dict.yaml', 'luna_pinyin.han_input',
          '# 朙月拼音未收而有普通話讀音的字\n' + sources, extra_rows)
    write(args.out / 'han_parts.dict.yaml', 'han_parts',
          '# 部件拆字：以各部件的拼音或部件名輸入，如 zou zhi shou → 道；假名以字母或羅馬字，女書以對應漢字\n' + sources, parts_rows)

    def script(ch):
        cp = ord(ch)
        if 0x1B170 <= cp <= 0x1B2FF or cp == 0x16FE1:
            return 'nushu'
        if 0x3040 <= cp <= 0x30FF or 0x31F0 <= cp <= 0x31FF or 0xFF66 <= cp <= 0xFF9F or 0x1AFF0 <= cp <= 0x1B16F or 0x1F200 == cp:
            return 'kana'
        return 'han'

    coverage = {}
    for ch in rank:
        row = coverage.setdefault(script(ch), {'total': 0, 'reading': 0, 'parts': 0, 'either': 0, 'code_point_only': 0})
        row['total'] += 1
        row['reading'] += ch in by_reading
        row['parts'] += ch in by_parts
        row['either'] += ch in by_reading or ch in by_parts
        row['code_point_only'] += not (ch in by_reading or ch in by_parts)
    report = {
        'coverage': coverage,
        'rows': {'components': len(component_rows), 'han_input': len(extra_rows), 'han_parts': len(parts_rows)},
        'names_outside_syllabary': skipped_names,
        'code_point_only': ''.join(ch for ch in rank if ch not in by_reading and ch not in by_parts),
    }
    (args.out / 'coverage.json').write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding='utf8')
    print(json.dumps({k: report[k] for k in ('coverage', 'rows')}, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
