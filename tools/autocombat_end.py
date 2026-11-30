"""CN 8.6.5.7 End/guardian bridge, offline build and reversible installation.

The added window.autocombatendstate() returns (End down, actual foreground,
modifier down). Guardian functions validate the current combat target and pass
it explicitly to native casting; all rotation policy remains in Lua.
No game process is launched, injected into, closed, or sent keyboard input.
"""
from __future__ import annotations

import argparse
import copy
import datetime
import json
import pathlib
import struct
import sys

import pefile

import autocombat_cliente as ac
import autocombat_guardian as guardian
import parchear_angel_parser_texto as pe_tools

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "work" / "autocombat_end"
BASE = 0x400000
TABLE = 0x8BF810
TABLE_END = 0x8BFB78
TABLE_REFERENCE = 0x5192BE
SECTION = b".achkey"
STATE = "autocombat_end_backup/state.json"
FILES = ("angel.dat", "script/autocombat.l", "setting/globalwnd.xml")
SUPPORTED = {pe_tools.UNPACKED_SHA256, pe_tools.PATCHED_UNPACKED_SHA256}


class BridgeError(ValueError):
    pass


def align(value, boundary):
    return (value + boundary - 1) // boundary * boundary


class Code:
    """Tiny fixup writer; emitted x86 is also exercised by Unicorn tests."""

    def __init__(self, address):
        self.address = address
        self.data = bytearray()
        self.labels = {}
        self.fixups = []

    def emit(self, hex_bytes):
        self.data.extend(bytes.fromhex(hex_bytes))

    def mark(self, name):
        self.labels[name] = self.address + len(self.data)

    def reference(self, opcode, target, relative=False):
        self.emit(opcode)
        self.fixups.append((len(self.data), target, relative))
        self.data.extend(b"\0" * 4)

    def call(self, address):
        self.reference("e8", address, True)

    def jump(self, opcode, label):
        self.reference(opcode, label, True)

    def finish(self):
        for offset, target, relative in self.fixups:
            value = self.labels[target] if isinstance(target, str) else target
            if relative:
                value -= self.address + offset + 4
            struct.pack_into("<I", self.data, offset, value & 0xFFFFFFFF)
        return bytes(self.data)


def bridge_code(address):
    c = Code(address)
    c.emit("55 8b ec 53 56 57 83 ec 0c 8b 75 08")
    # Resolve a read-only Win32 API from the already loaded user32 module.
    c.reference("68", "user32")
    c.emit("ff 15 74 c2 8b 00 85 c0")  # GetModuleHandleA
    c.jump("0f 84", "unavailable")
    c.reference("68", "key_api")
    c.emit("50 ff 15 64 c2 8b 00 85 c0")  # GetProcAddress
    c.jump("0f 84", "unavailable")
    c.emit("8b f8 6a 23 ff d7 66 a9 00 80 0f 95 c0 0f b6 c0 89 45 f0")
    # Ctrl/Shift/Alt + End must not toggle while editing text.
    c.emit("31 db")
    for key in (0x10, 0x11, 0x12):
        c.emit("6a %02x ff d7 09 c3" % key)
    c.emit("81 e3 00 80 00 00 89 5d e8")
    c.emit("c7 45 ec 00 00 00 00 a1 48 1f 96 00 85 c0")
    c.jump("0f 84", "results")
    c.emit("8b 58 04 85 db")
    c.jump("0f 84", "results")
    c.emit("ff 15 0c c4 8b 00 39 d8 0f 94 c0 0f b6 c0 89 45 ec")
    c.mark("results")
    for offset in ("f0", "ec", "e8"):
        c.emit("ff 75 " + offset + " 56")
        c.call(0x7F2200)  # lua_pushboolean(lua_State*, int)
        c.emit("83 c4 08")
    c.emit("b8 03 00 00 00")
    c.jump("e9", "return")
    c.mark("unavailable")
    c.emit("31 c0")  # No results: Lua treats the state as unavailable.
    c.mark("return")
    c.emit("83 c4 0c 5f 5e 5b 5d c3")
    c.mark("user32")
    c.data.extend(b"user32.dll\0")
    c.mark("key_api")
    c.data.extend(b"GetAsyncKeyState\0")
    return c.finish()


