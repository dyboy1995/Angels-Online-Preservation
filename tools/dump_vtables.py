# -*- coding: utf-8 -*-
"""Vuelca vtables del cliente y desensambla los metodos."""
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


def va2off(va):
    rva = va - base
    for s in pe.sections:
        if s.VirtualAddress <= rva < s.VirtualAddress + max(s.Misc_VirtualSize, s.SizeOfRawData):
            return s.PointerToRawData + (rva - s.VirtualAddress)
    return None


md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32)

for vt in [0x8bd12c, 0x8bd114, 0x8bd108]:
    o = va2off(vt)
    print('=== vtable 0x%x ===' % vt)
    for i in range(8):
        fn = struct.unpack_from('<I', data, o + i * 4)[0]
        print('  [%d] 0x%08x' % (i, fn))
    print()
