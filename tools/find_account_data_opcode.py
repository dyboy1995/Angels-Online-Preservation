# -*- coding: utf-8 -*-
"""Localiza la tabla de handlers S2C del cliente y el opcode del parser de
datos de cuenta (0x5f7810).

Estrategia:
1. Volcar el inicio de FUN_005e2b70 para ver como se inicializa [EBP-0xcb4]
   (la base de la tabla).
2. Escanear toda FUN_005e2b70 buscando el patron de registro
   `MOV ECX,[EBP-0xcb4]; ADD ECX,off; MOV EDX,[EBP-x]; MOV [ECX],EDX`
   para reconstruir (offset_tabla -> handler).
3. Con un handler conocido (por ejemplo el del 0x001D o el 0x0004) calibrar
   indice -> opcode.
"""
import struct

EXE = r'D:\Angels-Online-Preservation\scratch\angel-cn-unpacked.exe'

data = open(EXE, 'rb').read()
pe = struct.unpack_from('<I', data, 0x3c)[0]
nsec = struct.unpack_from('<H', data, pe + 6)[0]
opt = struct.unpack_from('<H', data, pe + 20)[0]
base = struct.unpack_from('<I', data, pe + 24 + 28)[0]
secs = []
off = pe + 24 + opt
for i in range(nsec):
    name = data[off:off + 8].rstrip(b'\0').decode('ascii', 'replace')
    vsize, va, rsize, raw = struct.unpack_from('<IIII', data, off + 8)
    secs.append((name, va, vsize, raw, rsize))
    off += 40


def va2off(va):
    rva = va - base
    for name, sec_va, vsize, raw, rsize in secs:
        if sec_va <= rva < sec_va + max(vsize, rsize):
            return raw + (rva - sec_va)
    return None


def dumpva(va_lo, va_hi):
    o1 = va2off(va_lo)
    o2 = va2off(va_hi)
    out = []
    for i in range(o1, o2, 16):
        va_i = va_lo + (i - o1)
        chunk = data[i:i + 16]
        out.append('0x%08x  %s' % (va_i, ' '.join('%02x' % b for b in chunk)))
    return '\n'.join(out)


FUN_START = 0x5e2b70
FUN_END = 0x5e6fdb

print(dumpva(FUN_START, FUN_START + 0x200))
print()
# Buscar todos los registros de tabla: c7 85 <off4> <val4> seguido cerca de
# 8b 8d 4c f3 ff ff 81 c1 <off> 00 00 ... 89 11
o0 = va2off(FUN_START)
o1 = va2off(FUN_END)
body = data[o0:o1]
import re
# stores: c7 85 disp32 imm32  (MOV dword [EBP+disp], imm)
pat_store = re.compile(rb'\xc7\x85(....)(....)', re.S)
stores = {}
for m in pat_store.finditer(body):
    disp = struct.unpack_from('<i', m.group(1))[0]
    imm = struct.unpack_from('<I', m.group(2))[0]
    stores[m.start() + o0] = (disp, imm)
# table-adds: 81 c1 imm32 (ADD ECX, imm) tras 8b 8d 4c f3 ff ff
pat_add = re.compile(rb'\x8b\x8d\x4c\xf3\xff\xff\x81\xc1(....)', re.S)
adds = []
for m in pat_add.finditer(body):
    imm = struct.unpack_from('<I', m.group(1))[0]
    adds.append((m.start() + o0, imm))
print('total stores:', len(stores), ' total table-adds:', len(adds))
if adds:
    print('primeros adds:', ['0x%x@0x%x' % (imm, va) for va, imm in adds[:12]])
# Para cada add, buscar el store con disp = imm_siguiente_espacio y el store
# de EDX (8b 95 disp) inmediatamente antes del 89 11.
pat_full = re.compile(rb'\x8b\x8d\x4c\xf3\xff\xff\x81\xc1(....)\x8b\x95(....)\x89\x11', re.S)
entries = {}
for m in pat_full.finditer(body):
    toff = struct.unpack_from('<I', m.group(1))[0]
    sdisp = struct.unpack_from('<i', m.group(2))[0]
    # el valor de [EBP+sdisp] se asigno en el c7 85 sdisp <imm> mas cercano antes
    va_here = m.start() + o0
    best = None
    for va, (disp, imm) in stores.items():
        if disp == sdisp and va < va_here and (best is None or va > best[0]):
            best = (va, imm)
    if best:
        entries[toff] = best[1]
print('entradas reconstruidas:', len(entries))
for toff in sorted(entries):
    print('  tabla+0x%04x (idx %3d / 0x%02x) -> handler 0x%x' % (toff, toff >> 4, toff >> 4, entries[toff]))
