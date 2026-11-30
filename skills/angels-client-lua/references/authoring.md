# Client Lua authoring workflow

## 1. Loading and ownership

The known CN client loads `setting/globalwnd.xml` at startup and executes the scripts listed there. A loose copy of this XML can add a script after the original scripts and before `</root>`:

```xml
<script file="script\feature_name.l"/>
```

Create source as `packaging/<feature>/<feature>.lua`, compile it to `<feature>.l`, and install the compiled file into the game's `script/` directory. Placing a file there alone does not load it. Preserve every original XML entry and load the plugin after any callbacks it wraps. Do not replace the full XML with a minimal example.

This loading route was exercised with a probe in this project. It avoids rewriting a pak or the game executable. Changes take effect on the next client startup; do not assume a running client reloads them. The Python installer is a one-time file management tool, not a process that must remain running.

## 2. Discover the API before writing the behavior

Start from existing consumers:

```powershell
rg -n 'usequickkey|OnUpdateCharMagicState|OnUpdateMessage' extracted_luas
rg -n 'getrobotvar|setrobotvar|autofight' extracted_luas/autofight.lua
rg -n 'window.find|window.getappdata|window.isexist' extracted_luas
```

`game.*` and `window.*` are native functions supplied by this game, not standard Lua APIs. Existing scripts establish argument order and data use. `server/plantillas/nativas_lua.json` and lists derived from script usage may omit functions; a complete native-registration table is stronger evidence. Conversely, a function name in binary strings does not establish its signature or semantics.

For unresolved interfaces, use the unpacked executable and `tools/disasm_client.py`. Prior local research outputs may exist under `scratch/native_table_dump.txt` and `scratch/lua_natives_all.txt`, but `scratch/` is ignored and may be missing. Do not depend on temporary artifacts as the only documentation. Native tables can contain identical names in different namespaces: associate `find` with `window`, not the standard string library.

Resource IDs are not window handles. Use `window.find(parent_handle, resource_id)` and validate the result with `window.isexist`. A resource may not have a live window until its screen is opened. A Lua global that looks like a window handle may be stale or never assigned by native code. Prefer a verified lookup path.

Find the effective localized XML, not just an English or older copy. In this installation, the relevant layout is `setting\gb\wnd01.xml` in `update29.pak`. Read-only extraction must honor package order, entry size, and CRC. Do not edit packages merely to inspect them. A strict package reader may reject malformed directory entries; do not silently select an older XML and call it current.

Record a newly established API/offset in a project document with the client version, evidence, and validation level. Do not reuse native addresses across different client builds without checking them.

## 3. Compose callbacks and separate conditions from actions

Use the existing UI update callback as a short tick. No sleep, busy loop, or blocking I/O in the game thread. A generic skeleton is:

```lua
local previous_update = OnUpdateCharMagicState
local last_action_time = nil
local interval_ms = 550

local function condition_is_met()
  return false
end

local function perform_action()
end

local function feature_tick()
  if game == nil or window == nil then
    return
  end
  local readable, allowed = pcall(condition_is_met)
  if not readable or allowed ~= true then
    return
  end
  local now = window.getclock()
  if last_action_time ~= nil and
      window.getclockdur(last_action_time, now) < interval_ms then
    return
  end
  last_action_time = now
  pcall(perform_action)
end

function OnUpdateCharMagicState(dwID, dwCmdID, dwParam, pParam)
  local result = 1
  if previous_update ~= nil then
    result = previous_update(dwID, dwCmdID, dwParam, pParam)
  end
  feature_tick()
  return result
end
```

This skeleton intentionally does nothing until the condition and action are implemented using verified interfaces. Adapt the callback name and interval to the feature. Preserve the original return contract. Load once per client session; wrapping the same callback repeatedly without an installation guard creates chains of duplicate callbacks.

Keep plugin state local or use a unique prefix for public callbacks and configuration. If several callbacks drive the same feature, use one clock/throttle. Reset the logical sequence on target changes, while retaining the last-action timestamp so switching targets cannot bypass the interval. Query validity every tick, including ticks before the next action is due.

`pcall` handles Lua exceptions; it does not protect against a native access violation. Check required windows before calling native functions. `pcall(game.usequickkey, ...)` returning successfully does not prove the server accepted the action.

## 4. Concrete example: selected-monster F1–F6

The current implementation and its detailed static evidence live in the project files linked by `SKILL.md`. The reusable decision points are:

| Data or API | Meaning in the examined client |
| --- | --- |
| `window.find(0, 509)` | Top-level selected-monster panel; validate existence and visibility. |
| `window.find(target_window, 510)` | Monster name control; `window.getappdata` returns its entity handle. |
| Child resource `511` | Monster health progress control; its presence helps identify the panel. |
| Resource `520` | Mouse-hover information panel; it must not enable target-dependent actions. |
| Resource `947`, child `948` | PvP player information; exclude for a monster-only feature. |
| `game.getrobotvar_bool(1001)` | Guardian auto-fight setting; not an actual selected-target test. |
| `game.usequickkey(page, slot)` | Use a hotbar entry; pages 0/1, slots 0–11. F1–F6 are slots 0–5. |
| `QUICK_COMMAND_PAGE` | Current visible hotbar page in the original script. |
| `window.getclockdur(start, finish)` | Native elapsed time calculation, including timer wrap behavior. |

