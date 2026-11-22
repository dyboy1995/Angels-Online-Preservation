# -*- coding: utf-8 -*-
"""Encuentra registros Lua {nombre, fn} con mapeo VA correcto."""
import io
import sys
import struct

import pefile

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

EXE = r'D:\Angels-Online-Preservation\scratch\angel-cn-unpacked.exe'
pe = pefile.PE(EXE, fast_load=True)
base = pe.OPTIONAL_HEADER.ImageBase
data = pe.__data__

secs = []
for s in pe.sections:
    secs.append((s.Name.decode().rstrip('\x00'), s.VirtualAddress,
                 max(s.Misc_VirtualSize, s.SizeOfRawData), s.PointerToRawData))


def off2va(off):
    for name, va, sz, raw in secs:
        if raw <= off < raw + sz:
            return base + va + (off - raw)
    return None


def va2off(va):
    rva = va - base
    for name, sva, sz, raw in secs:
        if sva <= rva < sva + sz:
            return raw + (rva - sva)
    return None


def cstr(va):
    o = va2off(va)
    if o is None:
        return None
    end = data.find(b'\x00', o)
    return data[o:end].decode('ascii', 'replace')


NAMES = sys.argv[1:] or ['initbankwnd', 'isbankrent', 'hasbankkey', 'getbankbagmsg', 'sendrentbank']

for name in NAMES:
    nb = name.encode('ascii') + b'\x00'
    pos = 0
    while True:
        i = data.find(nb, pos)
        if i < 0:
            break
        pos = i + 1
        va_str = off2va(i)
        if va_str is None:
            continue
        # buscar punteros a va_str en .rdata/.data
        target = struct.pack('<I', va_str)
        for nm, sva, sz, raw in secs:
            if nm not in ('.rdata', '.data'):
                continue
            body = data[raw:raw + min(sz, pe.sections[0].SizeOfRawData * 0 + 0x200000)]
            j = body.find(target)
            while j >= 0:
                # probar como primer elemento del par {nombre, fn}
                fn = struct.unpack_from('<I', body, j + 4)[0]
                if 0x400000 <= fn < 0x900000 and va2off(fn) is not None:
                    print('%s: str@0x%08x par@0x%08x fn=0x%08x' % (
                        name, va_str, base + sva + j, fn))
                j = body.find(target, j + 1)
