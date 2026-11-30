-- End bridge present: start paused. Legacy clients retain automatic mode.
AUTOCOMBAT_ENABLED = not (window ~= nil and
    type(window.autocombatendstate) == "function")
AUTOCOMBAT_PAGE = nil
AUTOCOMBAT_FIRST_SLOT = 0
AUTOCOMBAT_LAST_SLOT = 5
AUTOCOMBAT_INTERVAL_MS = 550
AUTOCOMBAT_LAST_TIME = nil
AUTOCOMBAT_SLOT = AUTOCOMBAT_FIRST_SLOT
AUTOCOMBAT_TARGET = 0
AUTOCOMBAT_VERSION = 3
AUTOCOMBAT_STATE = "paused"
AUTOCOMBAT_LAST_ERROR = nil
AUTOCOMBAT_ATTEMPTS = 0
local target_source = nil
local end_was_down = true
local end_was_foreground = false
local guard_target, guard_seen = 0, nil
local trace_remaining = 0
local wait_since, wait_reported = nil, false

local function reset_rotation()
  AUTOCOMBAT_SLOT = AUTOCOMBAT_FIRST_SLOT
  AUTOCOMBAT_TARGET = 0
  AUTOCOMBAT_PAGE = nil
  target_source = nil
  guard_target, guard_seen = 0, nil
end

local function local_message(message)
  local chat = WND_CHAT_CONTENT_0
  if SYSTEM_CUR_CHANNEL == 1 then chat = WND_CHAT_CONTENT_1 end
  if SYSTEM_CUR_CHANNEL == 2 then chat = WND_CHAT_CONTENT_2 end
  if SYSTEM_CUR_CHANNEL == 3 then chat = WND_CHAT_CONTENT_3 end
  if type(chat) == "number" and chat ~= 0 and window.isexist(chat) and
      type(window.addline) == "function" then
    window.addline(chat, message)
  end
end

local function show_status()
  if AUTOCOMBAT_ENABLED then
    local_message("AutoCombat v3: ON (End: OFF)")
  else
    local_message("AutoCombat v3: OFF (End: ON)")
  end
end

local function check_end_key()
  if window == nil or type(window.autocombatendstate) ~= "function" then
    return
  end
  local ok, down, foreground, modifier = pcall(window.autocombatendstate)
  if not ok or type(down) ~= "boolean" or type(foreground) ~= "boolean" or
      type(modifier) ~= "boolean" then
    AUTOCOMBAT_ENABLED = false
    end_was_down = true
    end_was_foreground = false
    reset_rotation()
    return
  end
  local pressed = down and not end_was_down and foreground and
      end_was_foreground and not modifier
  -- Track even in the background: refocusing while holding End cannot toggle.
  end_was_down = down
  end_was_foreground = foreground
  if pressed then
    AUTOCOMBAT_ENABLED = not AUTOCOMBAT_ENABLED
    reset_rotation()
    trace_remaining = AUTOCOMBAT_ENABLED and 6 or 0
    wait_since, wait_reported = nil, false
    -- Keep LAST_TIME so fast toggles cannot bypass the skill interval.
    pcall(show_status)
  end
end

local function selected_monster()
  if type(WND_DEAD_OPTION) == "number" and WND_DEAD_OPTION ~= 0 and
      window.isexist(WND_DEAD_OPTION) then
    return 0
  end
  local target_window = window.find(0, 509)
  if type(target_window) ~= "number" or target_window == 0 or
      not window.isexist(target_window) or
      not window.isvisible(target_window) then
    return 0
  end
  local name_window = window.find(target_window, 510)
  local health_window = window.find(target_window, 511)
  if type(name_window) ~= "number" or name_window == 0 or
      type(health_window) ~= "number" or health_window == 0 or
      not window.isexist(name_window) or not window.isexist(health_window) then
    return 0
  end
  local target = window.getappdata(name_window)
  if type(target) ~= "number" or target == 0 then
    return 0
  end
  return target
end

