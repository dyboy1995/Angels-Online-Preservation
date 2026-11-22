# -*- coding: utf-8 -*-
"""Hexdump de regiones del cliente para localizar el registro del handler 0x5f7810."""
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
    print('=== VA 0x%08x .. 0x%08x (file 0x%08x..0x%08x) ===' % (va_lo, va_hi, o1, o2))
    for i in range(o1, o2, 16):
        va_i = va_lo + (i - o1)
        chunk = data[i:i + 16]
        print('0x%08x  %s' % (va_i, ' '.join('%02x' % b for b in chunk)))


if __name__ == '__main__':
    dumpva(0x5e38a0, 0x5e3a00)
