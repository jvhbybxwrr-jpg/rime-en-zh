-- en_sent.lua
-- Rime Lua components for the en_sent schema （英打中文·整句）.
--
-- Forward mode (default): the whole English sentence is one segment.
--   candidate 1  = full-sentence Chinese translation (live, from en_engine)
--   candidates 2+ = English completions / corrections for the word being
--                   typed (selecting one rewrites the input, never commits)
--   last         = the English sentence itself (commit as-is fallback)
-- Reverse mode (option en_reverse, toggled by Control+space / F9):
--   behaves like a normal Chinese IME — pinyin candidates from
--   luna_pinyin_simp in their normal order — except every Chinese
--   candidate carries its English equivalent as its comment (shown on
--   the right of the candidate row). Digits / Space / Return select and
--   commit the Chinese, exactly like the stock IME. Candidates are
--   converted to Simplified (see en_t2s_data) because a Component query
--   bypasses the luna_pinyin_simp simplifier filter.
--
-- Component tables returned at the bottom; rime.lua binds them to the
-- global names referenced by en_sent.schema.yaml.

local engine = require("en_engine")
local rev_data = require("en_rev_data")
local t2s_data = require("en_t2s_data")

-- Hand fixes where the dictionary layers pick a misleading first gloss.
local rev_override = {
  ["餐"] = { "meal" },
  ["货"] = { "goods" },
}

-- Broader zh->en layers, lazy-loaded on first reverse-mode use so the
-- forward mode never pays for them: en_rev_data2 (ECDICT inversion) and
-- en_rev_data3 (CC-CEDICT: single characters, variant words).
local rev2, rev3
local function rev_lookup(text)
  local lst = rev_override[text] or rev_data[text]
  if lst then return lst end
  if rev2 == nil then
    local ok2, m2 = pcall(require, "en_rev_data2")
    rev2 = ok2 and m2 or false
    local ok3, m3 = pcall(require, "en_rev_data3")
    rev3 = ok3 and m3 or false
  end
  if rev2 and rev2[text] then return rev2[text] end
  if rev3 and rev3[text] then return rev3[text] end
  return nil
end

-- ProcessResult values (rime::ProcessResult). Do NOT rely on the
-- kRejected/kAccepted/kNoop globals: they are not defined in every
-- librime-lua build bundled with Weasel, and returning nil makes
-- LuaProcessor fail the key event (the key is then rejected and goes
-- straight to the application as raw text).
local PROC_REJECTED, PROC_ACCEPTED, PROC_NOOP = 0, 1, 2

local M = {}

local function in_reverse(env)
  local ok, v = pcall(function()
    return env.engine.context:get_option("en_reverse")
  end)
  return ok and v == true
end

-- ================= sentence translator (forward) =================

local function sent_translator(input, seg, env)
  if not seg:has_tag("abc") then return end
  if env ~= nil and in_reverse(env) then return end
  if env ~= nil then
    local ok, ascii = pcall(function()
      return env.engine.context:get_option("ascii_mode")
    end)
    if ok and ascii then return end
  end

  local raw = input or ""
  local lower = raw:lower()

  -- candidate 1: the whole-sentence translation
  local eff = engine.effective(lower)
  if eff ~= "" then
    local zh = engine.translate(eff)
    if zh ~= nil and zh ~= "" then
      local cand = Candidate("en_sent", seg.start, seg._end, zh, "整句翻译")
      cand.quality = 100
      yield(cand)
    end
  end

  -- candidates 2+: completions / corrections for the word being typed
  -- (suppressed while a possessive is being typed — tom's / students' —
  -- where the trailing fragment after the apostrophe is not a new word)
  if lower:sub(-1) ~= " " and not lower:match("'s?$") and not lower:match("'%a+$") then
    local last = lower:match("(%a+)$")
    if last ~= nil and #last >= 1 then
      local comps = engine.complete(last)
      for _, comp in ipairs(comps) do
        if comp ~= last then
          -- the comment shows the word's Chinese translation, so the
          -- completion row doubles as a mini dictionary while typing
          local zh = engine.word_zh(comp)
          local cand = Candidate("en_completion", seg._end - #last, seg._end,
                                 comp, (zh ~= nil and zh ~= "") and zh or "选词")
          cand.quality = 90
          yield(cand)
        end
      end
    end
  end

  -- last resort: commit the English sentence as typed
  local trimmed = lower:match("^%s*(.-)%s*$")
  if trimmed ~= nil and trimmed ~= "" then
    local cand = Candidate("en_raw", seg.start, seg._end,
                           (raw:match("^%s*(.-)%s*$") or raw), "英文原文")
    cand.quality = 10
    yield(cand)
  end
end

M.translator = sent_translator

-- ================= reverse translator (pinyin -> zh + en) =================

local rev = {}

function rev.init(env)
  local ok, tran = pcall(function()
    local schema = Schema("luna_pinyin_simp")
    return Component.Translator(env.engine, schema, "translator",
                                "script_translator")
  end)
  if ok then env.en_rev_py = tran end
end

