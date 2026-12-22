-- ids_comment.lua
-- Attach reading (pinyin/romaji), Middle Chinese (TUPA), primary IDS decomposition,
-- Unicode code point, and Unicode block as candidate comment during han_ids / han_parts lookup.
-- Display layout and toggles follow Carlson24/librime-ids-reverse.

local data_map = nil

local BLOCKS = {
  { 0x4E00, 0x9FFF, "BMP" },
  { 0x3400, 0x4DBF, "ExtA" },
  { 0x20000, 0x2A6DF, "ExtB" },
  { 0x2A700, 0x2B73F, "ExtC" },
  { 0x2B740, 0x2B81F, "ExtD" },
  { 0x2B820, 0x2CEAF, "ExtE" },
  { 0x2CEB0, 0x2EBEF, "ExtF" },
  { 0x30000, 0x3134F, "ExtG" },
  { 0x31350, 0x323AF, "ExtH" },
  { 0x2EBF0, 0x2EE5F, "ExtI" },
  { 0x323B0, 0x3347F, "ExtJ" },
  { 0xF900, 0xFAFF, "Compat" },
  { 0x2F800, 0x2FA1F, "CompatSup" },
  { 0x2E80, 0x2EFF, "RadSup" },
  { 0x2F00, 0x2FDF, "Kangxi" },
  { 0x31C0, 0x31EF, "Strokes" },
  { 0x2FF0, 0x2FFF, "IDC" },
  { 0x3040, 0x309F, "Hira" },
  { 0x30A0, 0x30FF, "Kata" },
  { 0x31F0, 0x31FF, "KataExt" },
  { 0x1B000, 0x1B16F, "KanaExt" },
  { 0x1AFF0, 0x1AFFF, "KanaExtB" },
  { 0x1B170, 0x1B2FF, "Nushu" },
}

-- Decode the single UTF-8 code point of s; returns nil if empty or multi-char.
local function single_codepoint(s)
  local n = #s
  if n == 0 then
    return nil
  end
  local b1 = s:byte(1)
  if b1 < 0x80 then
    return n == 1 and b1 or nil
  elseif b1 >= 0xC2 and b1 <= 0xDF then
    if n ~= 2 then
      return nil
    end
    local b2 = s:byte(2)
    return (b1 - 0xC0) * 64 + (b2 - 0x80)
  elseif b1 >= 0xE0 and b1 <= 0xEF then
    if n ~= 3 then
      return nil
    end
    local b2, b3 = s:byte(2), s:byte(3)
    return (b1 - 0xE0) * 4096 + (b2 - 0x80) * 64 + (b3 - 0x80)
  elseif b1 >= 0xF0 and b1 <= 0xF4 then
    if n ~= 4 then
      return nil
    end
    local b2, b3, b4 = s:byte(2), s:byte(3), s:byte(4)
    return (b1 - 0xF0) * 262144 + (b2 - 0x80) * 4096 + (b3 - 0x80) * 64 + (b4 - 0x80)
  end
  return nil
end

local function block_name(cp)
  if not cp then
    return nil
  end
  for i = 1, #BLOCKS do
    local b = BLOCKS[i]
    if cp >= b[1] and cp <= b[2] then
      return b[3]
    end
  end
  return nil
end

local function load_data(path)
  local map = {}
  local f = io.open(path, "r")
  if not f then
    return map
  end
  for line in f:lines() do
    local ch, ids, reading, tupa = line:match("^([^\t]+)\t([^\t]*)\t([^\t]*)\t(.*)$")
    if not ch then
      ch, ids, reading = line:match("^([^\t]+)\t([^\t]*)\t(.*)$")
      tupa = ""
    end
    if not ch then
      ch, ids = line:match("^([^\t]+)\t(.+)$")
      reading = ""
      tupa = ""
    end
    if ch then
      map[ch] = { ids = ids or "", reading = reading or "", tupa = tupa or "" }
    end
  end
  f:close()
  return map
end

local function get_data()
  if data_map ~= nil then
    return data_map
  end
  local dir = rime_api and rime_api.get_user_data_dir and rime_api.get_user_data_dir() or "."
  data_map = load_data(dir .. "/lua/component/ids_data.txt")
  return data_map
end

local function get_bool(cfg, key, default)
  if not cfg then
    return default
  end
  local v = cfg:get_bool(key)
  if v == nil then
    return default
  end
  return v
end

local function get_opts(env)
  local cfg = env and env.engine and env.engine.schema and env.engine.schema.config
  return {
    show_pinyin = get_bool(cfg, "ids_comment/show_pinyin", true),
    show_tupa = get_bool(cfg, "ids_comment/show_tupa", true),
    show_ids = get_bool(cfg, "ids_comment/show_ids", false),
    show_unicode = get_bool(cfg, "ids_comment/show_unicode", true),
    show_block = get_bool(cfg, "ids_comment/show_block", true),
  }
end

local function format_comment(text, entry, opts)
  local parts = {}
  if opts.show_pinyin and entry and entry.reading ~= "" then
    parts[#parts + 1] = entry.reading
  end
  if opts.show_tupa and entry and entry.tupa ~= "" then
    parts[#parts + 1] = "[" .. entry.tupa .. "]"
  end
  if opts.show_ids and entry and entry.ids ~= "" then
    parts[#parts + 1] = entry.ids
  end
  local cp = (opts.show_unicode or opts.show_block) and single_codepoint(text) or nil
  if opts.show_unicode and cp then
    parts[#parts + 1] = string.format("U+%04X", cp)
  end
  if opts.show_block and cp then
    local blk = block_name(cp)
    if blk then
      parts[#parts + 1] = blk
    end
  end
  return table.concat(parts, " ")
end

local function tags_match(seg, env)
  if seg:has_tag("han_ids") or seg:has_tag("han_parts") then
    return true
  end
  local sid = env and env.engine and env.engine.schema and env.engine.schema.schema_id
  return (sid == "han_ids" or sid == "han_parts") and seg:has_tag("abc")
end

local function func(input, env)
  local map = get_data()
  local opts = get_opts(env)
  for cand in input:iter() do
    local extra = format_comment(cand.text, map[cand.text], opts)
    if extra ~= "" then
      local target = cand:get_genuine()
      if target.comment and target.comment ~= "" then
        if not target.comment:find(extra, 1, true) then
          target.comment = target.comment .. " " .. extra
        end
      else
        target.comment = extra
      end
    end
    yield(cand)
  end
end

return {
  func = func,
  tags_match = tags_match,
  _single_codepoint = single_codepoint,
  _block_name = block_name,
  _load_data = load_data,
  _format_comment = format_comment,
}
