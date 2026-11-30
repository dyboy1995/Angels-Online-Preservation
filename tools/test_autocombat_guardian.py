"""Execute emitted x86 and real handle resolver; stub only engine side effects."""
import struct

import pytest
from unicorn.x86_const import (
    UC_X86_REG_EAX, UC_X86_REG_ECX, UC_X86_REG_EBP, UC_X86_REG_ESP,
    UC_X86_REG_EBX, UC_X86_REG_ESI, UC_X86_REG_EDI,
)

from test_autocombat_end import BridgeVM, image
import autocombat_end as bridge


class GuardianVM(BridgeVM):
    controller, world, array = 0x21000000, 0x21020000, 0x21024000
    actor, target, vtable = 0x21030000, 0x21040000, 0x21050000
    actor_handle, target_handle = 0x12340001, 0xABCD0002

    def __init__(self, image):
        super().__init__(image)
        self.vm.mem_map(0x21000000, 0x60000)
        self.write32(0xA41C3C, self.controller)
        self.write32(self.controller + 8, self.world)
        self.vm.mem_write(self.controller + 0x151A4, b"\1")
        self.write32(0xB17DF4, 0)
        for offset, value in ((0x23AC, self.array), (0x23C8, self.actor_handle), (0x23DC, 2)):
            self.write32(self.world + offset, value)
        self.write32(self.array + 4, self.actor)
        self.write32(self.array + 8, self.target)
        for entity, handle in ((self.actor, self.actor_handle), (self.target, self.target_handle)):
            self.write32(entity + 0xBC, handle)
            self.write32(entity + 0x284, 100)
            self.write32(entity, self.vtable)
        self.write32(self.actor + 0x33C, self.target_handle)
        self.write32(self.actor + 0x5328, 1)
        self.write32(self.actor + 0x532C, self.target_handle)
        self.write32(self.target + 0xC4, 0xFFF58000)  # -11, signed 16.16
        self.write32(self.target + 0xC8, 0x00634000)  # 99
        self.write32(self.vtable + 4, 0x30000050)
        self.monster, self.hostile, self.cooldown, self.accept = True, True, False, True
        self.results, self.casts, self.checks = [], [], []
        for page in range(2):
            for slot in range(6):
                self.vm.mem_write(self.slot_address(page, slot), b"\1" + struct.pack("<I", 1000 + page*12 + slot))
        for address, code in ((0x30000050, b"\xc2\x04\0"), (0x4AC3A0, b"\xc2\x04\0"),
                              (0x4B6550, b"\xc2\x04\0"), (0x4B8A80, b"\xc2\x10\0"),
                              (0x7F1F40, b"\xc3"), (0x7F38B0, b"\xc3")):
            self.vm.mem_write(address, code)
        table = self.read32(bridge.TABLE_REFERENCE)
        length = bridge.TABLE_END - bridge.TABLE
        self.entries = {"target": self.read32(table + length + 12),
                        "cast": self.read32(table + length + 20),
                        "current": self.read32(table + length + 28)}

    def slot_address(self, page, slot):
        return self.controller + 0x60E8 + page*0x6C + slot*9

    def call(self, vm, address, size, user):
        sp = vm.reg_read(UC_X86_REG_ESP)
        if address == 0x30000050:
            assert vm.reg_read(UC_X86_REG_ECX) == self.target
            assert self.read32(sp + 4) == 0x80000202
            vm.reg_write(UC_X86_REG_EAX, int(self.monster))
        elif address == 0x4AC3A0:
            assert vm.reg_read(UC_X86_REG_ECX) == self.actor
            assert self.read32(sp + 4) == self.target
            vm.reg_write(UC_X86_REG_EAX, int(self.hostile))
        elif address == 0x4B6550:
            assert vm.reg_read(UC_X86_REG_ECX) == self.actor
            self.checks.append(self.read32(sp + 4))
            vm.reg_write(UC_X86_REG_EAX, int(self.cooldown))
        elif address == 0x4B8A80:
            assert vm.reg_read(UC_X86_REG_ECX) == self.actor
            self.casts.append(tuple(self.read32(sp + offset) for offset in (4, 8, 12, 16)))
            vm.reg_write(UC_X86_REG_EAX, int(self.accept))
        elif address == 0x7F1F40:
            assert self.read32(sp + 4) == 0x20008000
            self.results.append(struct.unpack("<i", bytes(vm.mem_read(sp + 8, 4)))[0])
        elif address == 0x7F38B0:
            assert self.read32(sp + 4) == 0x20008000
            vm.reg_write(UC_X86_REG_EAX, self.args[self.read32(sp + 8) - 1] & 0xFFFFFFFF)
        else:
            super().call(vm, address, size, user)

    def run_guard(self, entry="target", page=0, slot=0, expected=None):
        self.args = (page, slot, self.target_handle if expected is None else expected)
        self.results, self.casts, self.checks = [], [], []
        self.write32(0x20010000, 0x30000100)
        self.write32(0x20010004, 0x20008000)
        saved = {UC_X86_REG_EBP: 0x11223344, UC_X86_REG_EBX: 0x12340001,
                 UC_X86_REG_ESI: 0x12340002, UC_X86_REG_EDI: 0x12340003}
        before = bytes(self.vm.mem_read(self.controller, 0x18000))
        for reg, val in saved.items():
            self.vm.reg_write(reg, val)
        self.vm.reg_write(UC_X86_REG_ESP, 0x20010000)
        self.vm.emu_start(self.entries[entry], 0x30000100, count=1500)
        assert self.vm.reg_read(UC_X86_REG_ESP) == 0x20010004
        assert self.vm.reg_read(UC_X86_REG_EAX) == 1
        for reg, val in saved.items():
            assert self.vm.reg_read(reg) == val
        assert before == bytes(self.vm.mem_read(self.controller, 0x18000))
        return self.results[0]


