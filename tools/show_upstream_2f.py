# -*- coding: utf-8 -*-
import io
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
t = open(r'D:\Angels-Online-Preservation\scratch\upstream_app.py', encoding='utf-8', errors='replace').read()
i = t.find('opcode == 0x002F')
print('offset 0x002F:', i)
if i >= 0:
    print(t[i:i + 3400])
