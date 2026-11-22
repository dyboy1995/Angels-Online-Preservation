# -*- coding: utf-8 -*-
"""Escanea .text buscando cualquier palabra de 4 bytes que sea un desplazamiento
valido de la tabla de handlers (0x7b0 + k*0x10, k en 0..0x1FF), fuera del
registro. Cada hit se desensambla con contexto."""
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

FUN_LO, FUN_HI = 0x5e2b70, 0x5e7000
OFFS = set(range(0x7b0, 0x27b1, 0x10))

for s in pe.sections:
    if b'.text' not in s.Name:
        continue
    raw = s.PointerToRawData
    vsize = min(s.SizeOfRawData, s.Misc_VirtualSize)
    body = data[raw:raw + vsize]
    i = 0
    shown = 0
    while i < len(body) - 4:
        w = struct.unpack_from('<I', body, i)[0]
        if w in OFFS:
            va = base + s.VirtualAddress + i
            if FUN_LO <= va < FUN_HI:
                i += 1
                continue
            # contexto: desensamblar desde 0x18 bytes antes (puede desalinear,
            # es solo orientativo)
            o2 = max(0, i - 0x18)
            va0 = base + s.VirtualAddress + o2
            lines = []
            for ins in md.disasm(data[raw + o2:raw + i + 8], va0):
                if ins.address + ins.size <= va or ins.address > va + 6:
                    continue
                mark = ' <<<' if ins.address <= va < ins.address + ins.size else ''
                lines.append('  0x%08x  %-7s %s%s' % (ins.address, ins.mnemonic, ins.op_str, mark))
            print('=== off 0x%04x @ 0x%08x ===' % (w, va))
            print('\n'.join(lines))
            print()
            shown += 1
            if shown > 60:
                sys.exit(0)
        i += 1