def patch_image(data):
    if pe_tools.sha256(data) not in SUPPORTED:
        raise BridgeError("仅支持已核对的 CN 8.6.5.7 原版或已修复富文本的版本")
    pe = pefile.PE(data=data, fast_load=True)
    try:
        pe_tools._validar_imagen(pe)
        ref = pe.get_offset_from_rva(TABLE_REFERENCE - BASE)
        if data[ref:ref + 4] != struct.pack("<I", TABLE):
            raise BridgeError("Lua 注册表引用不符")
        table_offset = pe.get_offset_from_rva(TABLE - BASE)
        table = data[table_offset:table_offset + TABLE_END - TABLE]
        if data[table_offset + len(table):table_offset + len(table) + 8] != b"\0" * 8:
            raise BridgeError("Lua 注册表结束标志不符")
        header = pe.sections[-1].get_file_offset() + 40
        if header + 40 > min(s.PointerToRawData for s in pe.sections):
            raise BridgeError("PE 头没有空间容纳新节")
        if any(data[header:header + 40]):
            raise BridgeError("新节头区域不为空")
        rva = align(max(s.VirtualAddress + max(s.Misc_VirtualSize, s.SizeOfRawData)
                        for s in pe.sections), pe.OPTIONAL_HEADER.SectionAlignment)
        address = BASE + rva
        payload = bytearray(bridge_code(address))
        functions = {"autocombatendstate": address}
        functions.update(guardian.append_guardian(payload, address, Code))
        entries = bytearray()
        for name, function in functions.items():
            entries.extend(struct.pack("<II", address + len(payload), function))
            payload.extend(name.encode("ascii") + b"\0")
        payload.extend(b"\0" * (align(len(payload), 4) - len(payload)))
        new_table = address + len(payload)
        payload.extend(table)
        payload.extend(entries)
        payload.extend(b"\0" * 8)
        raw_offset = align(len(data), pe.OPTIONAL_HEADER.FileAlignment)
        raw_size = align(len(payload), pe.OPTIONAL_HEADER.FileAlignment)
        result = bytearray(data)
        result.extend(b"\0" * (raw_offset + raw_size - len(result)))
        result[raw_offset:raw_offset + len(payload)] = payload
        # RX only: no mutable state, no writable executable section.
        struct.pack_into("<8sIIIIIIHHI", result, header, SECTION, len(payload), rva,
                         raw_size, raw_offset, 0, 0, 0, 0, 0x60000020)
        struct.pack_into("<H", result, pe.FILE_HEADER.get_field_absolute_offset("NumberOfSections"),
                         pe.FILE_HEADER.NumberOfSections + 1)
        for field, value in (
            ("SizeOfImage", align(rva + len(payload), pe.OPTIONAL_HEADER.SectionAlignment)),
            ("SizeOfCode", pe.OPTIONAL_HEADER.SizeOfCode + raw_size),
            ("CheckSum", 0),
        ):
            struct.pack_into("<I", result, pe.OPTIONAL_HEADER.get_field_absolute_offset(field), value)
        struct.pack_into("<I", result, ref, new_table)
        return bytes(result)
    finally:
        pe.close()


def unpack_client(raw):
    if pe_tools.sha256(raw) in SUPPORTED:
        return raw
    return pe_tools.unpack(raw, pe_tools.find_upx(), esperado=None)


