# -*- coding: utf-8 -*-
"""Vuelca la tabla Lua {nombre, fn} alrededor de 0x8c4e80."""
import io
import sys
import struct

import pefile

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


def cstr(va):
    o = va2off(va)
    if o is None:
        return None
    end = data.find(b'\x00', o)
    return data[o:end].decode('ascii', 'replace')


for tbl in range(0x8c4e00, 0x8c4f00, 8):
    name_ptr, fn = struct.unpack_from('<II', data, va2off(tbl))
    nm = cstr(name_ptr) if 0x800000 <= name_ptr < 0x950000 else None
    if nm:
        print('0x%08x  %-22s fn=0x%08x' % (tbl, nm, fn))
