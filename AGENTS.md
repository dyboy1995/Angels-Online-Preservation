# Project navigation

For game systems, architecture, data sources, and code locations, read
[`CODEBASE_GUIDE.zh-CN.md`](CODEBASE_GUIDE.zh-CN.md) first. Its quick index maps
quests, skills, pets, inventory, maps, production, social systems, events, and
client helpers to source files, key functions, data, tests, and evidence.
Verify current code when dated documentation conflicts with it.

# Reference server source

`参考服务端/服务端/` is **not** an Angels Online server and must not be treated
as authoritative. It identifies itself as a UserJoy *Three Kingdoms Online*
(`三國群英傳OnLine`) client/server source tree: see
`参考服务端/服务端/Winmain.c` line 83 (`UJGAME_SANOL`) and line 99
(`Three Kingdoms OnLine`), and
`参考服务端/服务端/11LoginServer/LoginServer.ini` line 13
(`三國Online資料`).

It may share engine/architecture conventions with Angels Online, so it can be
consulted as a **low-confidence reference** for protocol structure, server
design, and tooling ideas. Never copy game data, IDs, packet layouts, formulas,
or behavior from it without confirming them against the current CN client,
`proto/`, `server/`, captures, and tests. Prefer the current implementation and
`corpus/content.db`; do not try to compile or integrate this old 32-bit
VC2010-era tree unless the task explicitly concerns that reference source.

# Client Lua extensions

When working on Angels Online client UI, hotbars, guardian automation, or similar client-side helpers, read `skills/angels-client-lua/SKILL.md` before choosing an implementation. This client can load an additional Lua 5.1 script through loose `setting/globalwnd.xml`; check this route before introducing a separate automation process or patching the executable.

The skill and its references explain interface discovery, callback composition, the 32-bit bytecode ABI, packaging, tests, and rollback. The existing example is `packaging/autocombat/`; target-selection evidence is in `docs/AUTOCOMBAT_TARGET_GATE_2026-11-25.md`. Check those files for the distinction between static analysis, offline tests, and user-confirmed in-game behavior.

For this user's game testing, let the user operate the game windows and restart the client. Do not drive the desktop, close the game, or open additional characters/windows for testing unless the user changes that instruction. File edits and offline tests can proceed within the requested task.
