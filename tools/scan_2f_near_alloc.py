# -*- coding: utf-8 -*-
"""Para cada llamada a 0x4c0fd0 mira si en las ~0x80 bytes siguientes aparece
el valor 0x2f en cualquier instraccion (opcode 0x2f written de cualquier forma)."""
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
ALLOC = 0x4c0fd0


def va2off(va):
    rva = va - base
    for s in pe.sections:
        if s.VirtualAddress <= rva < s.VirtualAddress + max(s.Misc_VirtualSize, s.SizeOfRawData):
            return s.PointerToRawData + (rva - s.VirtualAddress)
    return None


calls = []
for s in pe.sections:
    if b'.text' not in s.Name:
        continue
    raw = s.PointerToRawData
    vsize = min(s.SizeOfRawData, s.Misc_VirtualSize)
    body = data[raw:raw + vsize]
    for i in range(len(body) - 5):
        if body[i] == 0xe8 and struct.unpack_from('<i', body, i + 1)[0] + base + s.VirtualAddress + i + 5 == ALLOC:
            calls.append(base + s.VirtualAddress + i)

n = 0
for va in calls:
    o = va2off(va)
    for ins in md.disasm(data[o:o + 0x80], va):
        if '0x2f' in ins.op_str:
            print('0x%08x: %s %s' % (ins.address, ins.mnemonic, ins.op_str))
            n += 1
            break
print('total con 0x2f cerca:', n)