def build(client, output=OUTPUT):
    original = (client / "angel.dat").read_bytes()
    baseline = original
    if _state_path(client).exists():
        state = json.loads(_state_path(client).read_text(encoding="utf-8"))
        if state["active"]:
            _check_installed(client, state)
            info = state["files"]["angel.dat"]
            baseline = (client / info["backup"]).read_bytes()
            if pe_tools.sha256(baseline) != info["original"]:
                raise BridgeError("原始客户端备份校验失败")
    patched = patch_image(unpack_client(baseline))
    packed = pe_tools.pack(patched, pe_tools.find_upx())
    if unpack_client(packed) != patched:
        raise BridgeError("重新压缩后的字节校验不符")
    script = ac.LUA_COMPILADO.read_bytes()
    ac._validar_lua(script)
    if any(name not in script for name in (b"autocombatendstate", b"autocombatguardtarget",
                                           b"autocombatguardcast", b"autocombatguardcurrent")):
        raise BridgeError("请先编译包含 End 和守护目标桥接的 autocombat.lua")
    output.mkdir(parents=True, exist_ok=True)
    if (output / "build.json").exists():
        history = output / "history" / datetime.datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        history.mkdir(parents=True)
        for name in ("angel.dat", "angel-unpacked.dat", "autocombat.l", "build.json"):
            (history / name).write_bytes((output / name).read_bytes())
    (output / "angel.dat").write_bytes(packed)
    (output / "angel-unpacked.dat").write_bytes(patched)
    (output / "autocombat.l").write_bytes(script)
    manifest = {
        "version": 3, "source_sha256": pe_tools.sha256(original),
        "baseline_sha256": pe_tools.sha256(baseline),
        "angel_sha256": pe_tools.sha256(packed), "lua_sha256": pe_tools.sha256(script),
        "unpacked_sha256": pe_tools.sha256(patched),
    }
    (output / "build.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print("已生成并通过压缩往返校验：%s" % output)
    return manifest


def _state_path(client):
    return client / STATE


def _check_installed(client, state):
    for rel in FILES:
        if not (client / rel).exists() or pe_tools.sha256((client / rel).read_bytes()) != state["files"][rel]["installed"]:
            raise BridgeError("已有安装记录，但客户端文件已改变；拒绝覆盖：" + rel)


def _write_state(client, state):
    pe_tools._escribir_atomico(_state_path(client), json.dumps(state, indent=2).encode("utf-8"))


def _upgrade(client, state, replacements, manifest):
    # Keep initial uninstall backups forever, and separately save each previous
    # installed version and its manifest for a one-step upgrade rollback.
    backup = _state_path(client).parent / datetime.datetime.now().strftime("upgrade_%Y%m%d_%H%M%S_%f")
    backup.mkdir(parents=True)
    (backup / "state.json").write_bytes(_state_path(client).read_bytes())
    for rel in FILES:
        saved = backup / rel
        saved.parent.mkdir(parents=True, exist_ok=True)
        saved.write_bytes((client / rel).read_bytes())
    new_state = copy.deepcopy(state)
    new_state["version"] = manifest.get("version", 2)
    new_state["previous"] = str(backup.relative_to(client))
    for rel, raw in replacements.items():
        new_state["files"][rel]["installed"] = pe_tools.sha256(raw)
    written = []
    try:
        for rel, raw in replacements.items():
            pe_tools._escribir_atomico(client / rel, raw)
            written.append(rel)
            if (client / rel).read_bytes() != raw:
                raise BridgeError("升级校验失败：" + rel)
        _write_state(client, new_state)
    except Exception:
        for rel in reversed(written):
            pe_tools._escribir_atomico(client / rel, (backup / rel).read_bytes())
        _write_state(client, state)
        raise
    print("已升级守护目标桥接，End 开关保留；下次启动生效。上版备份：%s" % backup)


def install(client, output=OUTPUT):
    manifest = json.loads((output / "build.json").read_text(encoding="utf-8"))
    packed = (output / "angel.dat").read_bytes()
    script = (output / "autocombat.l").read_bytes()
    if pe_tools.sha256(packed) != manifest["angel_sha256"] or pe_tools.sha256(script) != manifest["lua_sha256"]:
        raise BridgeError("构建文件发生变化，请重新构建")
    if _state_path(client).exists():
        state = json.loads(_state_path(client).read_text(encoding="utf-8"))
        if state["active"]:
            _check_installed(client, state)
            if (state["files"]["angel.dat"]["installed"] == manifest["angel_sha256"] and
                    state["files"]["script/autocombat.l"]["installed"] == manifest["lua_sha256"]):
                print("此版本已安装")
                return
            if state["files"]["angel.dat"]["installed"] != manifest["source_sha256"]:
                raise BridgeError("构建所依据的客户端与当前版本不符，请重新构建")
            pe_tools._comprobar_cerrado(client / "angel.dat")
            return _upgrade(client, state, {FILES[0]: packed, FILES[1]: script,
                FILES[2]: ac.parchear_globalwnd((client / FILES[2]).read_bytes())}, manifest)
    original = (client / "angel.dat").read_bytes()
    if pe_tools.sha256(original) != manifest["source_sha256"]:
        raise BridgeError("客户端已变化，请基于当前客户端重新构建")
    # Running game is deliberately left for the user to close.
    pe_tools._comprobar_cerrado(client / "angel.dat")
    global_raw, _ = ac._globalwnd_original(client)
    replacements = {FILES[0]: packed, FILES[1]: script,
                    FILES[2]: ac.parchear_globalwnd(global_raw)}
    backup = _state_path(client).parent / datetime.datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    backup.mkdir(parents=True)
    state = {"version": manifest.get("version", 2), "active": False, "files": {}}
    for rel, raw in replacements.items():
        target = client / rel
        previous = target.read_bytes() if target.exists() else None
        saved = backup / rel
        if previous is not None:
            saved.parent.mkdir(parents=True, exist_ok=True)
            saved.write_bytes(previous)
        state["files"][rel] = {
            "backup": str(saved.relative_to(client)), "existed": previous is not None,
            "original": pe_tools.sha256(previous) if previous is not None else None,
            "installed": pe_tools.sha256(raw),
        }
    _write_state(client, state)
    written = []
    try:
        for rel, raw in replacements.items():
            pe_tools._escribir_atomico(client / rel, raw)
            written.append(rel)
            if (client / rel).read_bytes() != raw:
                raise BridgeError("安装校验失败：" + rel)
    except Exception:
        for rel in reversed(written):
            info = state["files"][rel]
            if info["existed"]:
                pe_tools._escribir_atomico(client / rel, (client / info["backup"]).read_bytes())
            else:
                (client / rel).unlink()
        raise
    state["active"] = True
    _write_state(client, state)
    print("已安装 End 开关；请自行启动客户端。备份：%s" % backup)


def rollback(client):
    state = json.loads(_state_path(client).read_text(encoding="utf-8"))
    if not state["active"] or "previous" not in state:
        raise BridgeError("没有可恢复的上一版桥接")
    _check_installed(client, state)
    backup = client / state["previous"]
    previous = json.loads((backup / "state.json").read_text(encoding="utf-8"))
    originals = {rel: (backup / rel).read_bytes() for rel in FILES}
    if any(pe_tools.sha256(raw) != previous["files"][rel]["installed"] for rel, raw in originals.items()):
        raise BridgeError("上一版备份校验失败")
    pe_tools._comprobar_cerrado(client / "angel.dat")
    current = {rel: (client / rel).read_bytes() for rel in FILES}
    written = []
    try:
        for rel, raw in originals.items():
            pe_tools._escribir_atomico(client / rel, raw)
            written.append(rel)
        _write_state(client, previous)
    except Exception:
        for rel in reversed(written):
            pe_tools._escribir_atomico(client / rel, current[rel])
        _write_state(client, state)
        raise
    print("已恢复上一版桥接；下次启动客户端生效")


def restore(client):
    state = json.loads(_state_path(client).read_text(encoding="utf-8"))
    if not state["active"]:
        print("已经恢复")
        return
    originals = {}
    for rel in FILES:
        info = state["files"][rel]
        current = client / rel
        if not current.exists() or pe_tools.sha256(current.read_bytes()) != info["installed"]:
            raise BridgeError("安装后文件发生变化，拒绝覆盖：" + rel)
        raw = (client / info["backup"]).read_bytes() if info["existed"] else None
        if raw is not None and pe_tools.sha256(raw) != info["original"]:
            raise BridgeError("备份校验失败：" + rel)
        originals[rel] = raw
    pe_tools._comprobar_cerrado(client / "angel.dat")
    for rel, raw in originals.items():
        if raw is None:
            (client / rel).unlink()
        else:
            pe_tools._escribir_atomico(client / rel, raw)
    state["active"] = False
    _state_path(client).write_text(json.dumps(state, indent=2), encoding="utf-8")
    print("已恢复安装 End 开关前的客户端和 Lua")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("build", "install", "restore", "rollback", "status"))
    parser.add_argument("--client", type=pathlib.Path)
    parser.add_argument("--output", type=pathlib.Path, default=OUTPUT)
    args = parser.parse_args()
    client = args.client or ac.cliente_local.ruta_cliente()
    try:
        if args.action == "build":
            build(client, args.output)
        elif args.action == "install":
            install(client, args.output)
        elif args.action == "restore":
            restore(client)
        elif args.action == "rollback":
            rollback(client)
        else:
            path = _state_path(client)
            print(path.read_text(encoding="utf-8") if path.exists() else "End 开关未安装")
        return 0
    except (BridgeError, pe_tools.ErrorParche, OSError) as exc:
        print(str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
