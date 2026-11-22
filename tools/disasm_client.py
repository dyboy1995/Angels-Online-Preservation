# -*- coding: utf-8 -*-
"""Desensambla funciones del cliente con capstone + pefile.

Uso:
    python tools/disasm_client.py <VA> [bytes_contexto]
    python tools/disasm_client.py --scan7b0     busca usos del offset 0x7b0
    python tools/disasm_client.py --callers <VA>
"""
import io
import sys
import struct

import capstone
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


def sec_of(va):
    rva = va - base
    for s in pe.sections:
        if s.VirtualAddress <= rva < s.VirtualAddress + max(s.Misc_VirtualSize, s.SizeOfRawData):
            return s
    return None


md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32)
md.detail = False


def disasm(va, n=160, stop_ret=False):
    o = va2off(va)
    if o is None:
        return ['  <va no mapeada>']
    out = []
    count = 0
    for ins in md.disasm(data[o:o + n * 16], va):
        out.append('0x%08x  %-8s %s' % (ins.address, ins.mnemonic, ins.op_str))
        count += 1
        if stop_ret and ins.mnemonic == 'ret':
            break
        if count >= n:
            break
    return out


def callers(target):
    res = []
    tsec = sec_of(target)
    raw_start = tsec.PointerToRawData
    raw_len = min(tsec.SizeOfRawData, tsec.Misc_VirtualSize)
    body = data[raw_start:raw_start + raw_len]
    for i in range(len(body) - 5):
        if body[i] == 0xe8:
            rel = struct.unpack_from('<i', body, i + 1)[0]
            va = base + tsec.VirtualAddress + i
            if va + 5 + rel == target:
                res.append(va)
    return res


def scan_const(const):
    """Busca el entero little-endian const en .text fuera de 0x5e2b70..0x5e7000."""
    hits = []
    pat = struct.pack('<I', const)
    for s in pe.sections:
        if b'.text' not in s.Name:
            continue
        raw_start = s.PointerToRawData
        raw_len = min(s.SizeOfRawData, s.Misc_VirtualSize)
        body = data[raw_start:raw_start + raw_len]
        pos = 0
        while True:
            i = body.find(pat, pos)
            if i < 0:
                break
            va = base + s.VirtualAddress + i
            pos = i + 1
            hits.append(va)
    return hits


if __name__ == '__main__':
    if '--scan7b0' in sys.argv:
        for va in scan_const(0x7b0):
            print('=== uso de 0x7b0 en 0x%08x ===' % va)
            print('\n'.join(disasm(va - 0x10, 14)))
        sys.exit(0)
    if '--callers' in sys.argv:
        va = int(sys.argv[2], 16)
        for c in callers(va):
            print('caller: 0x%08x' % c)
        sys.exit(0)
    va = int(sys.argv[1], 16)
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 120
    print('\n'.join(disasm(va, n)))