Use the target's entity handle, not its display name: two monsters with the same name are distinct targets. Stop when the panel or children disappear or a state read fails. This follows the client's target lifecycle, not instantaneous server truth. Do not invent a health read using `window.getpos(511)`: in this build that API accesses a slider, while 511 is a progress control.

The guardian's three native skill settings 1020–1022 and its nearby/allowed monster lists are configuration, not a current combat target. Do not substitute them for selected-target state.

The user subsequently confirmed guardian combat does not populate resource 509. Also, ordinary `game.usequickkey` uses the manually selected target, so relaxing UI gating alone does not fix guardian casting. See `docs/AUTOCOMBAT_GUARDIAN_TARGET_2026-11-25.md` for the CN-only native bridge. Revalidate an actual live hostile monster and current action before each explicit-target cast. An action target can outlive its command, and entity handles may be negative when passed through signed Lua integer wrappers. Neither an enabled guardian nor an old cached target establishes ongoing combat.

The 550 ms interval is an example policy, not a verified universal cooldown. Skills still obey their own cooldowns, resources, targeting modes, range, and casting animation. Ground-targeted skills may require additional targeting logic. Calling all six entries on one tick does not make six skills succeed at once.

At skill creation, selected-target semantics were checked statically and the plugin passed offline tests; the user's live acceptance of the rotation had not yet been reported. Update the project findings when live evidence arrives instead of describing the example as fully game-tested.

## 5. Compile the matching Lua bytecode

Known client ABI header, in hex:

```text
1b 4c 75 61 51 00 01 04 04 04 08 00
```

This means Lua 5.1, standard format, little-endian, 4-byte int, 4-byte size_t, 4-byte instruction, 8-byte floating-point number. A Lua 5.4 compiler or 64-bit Lua 5.1 compiler is incompatible. Renaming `.lua` to `.l` is not compilation.

If available, the existing local helpers can compile and run the example:

```powershell
scratch/lua51_compile.exe packaging/autocombat/autocombat.lua packaging/autocombat/autocombat.l
scratch/lua51_run.exe packaging/autocombat/test_autocombat.lua
```

These helpers are temporary local artifacts, not guaranteed dependencies of a future checkout. If missing, locate a 32-bit Lua 5.1 toolchain with the specified ABI. With compatible `luac` and `lua` binaries, the equivalent commands are:

```powershell
luac -o packaging/autocombat/autocombat.l packaging/autocombat/autocombat.lua
lua packaging/autocombat/test_autocombat.lua
```

Do not assume the commands on PATH have the right version. Check the header and run tests before deployment. The example installer's `_validar_lua` performs the header check; it can also be called directly:

```powershell
.venv/Scripts/python.exe -c "import sys; from pathlib import Path; sys.path.insert(0, 'tools'); import autocombat_cliente; autocombat_cliente._validar_lua(Path('packaging/autocombat/autocombat.l').read_bytes())"
```

Only install a successful build. Keep any generated compiler executables and Lua DLLs as local dependencies, not redistributables in this skill. The existing runner opens standard libraries for offline tests; this does not establish library availability inside the game. Header validation also cannot prove compatibility of every modified Lua 5.1 fork. If Windows application control blocks a new helper executable, report the block instead of trying to bypass it; the verified existing helpers or an approved toolchain remain the documented options.

## 6. Tests, installation, and rollback

For a state-dependent plugin, test its observable actions with native APIs mocked: absent state, valid state, state loss, target change, interval boundary, callback overlap, disabled behavior, and API errors. Run tests on both the source and the bytecode that will be installed. Use real engine evidence to validate the meanings of mocked states.

For the existing example:

```powershell
.venv/Scripts/python.exe -m pytest tools/test_autocombat_cliente.py -q
.venv/Scripts/python.exe tools/autocombat_cliente.py --status
.venv/Scripts/python.exe tools/autocombat_cliente.py --install --dry-run
```

For a new feature, adapt the installer with its own script name, backup directory, and state file; the autocombat installer is not a generic installer for arbitrary features. Preserve encoding, line endings, original script order, and pre-existing files. Make repeated installation idempotent and use atomic writes. Check written hashes against the built artifact.

Coordinate multiple plugins editing `globalwnd.xml`: the current example uninstaller restores a whole-file backup. It can erase later plugins' load entries if they were added after that backup. Before restoring, compare with the installed state, preserve unrelated edits, or use a shared plugin manifest. Do not promise independent uninstall for several plugins with overlapping full-file backups.

If installation is part of the requested work, perform it after offline checks and backups. If the user asks only to author or document, leave the game installation untouched. Neither this skill nor its example authorizes clicking the game or restarting it. Tell the user the minimal live test steps and separate “built/installed” from “accepted in-game.”

Keep future capabilities conditional on evidence. UI convenience, reminders, and action sequences are reasonable Lua candidates; health-based use needs a verified health API; damage rules, item grants, and persistent server state belong on the server. Foreground rendering and other engine internals need separate investigation when no Lua API exposes them.
