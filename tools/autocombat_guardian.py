"""CN 8.6.5.7 guardian target/cast bridge machine code.

Addresses and state lifecycle evidence: docs/AUTOCOMBAT_GUARDIAN_TARGET_2026-11-25.md.
The helper reads engine-owned state, never writes the manual selection, and
delegates casting to the same engine entry point as Smart Script 0x55C410.
"""


def append_guardian(payload, address, Code):
    c = Code(address + len(payload))
    # Internal helper(strict): EAX=target, EDX=player, ECX=controller; EAX=0
    # on failure. strict=1 requires a current combat command. strict=0 only
    # revalidates the current live hostile target, for Lua's bounded lease.
    # Preserve all callee-saved registers for both Lua wrappers below.
    c.mark("target_helper")
    c.emit("53 56 57 8b 1d 3c 1c a4 00 85 db")
    c.jump("0f 84", "invalid")
    c.emit("80 bb a4 51 01 00 00")
    c.jump("0f 84", "invalid")
    c.emit("83 3d f4 7d b1 00 00")
    c.jump("0f 85", "invalid")
    c.emit("8b 7b 08 85 ff")
    c.jump("0f 84", "invalid")
    c.emit("83 bf ac 23 00 00 00")
    c.jump("0f 84", "invalid")
    c.emit("ff b7 c8 23 00 00 8b cf")
    c.call(0x532730)  # generation-checked entity resolver, ret 4
    c.emit("85 c0")
    c.jump("0f 84", "invalid")
    c.emit("8b f0 83 be 84 02 00 00 00")
    c.jump("0f 8e", "invalid")  # local player HP <= 0
    c.emit("80 be be 03 00 00 07")
    c.jump("0f 84", "invalid")
    c.emit("8b 86 3c 03 00 00 85 c0")
    c.jump("0f 84", "invalid")
    c.emit("83 7c 24 10 00")  # argument after 3 saved registers + return address
    c.jump("0f 84", "resolve")
    # +33C survives a completed action. Require a matching active/queued action,
    # not the stale +534C/+5350 'last command' fields.
    c.emit("83 be 34 03 00 00 03")
    c.jump("0f 84", "resolve")
    c.emit("83 be 34 03 00 00 04")
    c.jump("0f 84", "resolve")
    for kind, target, next_label in ((0x5328, 0x532C, "pending"),
                                      (0x533C, 0x5340, "invalid")):
        c.emit("8b 96 " + kind.to_bytes(4, "little").hex() + " 83 fa 01")
        c.jump("0f 84", "match_" + next_label)
        c.emit("83 fa 05")
        c.jump("0f 85", next_label)
        c.mark("match_" + next_label)
        c.emit("3b 86 " + target.to_bytes(4, "little").hex())
        c.jump("0f 84", "resolve")
        if next_label == "pending":
            c.mark("pending")
        else:
            c.jump("e9", "invalid")
    c.mark("resolve")
    c.emit("50 8b cf")
    c.call(0x532730)
    c.emit("85 c0")
    c.jump("0f 84", "invalid")
    c.emit("8b f8 3b fe")
    c.jump("0f 84", "invalid")
    c.emit("8b 07 85 c0")
    c.jump("0f 84", "invalid")
    c.emit("83 78 04 00")
    c.jump("0f 84", "invalid")
    c.emit("68 02 02 00 80 8b cf ff 50 04 84 c0")
    c.jump("0f 84", "invalid")  # monster vtable type predicate
    c.emit("80 bf be 03 00 00 07")
    c.jump("0f 84", "invalid")
    # Monster HP may be -1 (unknown before a status update); zero is dead.
    c.emit("83 bf 84 02 00 00 00")
    c.jump("0f 84", "invalid")
    c.emit("57 8b ce")
    c.call(0x4AC3A0)  # native hostility predicate, ret 4
    c.emit("84 c0")
    c.jump("0f 84", "invalid")
    c.emit("8b c7 8b d6 8b cb")
    c.jump("e9", "helper_return")
    c.mark("invalid")
    c.emit("31 c0")
    c.mark("helper_return")
    c.emit("5f 5e 5b c2 04 00")

    for name, strict in (("autocombatguardtarget", 1), ("autocombatguardcurrent", 0)):
        c.mark(name)
        c.emit("55 8b ec 6a %02x" % strict)
        c.call("target_helper")
        c.emit("85 c0")
        c.jump("0f 84", "push_" + name)
        c.emit("8b 80 bc 00 00 00")
        c.mark("push_" + name)
        c.emit("50 ff 75 08")
        c.call(0x7F1F40)  # signed handle matches existing appdata ABI
        c.emit("83 c4 08 b8 01 00 00 00 5d c3")

    c.mark("autocombatguardcast")
    c.emit("55 8b ec 53 56 57 83 ec 0c 8b 75 08")
    # locals: page -10, slot -14, expected handle -18.
    for index, offset in ((1, "f0"), (2, "ec"), (3, "e8")):
        c.emit("6a %02x 56" % index)
        c.call(0x7F38B0)  # luaL_checkinteger
        c.emit("83 c4 08 89 45 " + offset)
    c.emit("83 7d f0 01")
    c.jump("0f 87", "cast_failed")  # unsigned check rejects negative page
    c.emit("83 7d ec 05")
    c.jump("0f 87", "cast_failed")
    c.emit("6a 00")
    c.call("target_helper")  # Lua owns the lease; revalidate live target now
    c.emit("85 c0")
    c.jump("0f 84", "cast_failed")
    c.emit("8b f8 8b f2 8b 87 bc 00 00 00 3b 45 e8")
    c.jump("0f 85", "cast_failed")
    c.emit("6b 45 f0 6c 6b 55 ec 09 03 c2 8d 84 01 e8 60 00 00")
    c.emit("80 38 01")
    c.jump("0f 85", "cast_failed")  # only magic entries, never items/emotes
    c.emit("0f b7 58 01 85 db")
    c.jump("0f 84", "cast_failed")
    c.emit("53 8b ce")
    c.call(0x4B6550)  # same cooldown check as guardian native 0x55C410
    c.emit("84 c0")
    c.jump("0f 85", "cast_failed")
    c.emit("8b 87 c8 00 00 00 c1 f8 10 50")
    c.emit("8b 87 c4 00 00 00 c1 f8 10 50 57 53 8b ce")
    c.call(0x4B8A80)  # (magicID, entity*, x, y), this=local player, ret 16
    c.emit("0f b6 c0")
    c.jump("e9", "cast_result")
    c.mark("cast_failed")
    c.emit("31 c0")
    c.mark("cast_result")
    c.emit("50 ff 75 08")
    c.call(0x7F2200)
    c.emit("83 c4 08 b8 01 00 00 00 83 c4 0c 5f 5e 5b 5d c3")
    entries = {name: c.labels[name] for name in
               ("autocombatguardtarget", "autocombatguardcast", "autocombatguardcurrent")}
    payload.extend(c.finish())
    return entries
