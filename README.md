# rime-han-coverage

Rime dictionaries that reach every encoded character of [Han Input](https://github.com/mkpoli/han-input)
from MSPY double pinyin.

| Typed | Gives | Route |
| --- | --- | --- |
| `zbvi` (zou zhi) | 辶 | a component by the pinyin of its Chinese name |
| `~zbviub` (zou zhi · shou) | 道 | a character by its parts, each by reading or name |
| `idsqrmc`, `idslrqrmc` | 猫 (`māo,miáo,máo [myew] U+732B BMP`) | IDS lookup with optional IDC code (`lr` ⿰, `ud` ⿱, …) and reading / TUPA / Unicode / block comment |
| `~ka`, `~aj` | か, 𛀂 | kana by romaji or by source character; Nüshu by its Han character |
| `U8fb6` | 辶 | any character by code point |

Other groupings of a row or column work too, up to six for a character: 𥴹 is ⿱策貝, and `idsudcebz` (⿱ 策 貝) and `idsuuvucibz` (⿳ 𥫗 朿 貝) both give it.
Parts may also be typed in full, one after another, in up to eight ways for a character: 𥶟 (⿳𥫗品𠇍) is `idsvupnrfxn` (𥫗 品 人 ⺗) and `idsvukbkbkbrfxcdm` (竹 口 口 口 人 小 丶).

`out/coverage.json` counts what each route reaches and lists the characters left to the code point.

## IDC shorthands

In `ids` mode (`han_ids`) and `~` mode (`han_parts`), optional two-letter operator codes (matching [ids-input](https://github.com/mkpoli/ids-input)) narrow candidates by structure, and `lua/component/ids_comment.lua` displays each candidate's reading, Middle Chinese TUPA, Unicode code point, and Unicode block (`BMP`, `ExtA`–`ExtJ`, …; configurable via `ids_comment/show_pinyin`, `show_tupa`, `show_ids`, `show_unicode`, and `show_block`, with `show_ids` off by default).

| Code | IDC | Code | IDC | Code | IDC | Code | IDC |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `lr` | ⿰ | `ud` | ⿱ | `ll` | ⿲ | `uu` | ⿳ |
| `oc` | ⿴ | `od` | ⿵ | `ou` | ⿶ | `or` | ⿷ |
| `rd` | ⿸ | `ld` | ⿹ | `ru` | ⿺ | `xx` | ⿻ |
| `ol` | ⿼ | `lu` | ⿽ | `mi` | ⿾ | `ro` | ⿿ |
| `su` | ㇯ | | | | | | |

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

- Readings: Unihan 18.0.0 `kMandarin` and `kHanyuPinyin` (Unicode License v3); rime-luna-pinyin (LGPL-3.0); Middle Chinese TUPA (`tupa.tsv.gz` from Han Input / Qieyun).
- Parts and IDS corpus: [ids-input](https://github.com/mkpoli/ids-input) `ids-corpus.json.gz` (BabelStone IDS.TXT by Andrew West; CHISE IDS, GPL-2.0-or-later; Yibai IDS; `ids-project` editorial entries). The generated `han_parts` and `han_ids` dictionaries carry the CHISE licence.
- Component names and forms: the [ids-input](https://github.com/mkpoli/ids-input) tables (CC BY-SA 4.0), whose header lists rime-wanxiang, MyBox, tudien, Wikipedia and Wikidata; pinyin by pypinyin 0.55.0 (MIT).
- Kana and Nüshu: hentaigana.el (GPL-3.0-or-later), rime-hentaigana (Apache-2.0), Unicode character names, `unicode_nushu_data.csv` of 漢字音典 MCPDict.
- Code-point translator: `unicode.lua`, Shewer Lu, 2021 (MIT).
- Candidate comment layout and toggles (`show_pinyin`, `show_ids`, `show_unicode`, `show_block`): inspired by [Carlson24/librime-ids-reverse](https://github.com/Carlson24/librime-ids-reverse).

## Licence

Scripts, schemas, and Lua filters in this repository are released under the [MIT License](LICENSE). Generated dictionaries keep the licences of their upstream data sources listed above.
