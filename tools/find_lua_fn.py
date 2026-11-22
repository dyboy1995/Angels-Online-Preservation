# -*- coding: utf-8 -*-
"""Encuentra funciones Lua registradas por nombre (tabla {nombre, fn}) en el exe."""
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

NAMES = sys.argv[1:] or ['initbankwnd']


def find_all(needle):
    res = []
    pos = 0
    while True:
        i = data.find(needle, pos)
        if i < 0:
            break
        pos = i + 1
        res.append(i)
    return res


for name in NAMES:
    nb = name.encode('ascii') + b'\x00'
    for off in find_all(nb):
        # en la tabla de registro {ptr_nombre, ptr_fn} el puntero al nombre
        # precede: buscar dword que apunte a este offset
        va_str = base + off
        # escanear .rdata por el puntero
        for s in pe.sections:
            if b'.rdata' not in s.Name and b'.data' not in s.Name:
                continue
            raw = s.PointerToRawData
            ln = min(s.SizeOfRawData, s.Misc_VirtualSize)
            body = data[raw:raw + ln]
            target = struct.pack('<I', va_str)
            j = body.find(target)
            while j >= 0:
                fn = struct.unpack_from('<I', body, j + 4)[0]
                if 0x400000 <= fn < 0x900000:
                    print('%s: nombre@0x%08x tabla@0x%08x fn=0x%08x' % (
                        name, va_str, base + s.VirtualAddress + j, fn))
                j = body.find(target, j + 1)