-- Traditional -> Simplified, character by character (UTF-8 aware).
local function to_simplified(s)
  local out, changed = {}, false
  for _, cp in utf8.codes(s) do
    local ch = utf8.char(cp)
    local rep = t2s_data[ch]
    if rep ~= nil then
      out[#out + 1] = rep
      changed = true
    else
      out[#out + 1] = ch
    end
  end
  if not changed then return s end
  return table.concat(out)
end

-- Longest reverse-dictionary key, in characters (caps the gloss scan).
local REV_MAXKEY = 1
for k in pairs(rev_data) do
  local n = utf8.len(k) or 0
  if n > REV_MAXKEY and n <= 6 then REV_MAXKEY = n end
end

-- English annotation for a Chinese candidate: the dictionary equivalent
-- for a word; for a sentence-length candidate, a word-by-word gloss
-- built by greedy longest-match over the reverse dictionary (shown only
-- when every character is covered, so partial nonsense stays blank).
local function annotate(text)
  local list = rev_lookup(text)
  if list ~= nil and #list > 0 then
    if #list == 1 then return list[1] end
    return list[1] .. " / " .. list[2]
  end
  local chars = {}
  for _, cp in utf8.codes(text) do chars[#chars + 1] = utf8.char(cp) end
  if #chars < 2 then return "" end
  local pieces, uncovered, i = {}, 0, 1
  while i <= #chars do
    local hit, hitLen = nil, 0
    for len = math.min(REV_MAXKEY, #chars - i + 1), 1, -1 do
      local l = rev_lookup(table.concat(chars, "", i, i + len - 1))
      if l ~= nil and #l > 0 then
        hit, hitLen = l[1], len
        break
      end
    end
    if hit ~= nil then
      pieces[#pieces + 1] = hit
      i = i + hitLen
    else
      uncovered = uncovered + 1
      i = i + 1
    end
  end
  if #pieces >= 2 and uncovered == 0 then
    return table.concat(pieces, " ")
  end
  return ""
end

function rev.func(input, seg, env)
  if not seg:has_tag("abc") then return end
  if not in_reverse(env) then return end
  local tran = env.en_rev_py
  if tran == nil then return end

  local translation = tran:query(input, seg)
  if translation == nil then return end

  -- Normal luna order, converted to Simplified, duplicates collapsed
  -- (a traditional and a simplified variant of the same word become one
  -- candidate — the first occurrence wins, so Simplified comes first).
  local seen, texts = {}, {}
  for cand in translation:iter() do
    local text = cand.text
    if text ~= nil and text ~= "" then
      local okc, simp = pcall(to_simplified, text)
      if not okc or simp == nil or simp == "" then simp = text end
      if not seen[simp] then
        seen[simp] = true
        texts[#texts + 1] = simp
        if #texts >= 24 then break end
      end
    end
  end

  for i, text in ipairs(texts) do
    local oka, comment = pcall(annotate, text)
    if not oka or comment == nil then comment = "" end
    local cand = Candidate("en_rev_zh", seg.start, seg._end, text, comment)
    cand.quality = 1000 - i
    yield(cand)
  end
end

function rev.fini(env)
  env.en_rev_py = nil
end

M.rev_translator = rev

-- ================= processor =================
-- Return: commit the translation (forward) / the Chinese word (reverse).
-- Space in reverse mode: confirm current selection (space is part of the
-- speller alphabet in this schema, so it must be intercepted here).
-- Digits in forward mode: if the target candidate is an English
-- completion, rewrite the current word in the input instead of
-- committing it.

local proc = {}

local function commit_current(ctx)
  ctx:confirm_current_selection()
  ctx:commit()
end

local function active_segment(ctx)
  local comp = ctx.composition
  if comp == nil or comp:empty() then return nil end
  return comp:back()
end

local function menu_candidate(ctx, idx)
  local seg = active_segment(ctx)
  if seg == nil or seg.menu == nil then return nil end
  seg.menu:prepare(9)
  if idx >= seg.menu:candidate_count() then return nil end
  return seg.menu:get_candidate_at(idx)
end

local function proc_impl(key_event, env)
  if key_event:release() then return PROC_NOOP end
  local ctx = env.engine.context
  if not ctx:is_composing() then return PROC_NOOP end
  if key_event:ctrl() or key_event:alt() then return PROC_NOOP end

  local repr = key_event:repr()
  local reverse = ctx:get_option("en_reverse")

  if repr == "Return" or repr == "KP_Enter" then
    if key_event:shift() then return PROC_NOOP end
    -- Both modes: commit the highlighted candidate (forward: the
    -- sentence translation; reverse: the Chinese word, like a normal
    -- Chinese IME).
    commit_current(ctx)
    return PROC_ACCEPTED
  end

  if reverse and repr == "space" then
    commit_current(ctx)
    return PROC_ACCEPTED
  end

  if not reverse and #repr == 1 and repr >= "1" and repr <= "9" then
    local idx = tonumber(repr) - 1
    local cand = nil
    pcall(function() cand = menu_candidate(ctx, idx) end)
    if cand ~= nil and cand.type == "en_completion" then
      local rewritten = pcall(function()
        local input = ctx.input
        local caret = ctx.caret_pos
        local before = input:sub(1, caret)
        local last = before:match("(%a+)$")
        if last == nil then error("no word") end
        for _ = 1, #last do ctx:pop_input(1) end
        ctx:push_input(cand.text .. " ")
      end)
      if rewritten then return PROC_ACCEPTED end
    end
    return PROC_NOOP
  end

  return PROC_NOOP
end

-- Defensive wrapper: a runtime error in the processor must never break
-- typing altogether (a failed LuaProcessor key event is rejected by the
-- engine and the raw key goes straight to the application). On error,
-- log it and let the other processors handle the key.
function proc.func(key_event, env)
  local ok, result = pcall(proc_impl, key_event, env)
  if ok and type(result) == "number" then return result end
  if not ok and log ~= nil and log.error ~= nil then
    log.error("en_sent_processor error: " .. tostring(result))
  end
  return PROC_NOOP
end

M.processor = proc

return M
