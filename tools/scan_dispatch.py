# -*- coding: utf-8 -*-
"""Busca patrones de despacho: shl reg,4 / imul reg,reg,0x10 en .text."""
import io
import sys
import struct

import capstone
import pefile

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

EXE = r'D:\Angels-Online-Preservation\scratch\angel-cn-unpacked.exe'
pe = pefile.PE(EXE, fast_load=True)
base = pe.OPTIONAL_HEADER.ImageBase
data = pe.__data__

md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32)
md.detail = True

FUN_LO, FUN_HI = 0x5e2b70, 0x5e7000  # registrar (excluir)

pats = {
    'shl4': bytes.fromhex('c1e004 c1e104 c1e204 c1e304 c1e504 c1e604 c1e704'),
    'imul10': bytes.fromhex('6bc910 6bd210 6bdb10 6bf910'),
}
# construir lista de patrones individuales
singles = []
for k, blob in pats.items():
    for i in range(0, len(blob), 3):
        singles.append((blob[i:i + 3], k))

for s in pe.sections:
    if b'.text' not in s.Name:
        continue
    body = data[s.PointerToRawData:s.PointerToRawData + min(s.SizeOfRawData, s.Misc_VirtualSize)]
    for pat, kind in singles:
        pos = 0
        while True:
            i = body.find(pat, pos)
            if i < 0:
                break
            pos = i + 1
            va = base + s.VirtualAddress + i
            if FUN_LO <= va < FUN_HI:
                continue
            print('=== %s @ 0x%08x ===' % (kind, va))
            o = s.PointerToRawData + i - 0x20
            va0 = base + s.VirtualAddress + (i - 0x20)
            cnt = 0
            for ins in md.disasm(data[o:o + 0x70], va0):
                if ins.address < va:
                    continue
                print('  0x%08x  %-7s %s' % (ins.address, ins.mnemonic, ins.op_str))
                cnt += 1
                if cnt > 14:
                    break
            print()
