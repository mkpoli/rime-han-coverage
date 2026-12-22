-- Unit tests for rime/lua/component/ids_comment.lua
local mod = dofile("rime/lua/component/ids_comment.lua")

local function assert_eq(actual, expected, msg)
  if actual ~= expected then
    error(string.format("%s: expected %q, got %q", msg, tostring(expected), tostring(actual)), 2)
  end
end

-- UTF-8 single codepoint decoding across BMP, SMP, SIP, TIP
assert_eq(mod._single_codepoint("A"), 0x41, "ASCII")
assert_eq(mod._single_codepoint("猫"), 0x732B, "BMP CJK")
assert_eq(mod._single_codepoint("㐀"), 0x3400, "Ext A")
assert_eq(mod._single_codepoint("𠀀"), 0x20000, "Ext B (4-byte UTF-8)")
assert_eq(mod._single_codepoint("𰻝"), 0x30EDD, "Ext G (4-byte UTF-8)")
assert_eq(mod._single_codepoint("㇕"), 0x31D5, "CJK Stroke")
assert_eq(mod._single_codepoint("か"), 0x304B, "Hiragana")
assert_eq(mod._single_codepoint("猫狗"), nil, "Multi-char returns nil")
assert_eq(mod._single_codepoint(""), nil, "Empty returns nil")

-- Unicode block labels
assert_eq(mod._block_name(0x732B), "BMP", "Basic block")
assert_eq(mod._block_name(0x3400), "ExtA", "Ext A block")
assert_eq(mod._block_name(0x20000), "ExtB", "Ext B block")
assert_eq(mod._block_name(0x30EDD), "ExtG", "Ext G block")
assert_eq(mod._block_name(0x323B0), "ExtJ", "Ext J block")
assert_eq(mod._block_name(0x31D5), "Strokes", "Strokes block")
assert_eq(mod._block_name(0x304B), "Hira", "Hiragana block")
assert_eq(mod._block_name(0x1B170), "Nushu", "Nushu block")

-- Default comment formatting (show_ids off by default)
local default_opts = { show_pinyin = true, show_tupa = true, show_ids = false, show_unicode = true, show_block = true }
assert_eq(
  mod._format_comment("猫", { ids = "⿰犭苗", reading = "māo", tupa = "myew" }, default_opts),
  "māo [myew] U+732B BMP",
  "Default CJK comment with TUPA"
)
assert_eq(
  mod._format_comment("㇕", { ids = "横折", reading = "", tupa = "" }, default_opts),
  "U+31D5 Strokes",
  "Stroke without reading"
)
assert_eq(
  mod._format_comment("か", { ids = "", reading = "ka", tupa = "" }, default_opts),
  "ka U+304B Hira",
  "Kana without IDS"
)
assert_eq(
  mod._format_comment("猫", { ids = "⿰犭苗", reading = "māo", tupa = "myew" }, {
    show_pinyin = true, show_tupa = true, show_ids = true, show_unicode = true, show_block = true,
  }),
  "māo [myew] ⿰犭苗 U+732B BMP",
  "With show_ids enabled"
)
assert_eq(
  mod._format_comment("猫", { ids = "⿰犭苗", reading = "māo", tupa = "myew" }, {
    show_pinyin = true, show_tupa = false, show_ids = false, show_unicode = true, show_block = false,
  }),
  "māo U+732B",
  "Selective toggles"
)

-- Verify built ids_data.txt if present
local data = mod._load_data("out/lua/component/ids_data.txt")
if next(data) then
  local mao = data["猫"]
  assert(mao ~= nil, "Built data should contain 猫")
  assert(mao.ids ~= "", "猫 should have IDS")
  assert(mao.reading ~= "", "猫 should have reading")
  assert(mao.tupa ~= "", "猫 should have TUPA")
  print("Sample 猫:", mod._format_comment("猫", mao, default_opts))
  local dao = data["道"]
  assert(dao ~= nil and dao.reading ~= "" and dao.tupa ~= "", "道 should have reading and TUPA")
  print("Sample 道:", mod._format_comment("道", dao, default_opts))
  local stroke = data["㇕"]
  assert(stroke ~= nil and stroke.ids ~= "", "㇕ should have stroke name")
  print("Sample ㇕:", mod._format_comment("㇕", stroke, default_opts))
  local ka = data["か"]
  assert(ka ~= nil and ka.reading == "ka", "か should have deduplicated romaji 'ka', got " .. tostring(ka and ka.reading))
  print("Sample か:", mod._format_comment("か", ka, default_opts))
  local biang = data["𰻝"]
  assert(biang ~= nil and biang.reading ~= "", "𰻝 should have reading")
  print("Sample 𰻝:", mod._format_comment("𰻝", biang, default_opts))
  -- Variant-inherited pinyin and TUPA
  local shi = data["实"]
  assert(shi ~= nil and shi.tupa ~= "", "实 should inherit TUPA from 實")
  print("Sample 实:", mod._format_comment("实", shi, default_opts))
  local fa = data["发"]
  assert(fa ~= nil and fa.tupa ~= "", "发 should inherit TUPA from 發/髮")
  print("Sample 发:", mod._format_comment("发", fa, default_opts))
  local dao_v = data["𨕥"]
  assert(dao_v ~= nil and dao_v.reading ~= "" and dao_v.tupa ~= "", "𨕥 should inherit reading and TUPA from 道")
  print("Sample 𨕥:", mod._format_comment("𨕥", dao_v, default_opts))
  local dao_v2 = data["𲅾"]
  assert(dao_v2 ~= nil and dao_v2.reading ~= "" and dao_v2.tupa ~= "", "𲅾 should inherit reading and TUPA from 導")
  print("Sample 𲅾:", mod._format_comment("𲅾", dao_v2, default_opts))
end

print("ALL TESTS PASSED")
