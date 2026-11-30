local function test_source(source)
  game = {used = {}, attempted = {}, error_slot = -1}
  window = {clock = 0, handles = {}, roots = {}, fail_read = false}
  WND_NPCINFO = 0
  WND_DEAD_OPTION = 0
  QUICK_COMMAND_PAGE = 0

  function game.getrobotvar_bool()
    error("target gating must not depend on the guardian switch")
  end

  function game.usequickkey(page, slot)
    game.attempted[#game.attempted + 1] = {page, slot}
    if slot == game.error_slot then
      error("skill unavailable")
    end
    game.used[#game.used + 1] = {page, slot}
  end

  function window.isexist(handle)
    return window.handles[handle] ~= nil
  end

  function window.isvisible(handle)
    return window.handles[handle].visible
  end

  function window.find(handle, child)
    if handle == 0 then
      return window.roots[child] or 0
    end
    return window.handles[handle].children[child] or 0
  end

  function window.getappdata(handle)
    if window.fail_read then
      error("target read failed")
    end
    return window.handles[handle].data
  end

  function window.getclock()
    return window.clock
  end

  function window.getclockdur(start, finish)
    if finish < start then
      return 4294967295 - start + finish
    end
    return finish - start
  end

  local char_updates = 0
  local message_updates = 0
  OnUpdateCharMagicState = function()
    char_updates = char_updates + 1
  end
  OnUpdateMessage = function()
    message_updates = message_updates + 1
  end

  assert(loadfile(source))()

  local function tick(delay)
    window.clock = (window.clock + (delay or 550)) % 4294967296
    OnUpdateCharMagicState(0, 0, 0, 0)
    OnUpdateMessage(0, 0, 0, 0)
  end

  local function select_monster(target)
    window.roots[509] = 100
    window.handles[100] = {visible = true, children = {[510] = 101, [511] = 102}}
    window.handles[101] = {data = target}
    window.handles[102] = {}
  end

  local function expect_no_cast()
    local count = #game.attempted
    tick()
    assert(#game.attempted == count, "no valid selected monster must mean no casts")
    assert(AUTOCOMBAT_TARGET == 0)
  end

  expect_no_cast()
  WND_NPCINFO = 100
  expect_no_cast()
  window.handles[100] = {visible = true, children = {[521] = 101}}
  window.roots[520] = 100
  window.handles[101] = {data = 99}
  expect_no_cast()
  window.handles[100].children = {[948] = 101}
  window.roots[947] = 100
  expect_no_cast()

  select_monster(12345)
  for slot = 0, 5 do
    tick()
    assert(#game.used == slot + 1)
    assert(game.used[#game.used][2] == slot, "must rotate F1 through F6")
    assert(game.used[#game.used][1] == 0)
  end
  tick()
  assert(game.used[7][2] == 0, "must wrap back to F1")
  tick(549)
  assert(#game.used == 7)
  tick(1)
  assert(#game.used == 8 and game.used[8][2] == 1)

  window.handles[100] = nil
  expect_no_cast()
  select_monster(54321)
  tick()
  assert(game.used[#game.used][2] == 2, "new target keeps rotation progress")
  select_monster(54322)
  local before_switch = #game.used
  tick(0)
  assert(#game.used == before_switch, "target switches must not bypass the interval")
  tick()
  assert(game.used[#game.used][2] == 3)

  window.handles[100].visible = false
  expect_no_cast()
  select_monster(0)
  expect_no_cast()
  select_monster(555)
  window.handles[102] = nil
  expect_no_cast()
  select_monster(555)
  window.fail_read = true
  expect_no_cast()
  window.fail_read = false
  WND_DEAD_OPTION = 200
  window.handles[200] = {}
  expect_no_cast()
  window.handles[200] = nil
  AUTOCOMBAT_ENABLED = false
  expect_no_cast()
  AUTOCOMBAT_ENABLED = true
  QUICK_COMMAND_PAGE = 3
  expect_no_cast()

  QUICK_COMMAND_PAGE = 1
  game.error_slot = 0
  local before_error = #game.used
  tick()
  assert(#game.used == before_error)
  assert(AUTOCOMBAT_SLOT == 1)
  game.error_slot = -1
  tick()
  assert(game.used[#game.used][1] == 1 and game.used[#game.used][2] == 1)
  QUICK_COMMAND_PAGE = 0
  tick()
  assert(game.used[#game.used][1] == 0 and game.used[#game.used][2] == 0)

  AUTOCOMBAT_LAST_TIME = 4294967000
  window.clock = 4294967000
  local before_wrap = #game.used
  tick(551)
  assert(#game.used == before_wrap + 1)
  assert(char_updates > 0 and char_updates == message_updates)
  print(source .. ": target gating and rotation ok")
end

test_source("packaging/autocombat/autocombat.lua")
test_source("packaging/autocombat/autocombat.l")

local function test_end_key(source)
  local down, foreground, modifier = false, true, false
  local fail, unavailable = false, false
  local clock, target = 0, 123
  local calls, messages, char_updates, message_updates = {}, {}, 0, 0
  game = {usequickkey = function(page, slot)
    calls[#calls + 1] = {page, slot}
  end}
  window = {
    autocombatendstate = function()
      if fail then error("input error") end
      if unavailable then return end
      return down, foreground, modifier
    end,
    getclock = function() return clock end,
    getclockdur = function(a, b) return b - a end,
    find = function(parent, id)
      if parent == 0 and id == 509 and target ~= 0 then return 100 end
      if parent == 100 and id == 510 then return 101 end
      if parent == 100 and id == 511 then return 102 end
      return 0
    end,
    isexist = function(h) return h == 100 or h == 101 or h == 102 or h == 200 end,
    isvisible = function() return true end,
    getappdata = function() return target end,
    addline = function(handle, text)
      if string.find(text, "End:", 1, true) then messages[#messages + 1] = text end
    end,
  }
  OnUpdateCharMagicState = function() char_updates = char_updates + 1 end
  OnUpdateMessage = function() message_updates = message_updates + 1 end
  WND_DEAD_OPTION, QUICK_COMMAND_PAGE = 0, 0
  WND_CHAT_CONTENT_0, SYSTEM_CUR_CHANNEL = 200, 0
  assert(loadfile(source))()
  local function tick(delay)
    clock = clock + (delay or 550)
    OnUpdateCharMagicState(0, 0, 0, 0)
    OnUpdateMessage(0, 0, 0, 0)
  end
  assert(AUTOCOMBAT_ENABLED == false)
  tick()
  assert(#calls == 0, "must start paused with bridge")
  down = true
  tick()
  assert(AUTOCOMBAT_ENABLED and #calls == 1 and calls[1][2] == 0)
  for slot = 1, 5 do
    tick()
    assert(AUTOCOMBAT_ENABLED and calls[#calls][2] == slot)
  end
  assert(#messages == 1, "holding End must not toggle again")
  down = false
  tick(0)
  down = true
  tick(0)
  local paused_count = #calls
  assert(not AUTOCOMBAT_ENABLED and AUTOCOMBAT_TARGET == 0)
  tick()
  assert(#calls == paused_count)
  assert(#messages == 2)
  down = false
  tick(0)
  down = true
  tick(0)
  assert(AUTOCOMBAT_ENABLED and calls[#calls][2] == 0)
  local resumed_count = #calls
  down = false
  tick(0)
  down = true
  tick(0)
  down = false
  tick(0)
  down = true
  tick(549)
  assert(AUTOCOMBAT_ENABLED and #calls == resumed_count, "toggle must keep throttle")
  tick(1)
  assert(#calls == resumed_count + 1 and calls[#calls][2] == 0)

  -- Background End presses and a held key on an observed focus transition.
  down, foreground = false, false
  tick(0)
  down = true
  tick(0)
  foreground = true
  tick(0)
  assert(AUTOCOMBAT_ENABLED)
  down = false
  tick(0)
  down, modifier = true, true
  tick(0)
  modifier = false
  tick(0)
  assert(AUTOCOMBAT_ENABLED, "releasing modifier with End held cannot toggle")
  down = false
  tick(0)
  down = true
  tick(0)
  assert(not AUTOCOMBAT_ENABLED)

  -- Switch can be armed with no target; only the existing target gate casts.
  target, down = 0, false
  tick()
  down = true
  tick()
  local no_target_count = #calls
  assert(AUTOCOMBAT_ENABLED)
  tick()
  assert(#calls == no_target_count)
  target = 999
  tick()
  assert(#calls == no_target_count + 1 and calls[#calls][2] == 0)

  fail = true
  tick()
  local failed_count = #calls
  assert(not AUTOCOMBAT_ENABLED)
  fail = false
  tick()
  assert(not AUTOCOMBAT_ENABLED and #calls == failed_count)
  down = false
  tick()
  down = true
  tick()
  assert(AUTOCOMBAT_ENABLED)
  unavailable = true
  tick()
  assert(not AUTOCOMBAT_ENABLED)
  assert(char_updates == message_updates and char_updates > 0)
  print(source .. ": End toggle, hold, focus, modifiers, throttle and errors ok")
end

test_end_key("packaging/autocombat/autocombat.lua")
test_end_key("packaging/autocombat/autocombat.l")

local function test_guardian(source)
  local enabled, attack, target, selected = true, true, -1412628478, 0
  local clock, down, fail, current = 0, false, false, 0
  local casts, manual, messages = {}, {}, {}
  game = {
    getrobotvar_bool = function(id)
      if id == 2200 then return enabled end
      assert(id == 1001)
      return attack
    end,
    usequickkey = function(page, slot) manual[#manual + 1] = {page, slot} end,
  }
  window = {
    autocombatendstate = function() return down, true, false end,
    autocombatguardtarget = function()
      if fail then error("read failed") end
      return target
    end,
    autocombatguardcurrent = function() return current end,
    autocombatguardcast = function(page, slot, expected)
      casts[#casts + 1] = {page, slot, expected}
      return false
    end,
    getclock = function() return clock end,
    getclockdur = function(a,b) return b-a end,
    find = function(parent, id)
      if parent == 0 and id == 509 and selected ~= 0 then return 100 end
      if parent == 100 and id == 510 then return 101 end
      if parent == 100 and id == 511 then return 102 end
      return 0
    end,
    isexist = function(h) return h >= 100 end,
    isvisible = function() return true end,
    getappdata = function() return selected end,
    addline = function(h,text) messages[#messages+1] = text end,
  }
  WND_DEAD_OPTION, QUICK_COMMAND_PAGE = 0, 0
  WND_CHAT_CONTENT_0, SYSTEM_CUR_CHANNEL = 300, 0
  OnUpdateCharMagicState, OnUpdateMessage = nil, nil
  assert(loadfile(source))()
  local function tick(delay)
    clock = clock + (delay or 550)
    OnUpdateCharMagicState(0,0,0,0)
    OnUpdateMessage(0,0,0,0)
  end
  tick()
  assert(#casts == 0)
  down = true
  -- Each monster dies before the next tick: F2..F6 must still get a turn.
  for slot = 0, 5 do
    target = -1412628478 + slot
    tick()
    assert(#casts == slot + 1 and casts[#casts][2] == slot)
    assert(casts[#casts][3] == target)
  end
  assert(#manual == 0 and #messages == 7)
  tick()
  assert(#messages == 7, "only first six attempts are announced")
  -- A live current monster may bridge a short cleared-command interval.
  local observed = target
  current, target = observed, 0
  tick(550)
  assert(casts[#casts][2] == 1)
  tick(550)
  assert(casts[#casts][2] == 2)
  local count = #casts
  tick(1)
  tick(550)
  assert(#casts == count, "the lease must expire; current() cannot renew it")
  -- No strict observation, no new lease even for a live target.
  current = 123
  tick()
  assert(#casts == count)
  target = 444
  tick()
  assert(casts[#casts][2] == 3)
  target, current = 0, 445
  tick()
  assert(casts[#casts][2] == 3, "changed/dead/self target invalidates the lease")
  current = 0
  tick()
  assert(casts[#casts][2] == 3)
  -- Hand selection works while guardian remains enabled but has no target.
  selected = 999
  tick()
  assert(#manual == 1 and manual[1][2] == 4)
  target = 444
  tick()
  assert(casts[#casts][2] == 5 and #manual == 1, "active guardian target wins")
  QUICK_COMMAND_PAGE = 1
  tick()
  assert(casts[#casts][1] == 1 and casts[#casts][2] == 0)
  -- Guardian auto attack off still permits explicit manual selection.
  attack = false
  tick()
  assert(#manual == 2 and manual[2][2] == 1)
  attack, fail = true, true
  count = #casts
  tick()
  assert(#casts == count and #manual == 2)
  assert(AUTOCOMBAT_LAST_ERROR ~= nil)
  fail = false
  WND_DEAD_OPTION = 200
  tick()
  assert(#casts == count and #manual == 2)
  WND_DEAD_OPTION = 0
  enabled = false
  tick()
  assert(#manual == 3)
  -- Toggle clears lease and sequence, keeping the global minimum interval.
  down = false
  tick(0)
  down = true
  tick(0)
  count = #casts
  tick()
  assert(not AUTOCOMBAT_ENABLED and #casts == count)
  down = false
  tick(0)
  enabled, selected, target, current = true, 0, 0, 444
  down = true
  tick()
  assert(#casts == count, "old lease cannot survive a toggle")
  target = 444
  tick()
  assert(casts[#casts][2] == 0)
  print(source .. ": cross-monster sequence, bounded lease, manual fallback and trace ok")
end

test_guardian("packaging/autocombat/autocombat.lua")
test_guardian("packaging/autocombat/autocombat.l")
