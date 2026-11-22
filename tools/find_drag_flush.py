# -*- coding: utf-8 -*-
"""Encuentra quien lee los globales del arrastre 0xa4156e/0xa41588/0xa41590
y desensambla la funcion que construye el paquete C2S del arrastre."""
import io
import sys
import struct

import pefile
import capstone

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

EXE = r'D:\Angels-Online-Preservation\scratch\angel-cn-unpacked.exe'
pe = pefile.PE(EXE, fast_load=True)
base = pe.OPTIONAL_HEADER.ImageBase
data = pe.__data__
md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32)

TARGETS = [0xa4156e, 0xa41588, 0xa41590, 0xa4158c]
hits = []
for s in pe.sections:
    if b'.text' not in s.Name:
        continue
    raw = s.PointerToRawData
    vsize = min(s.SizeOfRawData, s.Misc_VirtualSize)
    body = data[raw:raw + vsize]
    for t in TARGETS:
        pat = struct.pack('<I', t)
        pos = 0
        while True:
            i = body.find(pat, pos)
            if i < 0:
                break
            pos = i + 1
            hits.append((base + s.VirtualAddress + i, t))

print('referencias:', [(hex(va), hex(t)) for va, t in hits])
seen = set()
for va, t in hits:
    fs = va & ~0xf
    if fs in seen:
        continue
    seen.add(fs)
    print('=== contexto @0x%08x (global 0x%x) ===' % (va, t))
    o = va - base
    for sec in pe.sections:
        if b'.text' in sec.Name:
            raw = sec.PointerToRawData + (o - sec.VirtualAddress)
            break
    for ins in md.disasm(data[raw - 0x30:raw + 0x60], va - 0x30):
        mark = ' <<<' if ins.address <= va < ins.address + ins.size else ''
        print('  0x%08x  %-7s %s%s' % (ins.address, ins.mnemonic, ins.op_str, mark))
    print()
