# -*- coding: utf-8 -*-
"""Para cada llamada a FUN_004C0FD0, desensambla 40 bytes despues y busca la
escritura del opcode (cualquier codificacion). Imprime size+opcode."""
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
ALLOC = 0x4c0fd0


def va2off(va):
    rva = va - base
    for s in pe.sections:
        if s.VirtualAddress <= rva < s.VirtualAddress + max(s.Misc_VirtualSize, s.SizeOfRawData):
            return s.PointerToRawData + (rva - s.VirtualAddress)
    return None


calls = []
for s in pe.sections:
    if b'.text' not in s.Name:
        continue
    raw = s.PointerToRawData
    vsize = min(s.SizeOfRawData, s.Misc_VirtualSize)
    body = data[raw:raw + vsize]
    for i in range(len(body) - 5):
        if body[i] == 0xe8 and struct.unpack_from('<i', body, i + 1)[0] + base + s.VirtualAddress + i + 5 == ALLOC:
            calls.append(base + s.VirtualAddress + i)

res = []
for va in calls:
    o = va2off(va)
    window = list(md.disasm(data[o:o + 0x50], va))
    size = None
    op = None
    for k, ins in enumerate(window):
        if ins.address == va:
            # el push del size suele preceder en <=6 instrucciones
            for j in range(k - 1, max(-1, k - 7), -1):
                m = window[j]
                if m.mnemonic == 'push' and m.op_str.startswith('0x'):
                    size = int(m.op_str, 16)
                    break
            # opcode: cualquier inmediato 0x0001..0xffff escrito a [mem] word
            for j in range(k + 1, min(len(window), k + 12)):
                m = window[j]
                if m.mnemonic == 'mov' and m.op_str.startswith('e') and ', 0x' in m.op_str:
                    v = m.op_str.split(', 0x')[1].split()[0]
                    try:
                        iv = int(v, 16)
                    except ValueError:
                        continue
                    if 1 <= iv <= 0xffff:
                        op = iv
                        break
            break
    res.append((va, size, op))

for va, size, op in res:
    print('0x%08x size=%-5s opcode=%s' % (va, hex(size) if size is not None else '?', hex(op) if op is not None else '?'))
