# -*- coding: utf-8 -*-
"""Busca accesos a la tabla de handlers: disp32 = 0x7b0 + op*0x10.

La tabla vive en stage+0x7b0 con entradas de 0x10 bytes {fn,0,0,0}.
El despacho probablemente usa `call dword ptr [reg + 0x7b0 + op*0x10]` con el
desplazamiento incrustado (ff 90..ff 97 disp32) o via edx/ecx.
"""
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
md.detail = True

FUN_LO, FUN_HI = 0x5e2b70, 0x5e7000

for s in pe.sections:
    if b'.text' not in s.Name:
        continue
    raw = s.PointerToRawData
    vsize = min(s.SizeOfRawData, s.Misc_VirtualSize)
    body = data[raw:raw + vsize]
    i = 0
    while i < len(body) - 8:
        # ff /2 con modrm mod=10 (disp32): ff 90..ff 97  => call [reg+disp32]
        # 8b /r mod=10: mov reg, [reg+disp32]  (8b 80..8b bf)
        if body[i] == 0xff and 0x90 <= body[i + 1] <= 0x97:
            disp = struct.unpack_from('<i', body, i + 2)[0]
            va = base + s.VirtualAddress + i
            if FUN_LO <= va < FUN_HI:
                i += 1
                continue
            if 0x7b0 <= disp < 0x27b0 and (disp - 0x7b0) % 0x10 == 0:
                op = (disp - 0x7b0) // 0x10
                print('=== call [reg+0x%x] (op 0x%03x) @ 0x%08x ===' % (disp, op, va))
                o2 = max(0, i - 0x18)
                va0 = base + s.VirtualAddress + o2
                for ins in md.disasm(data[raw + o2:raw + i + 0x10], va0):
                    mark = ' <<<' if ins.address == va else ''
                    print('  0x%08x  %-7s %s%s' % (ins.address, ins.mnemonic, ins.op_str, mark))
                print()
        i += 1
