# -*- coding: utf-8 -*-
"""Encuentra TODOS los constructores de paquetes C2S opcode 0x002F y extrae el
byte de contenedor que escribe cada uno."""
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

pats = []
for reg in (0xb8, 0xb9, 0xba, 0xbb, 0xbe, 0xbf):
    pats.append(bytes([reg]) + struct.pack('<I', 0x2f))

hits = []
for s in pe.sections:
    if b'.text' not in s.Name:
        continue
    raw = s.PointerToRawData
    vsize = min(s.SizeOfRawData, s.Misc_VirtualSize)
    body = data[raw:raw + vsize]
    for pat in pats:
        pos = 0
        while True:
            i = body.find(pat, pos)
            if i < 0:
                break
            pos = i + 1
            va = base + s.VirtualAddress + i
            # debe seguir una escritura word [reg] (66 89 ...) en 0x30 bytes
            win = body[i + 5:i + 5 + 0x30]
            if b'\x66\x89' in win:
                hits.append(va)

print('envios potenciales 0x2f:', len(hits))
for va in sorted(set(hits)):
    print('=== builder @0x%08x ===' % va)
    o = va - base
    for sec in pe.sections:
        if b'.text' in sec.Name:
            raw = sec.PointerToRawData + (o - sec.VirtualAddress)
            break
    for ins in md.disasm(data[raw - 0x40:raw + 0x80], va - 0x40):
        mark = ' <<<' if ins.address <= va < ins.address + ins.size else ''
        print('  0x%08x  %-7s %s%s' % (ins.address, ins.mnemonic, ins.op_str, mark))
    print()
