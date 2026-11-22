# -*- coding: utf-8 -*-
"""Todas las apariciones de mov reg32, 0x2f / push 0x2f en .text."""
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

pats = [bytes([r]) + struct.pack('<I', 0x2f) for r in (0xb8, 0xb9, 0xba, 0xbb, 0xbe, 0xbf, 0xbd)]
pats.append(b'\x68' + struct.pack('<I', 0x2f))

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
            print('0x%08x' % va)