def test_guardian_explicit_target_signed_handle_and_coordinates(image):
    sim = GuardianVM(image)
    assert sim.run_guard() == -1412628478  # ABCD0002 as signed Lua integer
    for page in range(2):
        for slot in range(6):
            assert sim.run_guard("cast", page, slot)
            skill = 1000 + page*12 + slot
            assert sim.checks == [skill]
            assert sim.casts == [(skill, sim.target, 0xFFFFFFF5, 99)]
    sim.accept = False
    assert not sim.run_guard("cast")
    assert len(sim.casts) == 1


@pytest.mark.parametrize("condition", [
    "no_controller", "no_world", "no_array", "guardian_off", "paused", "shutdown",
    "no_player", "stale_player", "player_dead", "player_dead_animation", "no_target",
    "out_of_bounds", "stale_target", "target_removed", "self", "not_monster", "friendly",
    "dead_target", "zero_hp", "no_vtable",
])
def test_invalid_states_do_not_read_bad_pointers_or_cast(image, condition):
    s = GuardianVM(image)
    changes = {
        "no_controller": (0xA41C3C, 0), "no_world": (s.controller+8, 0),
        "no_array": (s.world+0x23AC, 0), "guardian_off": (s.controller+0x151A4, 0),
        "paused": (0xB17DF4, 0xFFFFFFFF), "shutdown": (0xB17DF4, 1),
        "no_player": (s.array+4, 0), "stale_player": (s.actor+0xBC, 0x22340001),
        "player_dead": (s.actor+0x284, 0), "player_dead_animation": (s.actor+0x3BE, 7),
        "no_target": (s.actor+0x33C, 0), "out_of_bounds": (s.world+0x23DC, 1),
        "stale_target": (s.target+0xBC, 0xABCE0002), "target_removed": (s.array+8, 0),
        "self": (s.actor+0x33C, s.actor_handle), "dead_target": (s.target+0x3BE, 7),
        "zero_hp": (s.target+0x284, 0), "no_vtable": (s.target, 0),
    }
    if condition in changes:
        s.write32(*changes[condition])
    if condition == "not_monster": s.monster = False
    if condition == "friendly": s.hostile = False
    assert s.run_guard() == 0
    assert s.run_guard("current") == 0
    assert not s.run_guard("cast")
    assert not s.casts and not s.checks


def test_action_lifecycle_and_unknown_monster_hp(image):
    s = GuardianVM(image)
    s.write32(s.target + 0x284, 0xFFFFFFFF)
    assert s.run_guard() != 0
    s.write32(s.actor + 0x5328, 0)
    s.write32(s.actor + 0x534C, 4)
    s.write32(s.actor + 0x5350, s.target_handle)
    assert s.run_guard() == 0  # stale last-command cache must not arm rotation
    # current() only validates identity/liveness. Lua requires an unexpired
    # strict-command observation before calling cast() during this gap.
    assert s.run_guard("current") != 0
    assert s.run_guard("cast")
    for offset, kind in ((0x334, 3), (0x334, 4), (0x5328, 1), (0x5328, 5),
                         (0x533C, 1), (0x533C, 5)):
        s.write32(s.actor + offset, kind)
        s.write32(s.actor + 0x5340, s.target_handle)
        assert s.run_guard() != 0
        s.write32(s.actor + offset, 0)


@pytest.mark.parametrize("offset,value", [(0x5328, 0), (0x5328, 2), (0x532C, 0xBBBB0002)])
def test_stale_command_cannot_arm_or_renew_lease(image, offset, value):
    s = GuardianVM(image)
    s.write32(s.actor + offset, value)
    assert s.run_guard() == 0
    assert s.run_guard("current") != 0


@pytest.mark.parametrize("page,slot", [(-1,0), (2,0), (0,-1), (0,6), (0,0x7FFFFFFF)])
def test_bad_hotbar_bounds(image, page, slot):
    s = GuardianVM(image)
    assert not s.run_guard("cast", page, slot)
    assert not s.casts and not s.checks


def test_revalidation_empty_items_cooldown(image):
    s = GuardianVM(image)
    assert s.run_guard() != 0
    assert not s.run_guard("cast", expected=0xABCE0002)
    assert not s.casts
    for kind in (0, 2, 3, 4):
        s.vm.mem_write(s.slot_address(0,0), bytes([kind]))
        assert not s.run_guard("cast")
        assert not s.casts and not s.checks
    s.vm.mem_write(s.slot_address(0,0), b"\1\0\0")
    assert not s.run_guard("cast")
    s.vm.mem_write(s.slot_address(0,0), b"\1\xe8\3")
    s.cooldown = True
    assert not s.run_guard("cast")
    assert s.checks == [1000] and not s.casts
