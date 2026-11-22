# -*- coding: utf-8 -*-
import glob
import io
import os
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
hits = []
for f in glob.glob(r'D:\Angels-Online-Preservation\tools\test_*.py'):
    t = open(f, encoding='utf-8', errors='replace').read()
    if any(k in t for k in ['0x2F', '0x002F', '_paquete_banco', 'almacen(', '0x004E',
                            'banco', 'shadowblade', 'rama']):
        hits.append(os.path.basename(f))
print('\n'.join(hits))
