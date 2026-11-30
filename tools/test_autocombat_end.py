"""Offline PE/CPU and temporary-directory tests; never operate the game."""
import faulthandler
import json
import pathlib
import struct
import sys

import pefile
import pytest
from unicorn import Uc, UC_ARCH_X86, UC_MODE_32, UC_HOOK_CODE
from unicorn.x86_const import (
    UC_X86_REG_EAX, UC_X86_REG_EBP, UC_X86_REG_ESP,
    UC_X86_REG_EBX, UC_X86_REG_ESI, UC_X86_REG_EDI,
)

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import autocombat_end as bridge

faulthandler.disable()


@pytest.fixture(scope="module")
def image():
    path = bridge.ROOT / "scratch" / "angel-cn-unpacked.exe"
    if not path.exists():
        pytest.skip("CN reference image unavailable")
    raw = path.read_bytes()
    assert bridge.pe_tools.sha256(raw) == bridge.pe_tools.UNPACKED_SHA256
    return raw


def test_pe_preserves_all_original_natives_and_parser_fix(image):
    image = bridge.pe_tools.patch_unpacked(image)
    patched = bridge.patch_image(image)
    before, after = pefile.PE(data=image), pefile.PE(data=patched)
    try:
        extra = after.sections[-1]
        assert extra.Name.rstrip(b"\0") == bridge.SECTION
        assert extra.Characteristics == 0x60000020
        assert after.OPTIONAL_HEADER.AddressOfEntryPoint == before.OPTIONAL_HEADER.AddressOfEntryPoint
        assert bridge.pe_tools._es_patch(patched)
        ref = before.get_offset_from_rva(bridge.TABLE_REFERENCE - bridge.BASE)
        address = struct.unpack_from("<I", patched, ref)[0]
        new_offset = after.get_offset_from_rva(address - bridge.BASE)
        old_offset = before.get_offset_from_rva(bridge.TABLE - bridge.BASE)
        length = bridge.TABLE_END - bridge.TABLE
        assert patched[new_offset:new_offset + length] == image[old_offset:old_offset + length]
        for index, expected in enumerate((b"autocombatendstate", b"autocombatguardtarget",
                                          b"autocombatguardcast", b"autocombatguardcurrent")):
            name, func = struct.unpack_from("<II", patched, new_offset + length + index * 8)
            name_offset = after.get_offset_from_rva(name - bridge.BASE)
            assert patched[name_offset:name_offset + len(expected) + 1] == expected + b"\0"
            assert bridge.BASE + extra.VirtualAddress <= func < bridge.BASE + extra.VirtualAddress + extra.Misc_VirtualSize
        assert patched[new_offset + length + 32:new_offset + length + 40] == b"\0" * 8
        # Existing sections, including all skill dispatch code, are untouched
        # except for the four-byte pointer to the enlarged registration table.
        for section in before.sections:
            start, length = section.PointerToRawData, section.SizeOfRawData
            expected = bytearray(image[start:start + length])
            if start <= ref < start + length:
                expected[ref - start:ref - start + 4] = patched[ref:ref + 4]
            assert patched[start:start + length] == expected
    finally:
        before.close()
        after.close()


def test_unknown_client_rejected(image):
    modified = bytearray(image)
    modified[0x1000] ^= 1
    with pytest.raises(bridge.BridgeError):
        bridge.patch_image(bytes(modified))


