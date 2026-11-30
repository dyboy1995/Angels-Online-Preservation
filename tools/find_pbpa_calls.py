# -*- coding: utf-8 -*-
import io
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
t = open(r'D:\Angels-Online-Preservation-banco-alquiler\server\app.py', encoding='utf-8', errors='replace').read()
lines = t.splitlines()
for i, l in enumerate(lines, 1):
    if '_paquete_banco_personal' in l:
        print('%5d: %s' % (i, l.strip()[:110]))
