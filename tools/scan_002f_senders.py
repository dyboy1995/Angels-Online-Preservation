# -*- coding: utf-8 -*-
"""Encuentra todas las funciones que envian C2S 0x002F y muestra que byte de
contenedor escriben, para distinguir 'alquilar' (0x17) de arrastres."""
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


def va2off(va):
    rva = va - base
    for s in pe.sections:
        if s.VirtualAddress <= rva < s.VirtualAddress + max(s.Misc_VirtualSize, s.SizeOfRawData):
            return s.PointerToRawData + (rva - s.VirtualAddress)
    return None


def func_bounds(va):
    """Retrocede hasta el alineado con cc/int3 y avanza hasta el ret+padding."""
    o = va2off(va)
    start = o
    while start > 0 and data[start - 1] not in (0xcc, 0x90, 0xc3):
        start -= 1
    end = o
    while end < len(data) - 4:
        # fin: ret/retN seguido de int3 x2
        if data[end] in (0xc3, 0xc2) and data[end + 1] == 0xcc and data[end + 2] == 0xcc:
            break
        end += 1
    return start, end + 2


# buscar escrituras del opcode 0x2f: 66 c7 00 2f 00 / 66 c7 40 xx 2f 00 etc.
hits = []
for s in pe.sections:
    if b'.text' not in s.Name:
        continue
    raw = s.PointerToRawData
    vsize = min(s.SizeOfRawData, s.Misc_VirtualSize)
    body = data[raw:raw + vsize]
    pos = 0
    while True:
        i = body.find(b'\x2f\x00', pos)
        if i < 0:
            break
        pos = i + 1
        # comprobar si precede un 66 c7 /r
        if i >= 2 and body[i - 2] == 0x66 and body[i - 1] == 0xc7:
            va = base + s.VirtualAddress + i - 2
            hits.append(va)

print('escrituras de opcode 0x2f:', len(hits))
seen = set()
for va in hits:
    fs, fe = func_bounds(va)
    if fs in seen:
        print('  (misma funcion que 0x%08x) 0x%08x' % (fs + base, va))
        continue
    seen.add(fs)
    print('=== funcion 0x%08x (escritura en 0x%08x) ===' % (fs + base, va))
    o = va2off(fs + base)
    for ins in md.disasm(data[o:o + (fe - fs) + 8], fs + base):
        print('  0x%08x  %-7s %s' % (ins.address, ins.mnemonic, ins.op_str))
        if ins.address >= va + 8:
            break
    print()