class BridgeVM:
    def __init__(self, image, already_patched=False):
        self.pe = pefile.PE(data=image if already_patched else bridge.patch_image(image))
        self.vm = Uc(UC_ARCH_X86, UC_MODE_32)
        self.vm.mem_map(bridge.BASE, bridge.align(self.pe.OPTIONAL_HEADER.SizeOfImage, 4096))
        self.vm.mem_write(bridge.BASE, self.pe.get_memory_mapped_image())
        self.vm.mem_map(0x20000000, 0x20000)
        self.vm.mem_map(0x30000000, 0x1000)
        self.entry = bridge.BASE + self.pe.sections[-1].VirtualAddress
        self.vm.hook_add(UC_HOOK_CODE, self.call)
        for iat, stub in ((0x8BC274, 0x30000000), (0x8BC264, 0x30000010), (0x8BC40C, 0x30000030)):
            self.write32(iat, stub)
        for stub, code in ((0x30000000, b"\xc2\x04\x00"),
                           (0x30000010, b"\xc2\x08\x00"),
                           (0x30000020, b"\xc2\x04\x00"),
                           (0x30000030, b"\xc3"), (0x7F2200, b"\xc3")):
            self.vm.mem_write(stub, code)

    def write32(self, address, value):
        self.vm.mem_write(address, struct.pack("<I", value))

    def read32(self, address):
        return struct.unpack("<I", self.vm.mem_read(address, 4))[0]

    def call(self, vm, address, size, user):
        sp = vm.reg_read(UC_X86_REG_ESP)
        if address == 0x30000000:
            assert bytes(vm.mem_read(self.read32(sp + 4), 11)) == b"user32.dll\0"
            vm.reg_write(UC_X86_REG_EAX, 0 if self.fail == "module" else 123)
        elif address == 0x30000010:
            assert self.read32(sp + 4) == 123
            assert bytes(vm.mem_read(self.read32(sp + 8), 17)) == b"GetAsyncKeyState\0"
            vm.reg_write(UC_X86_REG_EAX, 0 if self.fail == "api" else 0x30000020)
        elif address == 0x30000020:
            self.keys_read.append(self.read32(sp + 4))
            vm.reg_write(UC_X86_REG_EAX, self.keys.get(self.read32(sp + 4), 0))
        elif address == 0x30000030:
            vm.reg_write(UC_X86_REG_EAX, self.foreground)
        elif address == 0x7F2200:
            assert self.read32(sp + 4) == 0x20008000  # Lua state argument
            self.results.append(bool(self.read32(sp + 8)))

    def run(self, keys=None, foreground=0x123456, app=True, fail=None):
        self.keys, self.foreground, self.fail = keys or {}, foreground, fail
        self.results, self.keys_read = [], []
        self.write32(0x961F48, 0x20001000 if app else 0)
        self.write32(0x20001004, 0x123456)
        self.write32(0x20010000, 0x30000100)
        self.write32(0x20010004, 0x20008000)
        preserved = {UC_X86_REG_EBP: 0x11223344, UC_X86_REG_EBX: 0x12340001,
                     UC_X86_REG_ESI: 0x12340002, UC_X86_REG_EDI: 0x12340003}
        for reg, val in preserved.items():
            self.vm.reg_write(reg, val)
        self.vm.reg_write(UC_X86_REG_ESP, 0x20010000)
        self.vm.emu_start(self.entry, 0x30000100, count=1000)
        assert self.vm.reg_read(UC_X86_REG_ESP) == 0x20010004
        for reg, val in preserved.items():
            assert self.vm.reg_read(reg) == val
        assert self.vm.reg_read(UC_X86_REG_EAX) == len(self.results)
        return self.results


def test_native_end_foreground_modifiers_and_failure(image):
    sim = BridgeVM(image)
    assert sim.run() == [False, True, False]
    assert sim.run({0x23: 0x8000}) == [True, True, False]
    assert sim.run({0x23: 1}) == [False, True, False]  # ignore asynchronous low bit
    assert sim.run({0x23: 0x8000}, foreground=2) == [True, False, False]
    for key in (0x10, 0x11, 0x12):
        assert sim.run({0x23: 0x8000, key: 0x8000}) == [True, True, True]
    assert sim.run(app=False) == [False, False, False]
    assert sim.run(fail="module") == []
    assert sim.run(fail="api") == []
    assert sim.run() == [False, True, False]
    assert sim.keys_read == [0x23, 0x10, 0x11, 0x12]
    sim.pe.close()


