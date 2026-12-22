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
assert_eq(mod._block_name(0x732B), "基本", "Basic block")
assert_eq(mod._block_name(0x3400), "擴A", "Ext A block")
assert_eq(mod._block_name(0x20000), "擴B", "Ext B block")
assert_eq(mod._block_name(0x30EDD), "擴G", "Ext G block")
assert_eq(mod._block_name(0x323B0), "擴J", "Ext J block")
assert_eq(mod._block_name(0x31D5), "筆畫", "Strokes block")
assert_eq(mod._block_name(0x304B), "平假名", "Hiragana block")
assert_eq(mod._block_name(0x1B170), "女書", "Nushu block")

-- Full comment formatting
local all_on = { show_pinyin = true, show_tupa = true, show_ids = true, show_unicode = true, show_block = true }
assert_eq(
  mod._format_comment("猫", { ids = "⿰犭苗", reading = "māo", tupa = "myew" }, all_on),
  "māo [myew] ⿰犭苗 U+732B 基本",
  "Full CJK comment with TUPA"
)
assert_eq(
  mod._format_comment("㇕", { ids = "横折", reading = "", tupa = "" }, all_on),
  "横折 U+31D5 筆畫",
  "Stroke without reading"
)
assert_eq(
  mod._format_comment("か", { ids = "", reading = "ka", tupa = "" }, all_on),
  "ka U+304B 平假名",
  "Kana without IDS"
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
  print("Sample 猫:", mod._format_comment("猫", mao, all_on))
  local dao = data["道"]
  assert(dao ~= nil and dao.reading ~= "" and dao.tupa ~= "", "道 should have reading and TUPA")
  print("Sample 道:", mod._format_comment("道", dao, all_on))
  local stroke = data["㇕"]
  assert(stroke ~= nil and stroke.ids ~= "", "㇕ should have stroke name")
  print("Sample ㇕:", mod._format_comment("㇕", stroke, all_on))
  local ka = data["か"]
  assert(ka ~= nil and ka.reading == "ka", "か should have deduplicated romaji 'ka', got " .. tostring(ka and ka.reading))
  print("Sample か:", mod._format_comment("か", ka, all_on))
  local biang = data["𰻝"]
  assert(biang ~= nil and biang.reading ~= "", "𰻝 should have reading")
  print("Sample 𰻝:", mod._format_comment("𰻝", biang, all_on))
end

print("ALL TESTS PASSED")
