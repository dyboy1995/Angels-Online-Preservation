# -*- coding: utf-8 -*-
import io
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
t = open(r'D:\Angels-Online-Preservation\server\app.py', encoding='utf-8', errors='replace').read()
lines = t.splitlines()
n = 0
for i, l in enumerate(lines, 1):
    if l.startswith('<<<<<<<') or l.startswith('=======') or l.startswith('>>>>>>>'):
        print('%6d: %s' % (i, l[:70]))
        n += 1
print('marcadores:', n)