@pytest.fixture
def installation(tmp_path, monkeypatch):
    client, output = tmp_path / "client", tmp_path / "output"
    client.mkdir()
    output.mkdir()
    originals = {"angel.dat": b"existing executable with parser fix",
                 "script/autocombat.l": b"existing rotation",
                 "setting/globalwnd.xml": b'<root>\r\n<script file="script\\other.l"/>\r\n</root>\r\n'}
    for rel, raw in originals.items():
        path = client / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
    (output / "angel.dat").write_bytes(b"patched executable")
    (output / "autocombat.l").write_bytes(b"patched rotation")
    manifest = {"source_sha256": bridge.pe_tools.sha256(originals["angel.dat"]),
                "angel_sha256": bridge.pe_tools.sha256(b"patched executable"),
                "lua_sha256": bridge.pe_tools.sha256(b"patched rotation")}
    (output / "build.json").write_text(json.dumps(manifest), encoding="utf-8")
    monkeypatch.setattr(bridge.pe_tools, "_comprobar_cerrado", lambda path: None)
    return client, output, originals


def test_install_reinstall_restore(installation):
    client, output, originals = installation
    bridge.install(client, output)
    state = bridge._state_path(client).read_bytes()
    bridge.install(client, output)
    assert bridge._state_path(client).read_bytes() == state
    assert b"other.l" in (client / "setting/globalwnd.xml").read_bytes()
    bridge.restore(client)
    for rel, raw in originals.items():
        assert (client / rel).read_bytes() == raw
    bridge.restore(client)


def test_restore_refuses_later_changes(installation):
    client, output, _ = installation
    bridge.install(client, output)
    (client / "setting/globalwnd.xml").write_bytes(b"later plugin")
    with pytest.raises(bridge.BridgeError, match="发生变化"):
        bridge.restore(client)
    assert (client / "angel.dat").read_bytes() == b"patched executable"


def test_install_refuses_changed_client_and_tampered_build(installation):
    client, output, originals = installation
    (client / "angel.dat").write_bytes(b"new version")
    with pytest.raises(bridge.BridgeError):
        bridge.install(client, output)
    assert not bridge._state_path(client).exists()
    (client / "angel.dat").write_bytes(originals["angel.dat"])
    (output / "autocombat.l").write_bytes(b"bad")
    with pytest.raises(bridge.BridgeError):
        bridge.install(client, output)
    assert not bridge._state_path(client).exists()


def test_failed_install_rolls_back(installation, monkeypatch):
    client, output, originals = installation
    write = bridge.pe_tools._escribir_atomico

    def fail(path, raw):
        if path.name == "autocombat.l" and raw == b"patched rotation":
            raise OSError("write blocked")
        write(path, raw)

    monkeypatch.setattr(bridge.pe_tools, "_escribir_atomico", fail)
    with pytest.raises(OSError):
        bridge.install(client, output)
    for rel, raw in originals.items():
        assert (client / rel).read_bytes() == raw


def test_running_client_is_left_untouched(installation, monkeypatch):
    client, output, originals = installation

    def running(path):
        raise bridge.pe_tools.ErrorParche("客户端正在运行")

    monkeypatch.setattr(bridge.pe_tools, "_comprobar_cerrado", running)
    with pytest.raises(bridge.pe_tools.ErrorParche):
        bridge.install(client, output)
    assert not bridge._state_path(client).exists()
    for rel, raw in originals.items():
        assert (client / rel).read_bytes() == raw


def prepare_upgrade(installation):
    client, output, originals = installation
    bridge.install(client, output)
    old_state = bridge._state_path(client).read_bytes()
    old_files = {rel: (client / rel).read_bytes() for rel in bridge.FILES}
    (output / "angel.dat").write_bytes(b"guardian bridge")
    (output / "autocombat.l").write_bytes(b"guardian rotation")
    manifest = {"version": 2,
                "source_sha256": bridge.pe_tools.sha256(old_files["angel.dat"]),
                "angel_sha256": bridge.pe_tools.sha256(b"guardian bridge"),
                "lua_sha256": bridge.pe_tools.sha256(b"guardian rotation")}
    (output / "build.json").write_text(json.dumps(manifest), encoding="utf-8")
    return client, output, originals, old_state, old_files


