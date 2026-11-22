# -*- coding: utf-8 -*-
"""Cataloga los constructores de paquetes C2S: llamadores de FUN_004C0FD0.
Para cada uno extrae el size del push y el opcode (inmediato a un registro
poco despues de la llamada)."""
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

sends = []
for s in pe.sections:
    if b'.text' not in s.Name:
        continue
    raw = s.PointerToRawData
    vsize = min(s.SizeOfRawData, s.Misc_VirtualSize)
    body = data[raw:raw + vsize]
    for i in range(len(body) - 5):
        if body[i] == 0xe8:
            rel = struct.unpack_from('<i', body, i + 1)[0]
            va = base + s.VirtualAddress + i
            if va + 5 + rel == ALLOC:
                sends.append(va)

print('llamadas a alloc de paquetes:', len(sends))
out = []
for va in sends:
    o = va2off(va) - 0x30
    if o < 0:
        continue
    ins_list = list(md.disasm(data[o:o + 0x60], base + va2off(va) - 0x30 + 0))
    size = op = None
    for k, ins in enumerate(ins_list):
        if ins.address == va:
            # buscar push <imm> antes y opcode despues
            for j in range(k - 1, max(-1, k - 6), -1):
                if ins_list[j].mnemonic == 'push' and ins_list[j].op_str.startswith('0x'):
                    size = int(ins_list[j].op_str, 16)
                    break
            for j in range(k + 1, min(len(ins_list), k + 8)):
                if ins_list[j].mnemonic in ('mov', 'mov ecx', 'mov eax', 'mov edx') and \
                        ', 0x' in ins_list[j].op_str:
                    val = ins_list[j].op_str.split(', 0x')[1]
                    try:
                        v = int(val, 16)
                    except ValueError:
                        continue
                    if 0 <= v <= 0xffff and ins_list[j].op_str.split(',')[0] in ('ecx', 'eax', 'edx', 'ebx', 'esi', 'edi'):
                        op = v
                        break
            break
    out.append((va, size, op))

for va, size, op in sorted(out, key=lambda x: (x[2] if x[2] is not None else -1)):
    print('0x%08x  size=%-4s opcode=%s' % (va, hex(size) if size is not None else '?', hex(op) if op is not None else '?'))
