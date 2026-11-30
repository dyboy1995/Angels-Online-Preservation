---
name: angels-client-lua
description: Develop, investigate, test, and package Lua plugins for the Angels Online Preservation client (天使之恋). Use for client UI extensions, hotbar or guardian helpers, target-dependent actions, and other Lua-based client features. Determine whether the native game/window APIs support the requested behavior before editing the executable or adding an external automation program. Does not implement server-authoritative combat rules.
---

# Angels Online client Lua plugins

Use the client's existing Lua runtime for supported interface and operation helpers. This is a client extension, not a server feature or a resident keyboard macro program. The known loading route is a loose `setting/globalwnd.xml` entry pointing to a Lua 5.1 bytecode file under `script/`.

Read [references/authoring.md](references/authoring.md) for the implementation workflow, API discovery, minimal callback pattern, compilation commands, deployment, and known pitfalls.

## Locate the project and evidence

The known checkout is `D:/Angels-Online-Preservation` and the known game installation is `D:/天使之恋Online`. These are discovery hints; verify paths and applicable `AGENTS.md` files. Resolve the actual client using `tools/autocombat_cliente.py` or `server/cliente_local.py`, respecting explicit user paths.

Within that checkout:

- `extracted_luas/`: existing Lua consumers, signatures, callbacks, and UI constants.
- `packaging/autocombat/autocombat.lua`: an example of target-gated F1–F6 rotation preserving existing callbacks.
- `packaging/autocombat/test_autocombat.lua`: source and bytecode regression checks with mocked native APIs.
- `tools/autocombat_cliente.py` and `tools/test_autocombat_cliente.py`: example installer, backups, dry-run, uninstall, and temporary-directory tests.
- `docs/AUTOCOMBAT_TARGET_GATE_2026-11-25.md`: evidence distinguishing selected monsters, hover panels, and PvP panels for CN 8.6.5.7.
- `docs/AUTOCOMBAT_GUARDIAN_TARGET_2026-11-25.md`: user-confirmed absence of a selected UI target during guardian combat, and the version-specific native target/cast bridge with its validation limits.
- `docs/AUTOCOMBAT_ROTATION_V3_2026-11-25.md`: live read-only diagnosis of v2 nonrotation, manual fallback, cross-monster sequence and bounded command-gap handling; v3 gameplay acceptance remains pending.

The canonical skill is maintained in `<checkout>/skills/angels-client-lua/`. Its discoverable local copy belongs under `$CODEX_HOME/skills/angels-client-lua/`, or `~/.codex/skills/angels-client-lua/` when unset. Keep both copies consistent when updating this skill.

## Make the decision from evidence

1. Define the requested trigger, stop conditions, action, timing, and whether it applies to manual use, guardian use, or both. An enabled guardian flag does not imply a selected target.
2. Find an existing native API and callback that expose the required state and action. Use the reference's discovery path; do not invent an API such as `game.gettarget()`.
3. Use a uniquely named plugin and preserve the original callback. Re-check state before every action, share one throttle across callbacks, and stop when state cannot be verified.
4. Test source and the actual compiled artifact offline, test installation and restoration in a temporary directory, then apply only the requested deployment. Back up touched files and explain that a restart is required.
5. Report exactly what is verified. Successful `pcall` means no Lua error, not successful skill execution. An offline mock test does not establish live behavior.

## Boundaries

Lua can orchestrate exposed client functions, react to UI/game state, and add interface helpers. It cannot create missing engine APIs or independently change server-controlled damage, rewards, cooldowns, or persistence. Renderer/focus behavior may require an engine or OS solution; do not assume Lua addresses it.

Runtime availability of ordinary Lua libraries, source loading, hot reload, and background callbacks must be checked. Lua 5.1 language compatibility alone is insufficient: the known client requires the matching 32-bit bytecode ABI.

The user operates game windows and restarts for testing; do not manipulate the desktop or open additional characters unless asked. Do not change the existing background-render tool while developing an unrelated Lua feature. Multiple clients have separate Lua states, but multi-client gameplay compatibility needs its own validation.