def test_upgrade_reinstall_rollback_and_original_restore(installation):
    client, output, originals, old_state, old_files = prepare_upgrade(installation)
    bridge.install(client, output)
    new_state = bridge._state_path(client).read_bytes()
    assert (client / "angel.dat").read_bytes() == b"guardian bridge"
    assert json.loads(new_state)["files"]["angel.dat"]["backup"] == json.loads(old_state)["files"]["angel.dat"]["backup"]
    bridge.install(client, output)
    assert bridge._state_path(client).read_bytes() == new_state
    bridge.rollback(client)
    assert bridge._state_path(client).read_bytes() == old_state
    for rel, raw in old_files.items():
        assert (client / rel).read_bytes() == raw
    bridge.install(client, output)
    bridge.restore(client)
    for rel, raw in originals.items():
        assert (client / rel).read_bytes() == raw


def test_failed_upgrade_keeps_previous_version_and_manifest(installation, monkeypatch):
    client, output, _, old_state, old_files = prepare_upgrade(installation)
    write = bridge.pe_tools._escribir_atomico

    def fail(path, raw):
        if path.name == "autocombat.l" and raw == b"guardian rotation":
            raise OSError("write blocked")
        write(path, raw)

    monkeypatch.setattr(bridge.pe_tools, "_escribir_atomico", fail)
    with pytest.raises(OSError):
        bridge.install(client, output)
    assert bridge._state_path(client).read_bytes() == old_state
    for rel, raw in old_files.items():
        assert (client / rel).read_bytes() == raw


def test_upgrade_refuses_unrelated_changes_and_wrong_source(installation):
    client, output, _, old_state, old_files = prepare_upgrade(installation)
    (client / "script/autocombat.l").write_bytes(b"user edit")
    with pytest.raises(bridge.BridgeError, match="已改变"):
        bridge.install(client, output)
    (client / "script/autocombat.l").write_bytes(old_files["script/autocombat.l"])
    manifest = json.loads((output / "build.json").read_bytes())
    manifest["source_sha256"] = "wrong"
    (output / "build.json").write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(bridge.BridgeError, match="不符"):
        bridge.install(client, output)
    assert bridge._state_path(client).read_bytes() == old_state


def test_build_upgrade_uses_verified_original_baseline(installation, monkeypatch):
    client, output, originals, _, _ = prepare_upgrade(installation)
    script = output / "new.l"
    script.write_bytes(b"autocombatendstate autocombatguardtarget autocombatguardcast autocombatguardcurrent")
    monkeypatch.setattr(bridge.ac, "LUA_COMPILADO", script)
    monkeypatch.setattr(bridge.ac, "_validar_lua", lambda raw: None)
    monkeypatch.setattr(bridge, "unpack_client", lambda raw: raw)
    monkeypatch.setattr(bridge.pe_tools, "find_upx", lambda: "unused")
    monkeypatch.setattr(bridge.pe_tools, "pack", lambda raw, upx: raw)
    seen = []
    def patch(raw):
        seen.append(raw)
        return b"new patched image"
    monkeypatch.setattr(bridge, "patch_image", patch)
    (output / "angel-unpacked.dat").write_bytes(b"previous unpacked build")
    result = bridge.build(client, output)
    assert seen == [originals["angel.dat"]]
    assert result["baseline_sha256"] == bridge.pe_tools.sha256(originals["angel.dat"])
    assert list((output / "history").glob("*/build.json"))
    info = json.loads(bridge._state_path(client).read_bytes())["files"]["angel.dat"]
    (client / info["backup"]).write_bytes(b"corrupt backup")
    with pytest.raises(bridge.BridgeError, match="备份校验失败"):
        bridge.build(client, output)
