# -*- coding: utf-8 -*-
import struct
import pefile
import io
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
pe = pefile.PE(r'D:\Angels-Online-Preservation\scratch\angel-cn-unpacked.exe', fast_load=True)
base = pe.OPTIONAL_HEADER.ImageBase
data = pe.__data__
for s in pe.sections:
    if b'.text' not in s.Name:
        continue
    raw = s.PointerToRawData
    vsize = min(s.SizeOfRawData, s.Misc_VirtualSize)
    body = data[raw:raw + vsize]
    pos = 0
    hits = []
    while True:
        i = body.find(b'\x2f\x00', pos)
        if i < 0:
            break
        pos = i + 1
        if i >= 3 and body[i - 3] == 0x66 and body[i - 2] == 0xc7:
            hits.append(base + s.VirtualAddress + i - 3)
    print('mov word [mem],0x2f hits:', len(hits))
    for h in hits:
        print('  0x%08x' % h)