local function combat_target()
  if type(WND_DEAD_OPTION) == "number" and WND_DEAD_OPTION ~= 0 and
      window.isexist(WND_DEAD_OPTION) then
    return 0
  end
  if type(window.autocombatguardtarget) == "function" and
      type(window.autocombatguardcast) == "function" and
      type(game.getrobotvar_bool) == "function" and
      game.getrobotvar_bool(2200) then
    if game.getrobotvar_bool(1001) then
      local target = window.autocombatguardtarget()
      if type(target) ~= "number" then error("guardian target unavailable") end
      local now = window.getclock()
      if target ~= 0 then
        guard_target, guard_seen = target, now
        return target, "guardian"
      end
      -- The engine clears action/command fields after dispatch, including
      -- during the cast animation. Bridge only a short gap for the SAME live
      -- current monster; an old target never arms or renews this lease.
      if guard_seen ~= nil and window.getclockdur(guard_seen, now) <= 1100 and
          type(window.autocombatguardcurrent) == "function" and
          window.autocombatguardcurrent() == guard_target then
        return guard_target, "guardian"
      end
    end
  end
  guard_target, guard_seen = 0, nil
  return selected_monster(), "selected"
end

function OnAutoCombatTick(dwID, dwCmdID, dwParam, pParam)
  check_end_key()
  if game == nil or window == nil or AUTOCOMBAT_ENABLED ~= true then
    AUTOCOMBAT_STATE = "paused"
    reset_rotation()
    return 1
  end

  local valid, target, source = pcall(combat_target)
  if not valid or target == 0 then
    AUTOCOMBAT_STATE = valid and "waiting target" or "target read error"
    if not valid then
      AUTOCOMBAT_LAST_ERROR = tostring(target)
      reset_rotation()
    end
    -- No cast without a current target. Keep the next slot across gaps/kills.
    AUTOCOMBAT_TARGET = 0
    local now = window.getclock()
    if wait_since == nil then wait_since = now end
    if not wait_reported and window.getclockdur(wait_since, now) >= 2000 then
      pcall(local_message, "AutoCombat v3: " .. AUTOCOMBAT_STATE)
      wait_reported = true
    end
    return 1
  end

  local page = QUICK_COMMAND_PAGE or 0
  if page ~= 0 and page ~= 1 then
    AUTOCOMBAT_STATE = "invalid hotbar page"
    reset_rotation()
    return 1
  end
  if page ~= AUTOCOMBAT_PAGE then
    AUTOCOMBAT_SLOT = AUTOCOMBAT_FIRST_SLOT
  end
  AUTOCOMBAT_TARGET = target
  AUTOCOMBAT_PAGE = page
  target_source = source
  wait_since = nil

  local now = window.getclock()
  if AUTOCOMBAT_LAST_TIME ~= nil and
      window.getclockdur(AUTOCOMBAT_LAST_TIME, now) < AUTOCOMBAT_INTERVAL_MS then
    return 1
  end

  AUTOCOMBAT_LAST_TIME = now
  local ok, result
  if source == "guardian" then
    ok, result = pcall(window.autocombatguardcast, page, AUTOCOMBAT_SLOT, target)
  elseif type(game.usequickkey) == "function" then
    ok, result = pcall(game.usequickkey, page, AUTOCOMBAT_SLOT)
  end
  AUTOCOMBAT_ATTEMPTS = AUTOCOMBAT_ATTEMPTS + 1
  AUTOCOMBAT_STATE = "F" .. (AUTOCOMBAT_SLOT + 1) .. " requested (" .. source .. ")"
  if not ok then
    AUTOCOMBAT_STATE = "F" .. (AUTOCOMBAT_SLOT + 1) .. " call error"
    AUTOCOMBAT_LAST_ERROR = tostring(result)
  elseif source == "guardian" and result ~= true then
    AUTOCOMBAT_STATE = "F" .. (AUTOCOMBAT_SLOT + 1) .. " skipped (guardian)"
  end
  if trace_remaining > 0 then
    pcall(local_message, "AutoCombat v3: " .. AUTOCOMBAT_STATE)
    trace_remaining = trace_remaining - 1
  end
  AUTOCOMBAT_SLOT = AUTOCOMBAT_SLOT + 1
  if AUTOCOMBAT_SLOT > AUTOCOMBAT_LAST_SLOT then
    AUTOCOMBAT_SLOT = AUTOCOMBAT_FIRST_SLOT
  end
  return 1
end

local old_char_update = OnUpdateCharMagicState
function OnUpdateCharMagicState(dwID, dwCmdID, dwParam, pParam)
  if old_char_update ~= nil then
    old_char_update(dwID, dwCmdID, dwParam, pParam)
  end
  OnAutoCombatTick(dwID, dwCmdID, dwParam, pParam)
  return 1
end

local old_message_update = OnUpdateMessage
function OnUpdateMessage(dwID, dwCmdID, dwParam, pParam)
  if old_message_update ~= nil then
    old_message_update(dwID, dwCmdID, dwParam, pParam)
  end
  OnAutoCombatTick(dwID, dwCmdID, dwParam, pParam)
  return 1
end
