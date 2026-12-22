-- ids_comment.lua
-- Attach the primary IDS decomposition (from ids-input) as candidate comment
-- during han_ids / han_parts lookup.

local ids_map = nil

local function load_ids()
  if ids_map ~= nil then
    return ids_map
  end
  ids_map = {}
  local path = rime_api.get_user_data_dir() .. "/lua/component/ids_data.txt"
  local f = io.open(path, "r")
  if not f then
    return ids_map
  end
  for line in f:lines() do
    local ch, ids = line:match("^([^\t]+)\t(.+)$")
    if ch and ids then
      ids_map[ch] = ids
    end
  end
  f:close()
  return ids_map
end

local function tags_match(seg, env)
  return seg:has_tag("han_ids") or seg:has_tag("han_parts")
end

local function func(input, env)
  local map = load_ids()
  for cand in input:iter() do
    local ids = map[cand.text]
    if ids then
      local target = cand:get_genuine()
      if target.comment and target.comment ~= "" then
        if not target.comment:find(ids, 1, true) then
          target.comment = target.comment .. " " .. ids
        end
      else
        target.comment = ids
      end
    end
    yield(cand)
  end
end

return { func = func, tags_match = tags_match }
