# -*- coding: utf-8 -*-
import pefile
import struct
import io
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
pe = pefile.PE(r'D:\Angels-Online-Preservation\scratch\angel-cn-unpacked.exe', fast_load=True)
base = pe.OPTIONAL_HEADER.ImageBase
for va in (0x59a800, 0x5eeda0, 0x613700):
    rva = va - base
    hit = None
    for s in pe.sections:
        if s.VirtualAddress <= rva < s.VirtualAddress + max(s.Misc_VirtualSize, s.SizeOfRawData):
            hit = (s.Name, s.PointerToRawData + (rva - s.VirtualAddress))
    print(hex(va), '->', hit)
