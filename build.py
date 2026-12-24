# /// script
# requires-python = ">=3.11"
# dependencies = ["pypinyin==0.55.0"]
# ///
"""Rime dictionaries that reach every encoded character of Han Input.

    uv run build.py --han-input <han-input>/app/public/data \
        --ids-corpus <ids-input>/data/ids-corpus.json.gz \
        --component-names <ids-input>/data/component-names.tsv \
        --component-forms <ids-input>/data/component-forms.tsv --out out

Writes, under --out:
  luna_pinyin.extended/luna_pinyin.components.dict.yaml  a component by the pinyin of its Chinese names
  luna_pinyin.extended/luna_pinyin.han_input.dict.yaml   characters with a Mandarin reading that Luna Pinyin lacks
  han_parts.dict.yaml                                    a character by the pinyin of its parts
  han_ids.dict.yaml                                      a character by IDS (parts, optional IDC codes)
  lua/component/ids_data.txt                             character -> primary IDS, reading(s), and Middle Chinese TUPA for comments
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
# Operator shorthands matching ids-input/src/core/aliases.js (zi.tools action_abbr_map).
# Trailing '_' protects them from MSPY double-pinyin algebra until the final strip rule in han_ids.schema.yaml.
IDC_CODE = {
    '⿰': 'lr_', '⿱': 'ud_', '⿲': 'll_', '⿳': 'uu_',
    '⿴': 'oc_', '⿵': 'od_', '⿶': 'ou_', '⿷': 'or_',
    '⿸': 'rd_', '⿹': 'ld_', '⿺': 'ru_', '⿻': 'xx_',
    '⿼': 'ol_', '⿽': 'lu_', '⿾': 'mi_', '⿿': 'ro_',
    '㇯': 'su_',
}
TOKEN = re.compile(r'&[^;]+;|\{\d+\}|#\([^)]*\)|.', re.S)
REGION_TAIL = re.compile(r'\([^()]*\)$')
PER_PART = 5
PER_SPELLING = 8
PER_CHAR = 20
PER_IDS_PREFIX = 8
PER_REGROUPED = 6
PER_OPENED = 8
# The two- and three-part operators of one axis: ⿳ABC and ⿱⿱ABC lay the same parts out alike.
AXES = {'⿰': ('⿰', '⿲'), '⿲': ('⿰', '⿲'), '⿱': ('⿱', '⿳'), '⿳': ('⿱', '⿳')}
GENERIC = re.compile(r'^.(字[旁头頭底框边邊]?|部|旁)$')
ROMAJI = re.compile(r'^[a-z]+$')

# Standard Chinese names for Unicode CJK Strokes (U+31C0..U+31E3, GB13000.1) and stroke ideographs.
STROKE_NAMES = {
    '㇀': [('提', ('ti',))],
    '㇁': [('弯钩', ('wan', 'gou'))],
    '㇂': [('斜钩', ('xie', 'gou'))],
    '㇃': [('卧钩', ('wo', 'gou')), ('扁斜钩', ('bian', 'xie', 'gou'))],
    '㇄': [('竖弯', ('shu', 'wan'))],
    '㇅': [('横折折', ('heng', 'zhe', 'zhe'))],
    '㇆': [('横折钩', ('heng', 'zhe', 'gou'))],
    '㇇': [('横撇', ('heng', 'pie'))],
    '㇈': [('横折弯钩', ('heng', 'zhe', 'wan', 'gou'))],
    '㇉': [('竖折折钩', ('shu', 'zhe', 'zhe', 'gou')), ('竖折弯钩', ('shu', 'zhe', 'wan', 'gou'))],
    '㇊': [('横折提', ('heng', 'zhe', 'ti'))],
    '㇋': [('横折折撇', ('heng', 'zhe', 'zhe', 'pie'))],
    '㇌': [('横撇弯钩', ('heng', 'pie', 'wan', 'gou'))],
    '㇍': [('横折弯', ('heng', 'zhe', 'wan'))],
    '㇎': [('横折折折', ('heng', 'zhe', 'zhe', 'zhe'))],
    '㇏': [('捺', ('na',))],
    '㇐': [('横', ('heng',))],
    '㇑': [('竖', ('shu',))],
    '㇒': [('撇', ('pie',))],
    '㇓': [('竖撇', ('shu', 'pie'))],
    '㇔': [('点', ('dian',))],
    '㇕': [('横折', ('heng', 'zhe'))],
    '㇖': [('横钩', ('heng', 'gou'))],
    '㇗': [('竖折', ('shu', 'zhe'))],
    '㇘': [('竖弯左', ('shu', 'wan', 'zuo'))],
    '㇙': [('竖提', ('shu', 'ti'))],
    '㇚': [('竖钩', ('shu', 'gou'))],
    '㇛': [('撇点', ('pie', 'dian'))],
    '㇜': [('撇折', ('pie', 'zhe'))],
    '㇝': [('提捺', ('ti', 'na'))],
    '㇞': [('竖折折', ('shu', 'zhe', 'zhe'))],
    '㇟': [('竖弯钩', ('shu', 'wan', 'gou'))],
    '㇠': [('横斜弯钩', ('heng', 'xie', 'wan', 'gou'))],
    '㇡': [('横折折折钩', ('heng', 'zhe', 'zhe', 'zhe', 'gou'))],
    '㇢': [('撇钩', ('pie', 'gou'))],
    '㇣': [('圈', ('quan',))],
    '一': [('横', ('heng',))],
    '丨': [('竖', ('shu',))],
    '丿': [('撇', ('pie',))],
    '丶': [('点', ('dian',))],
    '乀': [('捺', ('na',))],
    '亅': [('竖钩', ('shu', 'gou')), ('钩', ('gou',))],
    '乚': [('竖弯钩', ('shu', 'wan', 'gou'))],
    '乛': [('横钩', ('heng', 'gou')), ('横折', ('heng', 'zhe'))],
    '𠃍': [('横折', ('heng', 'zhe'))],
    '𠃌': [('横折钩', ('heng', 'zhe', 'gou'))],
    '𠄌': [('竖提', ('shu', 'ti'))],
    '𡿨': [('撇点', ('pie', 'dian'))],
    '𠃋': [('撇折', ('pie', 'zhe'))],
}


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


def mspy_syllable(syl):
    """Encode a full pinyin syllable (or IDC code ending in '_') into MSPY double-pinyin 2-letter code(s)."""
    if syl.endswith('_'):
        return [syl[:-1]]
    if syl == 'xx':
        return []
    forms = [syl]
    for f in list(forms):
        m = re.match(r'^([jqxy])u$', f)
        if m:
            forms.append(m.group(1) + 'v')
    for f in list(forms):
        if re.match(r'^[aoe]', f):
            forms.append('o' + f)
    out = []
    for f in forms:
        f = re.sub(r'^([ae])(.*)$', r'\1\1\2', f)
        f = re.sub(r'iu$', 'Q', f)
        f = re.sub(r'[iu]a$', 'W', f)
        f = re.sub(r'er$|[uv]an$', 'R', f)
        f = re.sub(r'[uv]e$', 'T', f)
        f = re.sub(r'v$|uai$', 'Y', f)
        f = re.sub(r'^sh', 'U', f)
        f = re.sub(r'^ch', 'I', f)
        f = re.sub(r'^zh', 'V', f)
        f = re.sub(r'uo$', 'O', f)
        f = re.sub(r'[uv]n$', 'P', f)
        f = re.sub(r'i?ong$', 'S', f)
        f = re.sub(r'[iu]ang$', 'D', f)
        f = re.sub(r'(.)en$', r'\1F', f)
        f = re.sub(r'(.)eng$', r'\1G', f)
        f = re.sub(r'(.)ang$', r'\1H', f)
        f = re.sub(r'ian$', 'M', f)
        f = re.sub(r'(.)an$', r'\1J', f)
        f = re.sub(r'iao$', 'C', f)
        f = re.sub(r'(.)ao$', r'\1K', f)
        f = re.sub(r'(.)ai$', r'\1L', f)
        f = re.sub(r'(.)ei$', r'\1Z', f)
        f = re.sub(r'ie$', 'X', f)
        f = re.sub(r'ui$', 'V', f)
        cands = [f]
        if f.endswith('T'):
            cands.append(f[:-1] + 'V')
        for c in cands:
            c = re.sub(r'(.)ou$', r'\1B', c)
            c = re.sub(r'in$', 'N', c)
            c = re.sub(r'ing$', ';', c)
            c = c.lower()
            if c not in out:
                out.append(c)
    return out


def mspy_codes(code):
    """Expand a syllable tuple into up to 4 concatenated MSPY double-pinyin strings."""
    parts = [mspy_syllable(s) for s in code]
    if any(not p for p in parts):
        return []
    return [''.join(combo) for combo in itertools.islice(itertools.product(*parts), 4)]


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


def prefix_tokens(tree):
    """Pre-order sequence of (is_op, value) tokens for a parsed IDS tree."""
    if isinstance(tree, str):
        return [(False, tree)]
    out = [(True, tree[0])]
    for child in tree[1]:
        out.extend(prefix_tokens(child))
    return out


def is_nested(tree):
    return not isinstance(tree, str) and any(not isinstance(c, str) for c in tree[1])


def regroupings(trees, descriptions, named):
    """The descriptions that lay out the parts of `trees` alike under another grouping, none of them in `trees`.

    𥴹 is ⿱策貝, and 策 is ⿱𥫗朿, so 𥴹 is also ⿳𥫗朿貝; where only ⿳𥫗朿貝 is recorded, it is also ⿱策貝."""
    out = []
    for tree in trees:
        if tree[0] not in AXES:
            continue
        two, three = AXES[tree[0]]

        def along(part):
            """The rows of parts `part` opens into along the axis."""
            opened = [part] if not isinstance(part, str) else descriptions.get(part, [])
            return [sub[1] for sub in opened if sub[0] in (two, three)][:2]

        parts = tree[1]
        rows = [parts] + [parts[:i] + sub + parts[i + 1:] for i, part in enumerate(parts) for sub in along(part)]
        for row in rows:
            found = [(three, row)] if len(row) == 3 else []
            for i in range(len(row) - 1) if len(row) > 2 else ():
                for char in named.get(repr((two, row[i:i + 2])), [])[:2]:
                    grouped = row[:i] + [char] + row[i + 2:]
                    if len(grouped) < 4:
                        found.append((two if len(grouped) == 2 else three, grouped))
            out += [new for new in found if new not in trees and new not in out]
    return out


def is_stroke(part):
    return '\u31c0' <= part <= '\u31e5' or part in STROKE_NAMES


def holds_parts(tree):
    """Whether a description's parts all stand in the character as they are: 𤣥 is 玄 less 丶 (㇯), and a mirrored
    or turned part (⿾, ⿿) is another shape."""
    return isinstance(tree, str) or tree[0] not in '㇯⿾⿿' and all(map(holds_parts, tree[1]))


def opened_runs(tree, descriptions, basic, family):
    """The parts of a description as runs of basic parts: 𥶟 ⿳𥫗品𠇍 is 𥫗口口口𠆢⺗ and 𥫗口口口𠆢小丶.

    First every part opened down to `basic` ones, then the same for one part alone, then the first with one
    basic part opened further, where it or a form of it (`family`) is more than strokes: ⺗ is 㣺, ⿰小丶."""
    def down(part, depth=0):
        inner = None if part in basic or depth > 5 else next(filter(holds_parts, descriptions.get(part, [])), None)
        return [leaf for sub in leaves(inner) for leaf in down(sub, depth + 1)] if inner else [part]

    if not holds_parts(tree):
        return []
    parts = leaves(tree)
    opened = [down(part) for part in parts]
    full = [leaf for sub in opened for leaf in sub]
    runs = [full] + [parts[:i] + sub + parts[i + 1:] for i, sub in enumerate(opened) if sub != [parts[i]]]
    for i, part in enumerate(full):
        if part not in basic or is_stroke(part):
            continue
        for form in family(part):
            subs = [leaves(sub) for sub in descriptions.get(form, []) if holds_parts(sub)]
            sub = next((sub for sub in subs if 1 < len(sub) < 4 and all(p in basic for p in sub)
                        and any(not is_stroke(p) for p in sub)), None)
            if sub:
                runs.append(full[:i] + sub + full[i + 1:])
                break
    out = []
    for run in runs:
        if run != parts and run not in out:
            out.append(run)
    return out


def load_ids_corpus(path):
    """Read ids-input's ids-corpus.json.gz -> (descriptions: char -> [tree], primary_text: char -> str)."""
    with gzip.open(path, 'rt', encoding='utf8') as f:
        corpus = json.load(f)
    src_ids = [s['id'] for s in corpus['sources']]

    def prov_rank(provs):
        best = 99
        for p in provs:
            sid = src_ids[p]
            if sid == 'ids-project':
                best = min(best, 0)
            elif sid == 'babelstone':
                best = min(best, 1)
            elif sid.startswith('chise-'):
                best = min(best, 2)
            elif sid in ('yibai-lv1', 'yibai-lv2'):
                best = min(best, 3)
        return best

    staged = defaultdict(list)
    for subj, text, _resolved, prov, _regions, _role, status in corpus['descriptions']['rows']:
        if not subj.startswith('ucs:') or status != 'ready':
            continue
        r = prov_rank(prov)
        if r >= 99:
            continue
        ch = chr(int(subj[4:], 16))
        clean = REGION_TAIL.sub('', text)
        if clean == ch or '#(' in clean:
            continue
        tree = parse(clean)
        if tree is None or isinstance(tree, str):
            continue
        staged[ch].append((r, clean, tree))

    descriptions = defaultdict(list)
    primary_text = {}
    for ch, items in staged.items():
        items.sort(key=lambda x: x[0])
        for _r, clean, tree in items:
            if tree not in descriptions[ch]:
                descriptions[ch].append(tree)
            if ch not in primary_text and '{' not in clean and '&' not in clean:
                primary_text[ch] = clean
        if ch not in primary_text:
            primary_text[ch] = items[0][1]
    return descriptions, primary_text


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--han-input', required=True, type=Path)
    ap.add_argument('--ids-corpus', type=Path, help='ids-input/data/ids-corpus.json.gz')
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
    pinyin_display = defaultdict(list)
    for name in ('mandarin', 'hanyu-pinyin'):
        for code, chars in table(data / f's/{name}.tsv.gz'):
            display = code.strip()
            syl = toneless(code)
            for ch in chars:
                if display and display not in pinyin_display[ch]:
                    pinyin_display[ch].append(display)
                if syl in syllabary and syl not in mandarin[ch]:
                    mandarin[ch].append(syl)
    mandarin = {ch: syls for ch, syls in mandarin.items() if syls}

    tupa = defaultdict(list)
    tupa_path = data / 's/tupa.tsv.gz'
    if tupa_path.exists():
        for code, chars in table(tupa_path):
            display = code.strip()
            for ch in chars:
                if display and display not in tupa[ch]:
                    tupa[ch].append(display)

    # Propagate tone-marked pinyin and Middle Chinese TUPA to uncovered simplified/variant
    # characters from Han Input's sharded variants/*.tsv tables (when present).
    variant_links = defaultdict(list)
    vdir = data / 'variants'
    if vdir.is_dir():
        good_flags = {'W', 'ws', 'w'}
        hard_bad = {'=:non-cognate', '=:borrowed', '=:semantic', '=:overlap'}
        spec_sem = {'<:specialized-semantic', '>:specialized-semantic'}
        prio_map = {
            '<:compatibility': 0,
            '=:equivalent': 1,
            '<:simplified': 2,
            '<:shinjitai': 2,
            '<:variant': 3,
            '>:reduction': 3,
            '>:variant': 4,
            '<:reduction': 5,
        }
        for vpath in sorted(vdir.glob('*.tsv')):
            for line in vpath.open(encoding='utf8'):
                f = line.rstrip('\n').split('\t')
                if len(f) < 5:
                    continue
                src, dst, flag, rel_s, srcs = f[0], f[1], f[2], f[3], f[4]
                if flag not in good_flags or len(src) != 1 or len(dst) != 1 or src == dst:
                    continue
                rels = set(rel_s.split(','))
                if rels & hard_bad:
                    continue
                has_spec = bool(rels & spec_sem)
                if has_spec and '<:simplified' not in rels:
                    continue
                prios = [prio_map[r] for r in rels if r in prio_map]
                if not prios:
                    continue
                prio = 3.5 if has_spec else min(prios)
                src_count = len([s for s in srcs.split(',') if s])
                variant_links[src].append((prio, -src_count, rank.get(dst, top), dst))
        for src in variant_links:
            variant_links[src].sort()

    def inherit_from_variants(ch, mapping):
        nfd = unicodedata.normalize('NFD', ch)
        if len(nfd) == 1 and nfd != ch and mapping.get(nfd):
            return mapping[nfd]
        best_prio = None
        out = []
        for prio, _sc, _rk, dst in variant_links.get(ch, []):
            vals = mapping.get(dst)
            if not vals:
                continue
            if best_prio is None:
                best_prio = prio
            elif prio > best_prio:
                break
            for v in vals:
                if v not in out:
                    out.append(v)
            if len(out) >= 3:
                break
        return out

    # Component names: a Chinese name is a row another row gives the pinyin of.
    # Also record source counts and primary 'zh name' flags so common aliases (e.g. 宝盖头)
    # outrank single-source nicknames (e.g. 宝盖儿).
    names = defaultdict(list)       # component -> [(name, syllables)]
    readings = defaultdict(list)    # component -> [syllable], of the radical it is a form of
    name_meta = {}                  # (char, name) -> (is_primary_zh_name, source_count)
    skipped_names = []
    comp_lines = args.component_names.read_text(encoding='utf8').splitlines()
    for line in comp_lines:
        if line.startswith('#') or not line:
            continue
        f = line.split('\t')
        if len(f) < 4:
            continue
        written, char, src_field, detail = f[0], f[1], f[2], f[3]
        if detail in ('zh name', 'zh nickname') or detail.startswith('redirect to '):
            is_primary = detail == 'zh name' or detail.startswith('redirect to ')
            src_count = len([s for s in src_field.split(',') if s])
            prev = name_meta.get((char, written), (False, 0))
            name_meta[(char, written)] = (prev[0] or is_primary, max(prev[1], src_count))
    for line in comp_lines:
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

    # Also extract 1-syllable colloquial stems from generic radical names
    # (e.g. 疒 病字头/病字旁 -> bing, 虍 虎字头 -> hu, 癶 登字头 -> deng, 囗 国字框 -> guo).
    stem_readings = defaultdict(list)
    for char, items in names.items():
        for name, syls in items:
            if GENERIC.match(name) and name[0] != char and syls and syls[0] in syllabary:
                if syls[0] not in stem_readings[char]:
                    stem_readings[char].append(syls[0])

    # Seed standard CJK stroke names and stroke ideograph aliases.
    for char, items in STROKE_NAMES.items():
        for name, syls in items:
            if len(syls) == 1:
                if syls[0] not in readings[char]:
                    readings[char].append(syls[0])
            if (name, syls) not in names[char]:
                names[char].append((name, syls))
            name_meta[(char, name)] = (True, 10)

    # A radical and the forms it takes in a character share their names: 三点水 is filed under 水 and meant for 氵.
    canon = {}
    forms = defaultdict(list)
    unlisted = {}                # a form outside Han Input's characters (⺗) -> its radical
    for line in args.component_forms.read_text(encoding='utf8').splitlines():
        f = line.split('\t')
        if line.startswith('#') or len(f) < 2 or f[1] not in rank:
            continue
        if f[0] not in rank:
            unlisted[f[0]] = f[1]
            continue
        canon[f[0]] = f[1]
        forms[f[1]].append(f[0])

    def family(char):
        """The forms of the radical a component belongs to, the component first and the full character last."""
        root = canon.get(char, char)
        return list(dict.fromkeys([*([char] if char != root else []), *forms.get(root, []), root]))

    direct = {(char, name) for char, items in names.items() for name, _ in items}
    for char in [c for c in list(names) + list(readings) + list(stem_readings) if c in rank]:
        for other in family(char):
            if other != char:
                names[other] += [n for n in names[char] if n not in names[other]]
                readings[other] += [r for r in readings[char] if r not in readings[other]]
                stem_readings[other] += [r for r in stem_readings[char] if r not in stem_readings[other]]

    if args.ids_corpus:
        descriptions, primary_ids = load_ids_corpus(args.ids_corpus)
    else:
        descriptions = defaultdict(list)
        primary_ids = {}
        for path in sorted((data / 'i').glob('*.gz')):
            for line in gzip.open(path, 'rt', encoding='utf8'):
                f = line.rstrip('\n').split('\t')
                if len(f) >= 2 and f[1] != f[0]:
                    tree = parse(f[1])
                    if tree is not None and not isinstance(tree, str) and tree not in descriptions[f[0]]:
                        descriptions[f[0]].append(tree)
                        if f[0] not in primary_ids and '{' not in f[1] and '&' not in f[1]:
                            primary_ids[f[0]] = f[1]

    def related(part):
        """A part, then the other forms of its radical, listed or not."""
        return list(dict.fromkeys([part, *family(unlisted.get(part, part))]))

    known = set(names) | set(readings)
    named = defaultdict(list)    # a description -> the characters it names, the most usual first
    for char in sorted(descriptions, key=lambda c: rank.get(c, top)):
        for tree in descriptions[char]:
            named[repr(tree)].append(char)

    def name_rank(part, item):
        name, syls = item
        is_primary, src_count = name_meta.get((part, name)) or name_meta.get((canon.get(part, part), name), (False, 0))
        return (len(syls) > 4, not is_primary, -src_count, len(syls))

    def options(part):
        """Ways to type one part, shortest and most usual first."""
        out = [(s,) for s in readings.get(part, [])[:2]]
        out += [(s,) for s in mandarin.get(part, luna.get(part, []))[:2]]
        out = out[:2] + [(s,) for s in stem_readings.get(part, [])[:2]]
        ranked_names = sorted(
            (item for item in names.get(part, []) if not (out and GENERIC.match(item[0]))),
            key=lambda item: name_rank(part, item),
        )
        out = out + [syls for _name, syls in ranked_names]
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

    def regrouped_codes(char):
        """Codes for the parts of char grouped otherwise, with the operator and without it."""
        out = []
        for op, parts in regroupings(descriptions.get(char, []), descriptions, named):
            kept = typeable(leaves((op, parts)))
            if len(kept) < 2 or char in kept:
                continue
            choice = [options(p) for p in kept]
            combos = sorted(itertools.islice(itertools.product(*[range(len(c)) for c in choice]), 256), key=sum)
            for combo in combos[:2]:
                code = tuple(s for i, c in zip(combo, choice) for s in c[i])
                out += [c for c in ((IDC_CODE[op],) + code, code) if c not in out]
        return out[:PER_REGROUPED]

    basic = known | {form for form, root in unlisted.items() if root in known}

    def opened_codes(char):
        """Codes for the parts of char opened down to basic ones, the most usual spelling of each run."""
        out = []
        for tree in descriptions.get(char, [])[:2]:
            for run in opened_runs(tree, descriptions, basic, related):
                # A form outside the character list is typed as its radical: ⺗ as 心.
                kept = typeable([part if options(part) else unlisted.get(part, part) for part in run])
                if len(kept) < 2 or len(kept) > 12 or char in kept:
                    continue
                code = tuple(s for part in kept for s in options(part)[0])
                if code not in out:
                    out.append(code)
        return out[:PER_OPENED]

    def idc_codes(char):
        """IDC-prefixed codes for char: top-level IDC + leaves, and full prefix-order tree for nested trees."""
        out = []
        for tree in descriptions.get(char, []):
            op = tree[0]
            op_code = IDC_CODE.get(op)
            if op_code:
                for seq in spellings(tree, lossy=False):
                    if seq == [char]:
                        continue
                    choice = [options(p) for p in seq]
                    combos = sorted(itertools.islice(itertools.product(*[range(len(c)) for c in choice]), 1024), key=sum)
                    for combo in combos[:4]:
                        code = (op_code,) + tuple(s for i, c in zip(combo, choice) for s in c[i])
                        if code not in out:
                            out.append(code)
            if is_nested(tree):
                toks = prefix_tokens(tree)
                choice = []
                valid = True
                for is_op, val in toks:
                    if is_op:
                        oc = IDC_CODE.get(val)
                        if not oc:
                            valid = False
                            break
                        choice.append([(oc,)])
                    else:
                        opts = options(val)
                        if not opts:
                            valid = False
                            break
                        choice.append(opts[:2])
                if valid:
                    combos = sorted(itertools.islice(itertools.product(*[range(len(c)) for c in choice]), 256), key=sum)
                    for combo in combos[:2]:
                        code = tuple(s for i, c in zip(combo, choice) for s in c[i])
                        if code not in out:
                            out.append(code)
            if len(out) >= PER_IDS_PREFIX:
                break
        return out[:PER_IDS_PREFIX]

    ids_rows = []
    all_ids_chars = list(dict.fromkeys([*rank, *descriptions, *names, *STROKE_NAMES]))
    for char in all_ids_chars:
        weight = top - rank[char] if char in rank else 1
        found = []
        if char in descriptions:
            plain = codes(char)
            if not plain:
                plain = codes(char, lossy=True)
            found.extend(plain)
            found.extend(idc_codes(char))
            found.extend(code for code in regrouped_codes(char) + opened_codes(char) if code not in found)
        # Direct component aliases and stroke names (e.g. bao gai tou -> 宀, heng zhe -> ㇕).
        direct_alias = []
        for _name, syls in names.get(char, []):
            if syls not in found and syls not in direct_alias:
                direct_alias.append(syls)
        for syl in readings.get(char, []):
            if char in STROKE_NAMES and (syl,) not in found and (syl,) not in direct_alias:
                direct_alias.append((syl,))
        seen_mspy = set()
        # Give direct component aliases / CJK strokes top weight so e.g. idsbkgltb ranks 宀 #1.
        root = canon.get(char, char)
        is_direct_comp = (char in STROKE_NAMES) or (char != root) or (char in names and not forms.get(root))
        alias_weight = top if (char in STROKE_NAMES and 0x31C0 <= ord(char) <= 0x31EF) else (top if is_direct_comp else weight)
        for code in direct_alias:
            for mc in mspy_codes(code):
                if mc not in seen_mspy:
                    seen_mspy.add(mc)
                    ids_rows.append((char, mc, alias_weight))
        for code in found:
            for mc in mspy_codes(code):
                if mc not in seen_mspy:
                    seen_mspy.add(mc)
                    ids_rows.append((char, mc, weight))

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
        found.extend(code for code in regrouped_codes(char) + opened_codes(char) if not code[0].endswith('_') and code not in found)
        for code in found:
            parts_rows.append((char, ' '.join(code), top - rank[char]))
        if found:
            by_parts.add(char)

    # In the pinyin dictionary a name offers the forms before the full character, which has its own reading.
    # Standalone radicals with no separate forms (e.g. 宀) and CJK strokes get full component weight.
    component_rows = []
    seen_comp = set()
    for char in sorted(names):
        root = canon.get(char, char)
        for name, syls in names[char]:
            # Against the preset vocabulary: above a rare phrase (驟至, 411), below a common word (書信, 1303).
            if char in STROKE_NAMES:
                weight = 600 if 0x31C0 <= ord(char) <= 0x31EF else 500
            elif char == root:
                weight = 600 if (name.endswith('部') or not forms.get(root)) else 1
            elif (char, name) in direct:
                weight = 600
            else:
                weight = 550 - forms[root].index(char)
            key = (char, ' '.join(syls))
            if (char in rank or char in STROKE_NAMES) and key not in seen_comp:
                seen_comp.add(key)
                component_rows.append((char, key[1], weight))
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
    write(args.out / 'han_ids.dict.yaml', 'han_ids',
          '# IDS拆字：以各部件的拼音或部件名（及可選結構碼 lr/ud/…）輸入，如 quan miao / lr_ quan miao → 猫\n' + sources, ids_rows)
    ids_data_path = args.out / 'lua/component/ids_data.txt'
    ids_data_path.parent.mkdir(parents=True, exist_ok=True)
    # Show primary IDS decomposition (or stroke name), tone-marked reading(s), and Middle Chinese TUPA per character.
    comment_lines = []
    reading_count = 0
    tupa_count = 0
    for ch in all_ids_chars:
        ids_str = primary_ids.get(ch) or (STROKE_NAMES[ch][0][0] if ch in STROKE_NAMES else '')
        py_list = (
            pinyin_display.get(ch)
            or inherit_from_variants(ch, pinyin_display)
            or luna.get(ch)
            or romaji.get(ch)
            or romaji.get(unicodedata.normalize('NFKC', ch))
            or []
        )
        tupa_list = tupa.get(ch) or inherit_from_variants(ch, tupa)
        py_str = ','.join(list(dict.fromkeys(py_list))[:3])
        tupa_str = ','.join(tupa_list[:3])
        if py_str:
            reading_count += 1
        if tupa_str:
            tupa_count += 1
        if ids_str or py_str or tupa_str:
            comment_lines.append(f'{ch}\t{ids_str}\t{py_str}\t{tupa_str}\n')
    ids_data_path.write_text(''.join(comment_lines), encoding='utf8')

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
        'rows': {'components': len(component_rows), 'han_input': len(extra_rows), 'han_parts': len(parts_rows), 'han_ids': len(ids_rows), 'ids_comments': len(primary_ids), 'reading_comments': reading_count, 'tupa_comments': tupa_count},
        'names_outside_syllabary': skipped_names,
        'code_point_only': ''.join(ch for ch in rank if ch not in by_reading and ch not in by_parts),
    }
    (args.out / 'coverage.json').write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding='utf8')
    print(json.dumps({k: report[k] for k in ('coverage', 'rows')}, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
