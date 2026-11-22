# -*- coding: utf-8 -*-
import io
import os
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
p = r'D:\Angels-Online-Preservation\logs\sesiones'
fs = [f for f in os.listdir(p) if f.endswith('_c2s.bin') and os.path.getsize(os.path.join(p, f)) > 50000]
fs.sort(key=lambda f: os.path.getsize(os.path.join(p, f)), reverse=True)
print('grandes c2s:', len(fs))
for f in fs[:15]:
    print(f, os.path.getsize(os.path.join(p, f)))
