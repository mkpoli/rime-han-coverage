"""Install the dictionaries and the lookup into a Rime user folder that types MSPY double pinyin.

    python install.py <rime-user-dir>

Copies out/ and rime/, lists the two dictionaries in luna_pinyin.extended, patches double_pinyin_mspy
and names the code-point translator in rime.lua. Running it again changes nothing.
"""
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).parent
target = Path(sys.argv[1])

for src in [
    *(HERE / 'out').rglob('*.dict.yaml'),
    *(HERE / 'out').rglob('*.txt'),
    *(HERE / 'rime').glob('*.yaml'),
    *(HERE / 'rime').rglob('*.lua'),
]:
    base = HERE / 'out' if (HERE / 'out') in src.parents else HERE / 'rime'
    dst = target / src.relative_to(base)
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dst)

extended = target / 'luna_pinyin.extended.dict.yaml'
text = extended.read_text(encoding='utf8')
for name, note in (('components', '部件名：走之 → 辶'), ('han_input', '朙月拼音未收的字')):
    entry = f'luna_pinyin.extended/luna_pinyin.{name}'
    if not re.search(rf'^\s*- {re.escape(entry)}\b', text, re.M):
        text = text.replace('\n...', f'\n  - {entry} # {note}\n...', 1)
extended.write_text(text, encoding='utf8', newline='')

PATCH = '''  # 部件拆字：~ 後以雙拼打各部件的讀音或部件名（走之 首 → 道）
  # IDS 拆字：ids 後以雙拼打部件讀音/部件名，可選結構碼 lr/ud/…（idsqrmc / idslrqrmc → 猫）
  "schema/dependencies/+":
    - han_parts
    - han_ids
  "engine/segmentors/@before 2": affix_segmentor@han_parts
  "engine/segmentors/@before 3": affix_segmentor@han_ids
  "engine/translators/+":
    - script_translator@han_parts
    - table_translator@han_ids
    - lua_translator@unicode
  "engine/filters/+":
    - lua_filter@ids_comment
  ids_comment:
    show_pinyin: true
    show_tupa: true
    show_ids: false
    show_unicode: true
    show_block: true
  han_parts:
    tag: han_parts
    dictionary: han_parts
    prefix: "~"
    tips: "〔部件〕"
    enable_user_dict: false
    enable_sentence: false
    enable_completion: true
    enable_word_completion: true
    preedit_format:
      __include: double_pinyin_mspy.schema:/translator/preedit_format
  han_ids:
    tag: han_ids
    dictionary: han_ids
    prefix: "ids"
    tips: "〔IDS〕"
    enable_user_dict: false
    enable_sentence: false
    enable_encoder: false
    encode_commit_history: false
    enable_completion: true
  "recognizer/patterns/han_parts": "^~[a-z;' ]*$"
  "recognizer/patterns/han_ids": "^ids[a-z;' ]*$"
  # 碼位：U 後接十六進制（U8fb6 → 辶）
  "recognizer/patterns/unicode": "^U[0-9a-f]*$"
'''
custom = target / 'double_pinyin_mspy.custom.yaml'
raw = custom.read_bytes().decode('utf8')
eol = '\r\n' if '\r\n' in raw else '\n'
lines = raw.replace('\r\n', '\n').rstrip('\n').split('\n')
marker = '  # 部件拆字：'
if marker in raw:
    idx = next(i for i, l in enumerate(lines) if l.startswith(marker))
    lines = lines[:idx]
else:
    lines = [l for l in lines if 'recognizer/patterns/unicode' not in l
             and not re.match(r'\s*#\s*("engine/translators":|- lua_translator@unicode)', l)]
lines += PATCH.rstrip('\n').split('\n')
custom.write_bytes((eol.join(lines) + eol).encode('utf8'))

lua = target / 'rime.lua'
required_lua = [
    "unicode = require('component/unicode')",
    "ids_comment = require('component/ids_comment')",
]
have = lua.read_text(encoding='utf8') if lua.exists() else ''
kept = [
    l for l in have.splitlines()
    if l.strip()
    and l.strip() != "uincode = require('component/unicode')"
    and l.strip() not in required_lua
]
lua.write_text('\n'.join([*kept, *required_lua]) + '\n', encoding='utf8')
