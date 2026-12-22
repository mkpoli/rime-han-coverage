# rime-han-coverage

Rime dictionaries that reach every encoded character of [Han Input](https://github.com/mkpoli/han-input)
from MSPY double pinyin.

| Typed | Gives | Route |
| --- | --- | --- |
| `zbvi` (zou zhi) | 辶 | a component by the pinyin of its Chinese name |
| `~zbviub` (zou zhi · shou) | 道 | a character by its parts, each by reading or name |
| `idsqrmc`, `idslrqrmc` | 猫 (`⿰犭苗`) | IDS lookup with optional IDC code (`lr` ⿰, `ud` ⿱, …) and IDS comment |
| `~ka`, `~aj` | か, 𛀂 | kana by romaji or by source character; Nüshu by its Han character |
| `U8fb6` | 辶 | any character by code point |

`out/coverage.json` counts what each route reaches and lists the characters left to the code point.

## Build and install

```sh
uv run build.py --han-input <han-input>/app/public/data \
    --ids-corpus <ids-input>/data/ids-corpus.json.gz \
    --component-names <ids-input>/data/component-names.tsv \
    --component-forms <ids-input>/data/component-forms.tsv --out out
python install.py <rime-user-dir>    # then redeploy Rime
```

`test/rime_console.py` types key sequences into a librime session and prints the candidates.

## Sources

- Readings: Unihan 18.0.0 `kMandarin` and `kHanyuPinyin` (Unicode License v3); rime-luna-pinyin (LGPL-3.0).
- Parts: BabelStone IDS.TXT (Andrew West); CHISE IDS (GPL-2.0-or-later). The generated `han_parts` dictionary carries the CHISE licence.
- Component names and forms: the [ids-input](https://github.com/mkpoli/ids-input) tables (CC BY-SA 4.0), whose header lists rime-wanxiang, MyBox, tudien, Wikipedia and Wikidata; pinyin by pypinyin 0.55.0 (MIT).
- Kana and Nüshu: hentaigana.el (GPL-3.0-or-later), rime-hentaigana (Apache-2.0), Unicode character names, `unicode_nushu_data.csv` of 漢字音典 MCPDict.
- Code-point translator: `unicode.lua`, Shewer Lu, 2021 (MIT).
