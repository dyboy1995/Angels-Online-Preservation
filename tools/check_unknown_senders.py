# -*- coding: utf-8 -*-
"""Desensambla las funciones con opcode desconocido cerca del alloc para ver
si escriben 0x2f (contenedor) en el cuerpo."""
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

SITES = [0x004c477e, 0x00517cbe, 0x0053a38e, 0x0055e3c9, 0x0055e64b, 0x005aa024,
         0x00612b4f, 0x00612cde, 0x00612e4b, 0x00612edb, 0x00612fde, 0x0061370b]

for site in SITES:
    rva = site - base
    for s in pe.sections:
        if s.VirtualAddress <= rva < s.VirtualAddress + max(s.Misc_VirtualSize, s.SizeOfRawData):
            o = s.PointerToRawData + (rva - s.VirtualAddress)
            break
    print('=== alloc call @0x%08x ===' % site)
    for ins in md.disasm(data[o - 0x20:o + 0x60], site - 0x20):
        mark = ' <<<' if ins.address == site else ''
        print('  0x%08x  %-7s %s%s' % (ins.address, ins.mnemonic, ins.op_str, mark))
    print()
