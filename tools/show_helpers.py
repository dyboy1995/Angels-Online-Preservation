# -*- coding: utf-8 -*-
import io
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
t = open(r'D:\Angels-Online-Preservation\server\app.py', encoding='utf-8').read()
i = t.find('def _tope_bolsa')
print(t[i:i + 420])
print('--- stored en test_competiciones ---')
t2 = open(r'D:\Angels-Online-Preservation\tools\test_competiciones.py', encoding='utf-8').read()
j = t2.find('def stored')
print(t2[j:j + 420] if j >= 0 else 'no stored')
