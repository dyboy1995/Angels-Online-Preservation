# -*- coding: utf-8 -*-
import io
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
t = open(r'D:\Angels-Online-Preservation\server\localizacion.py', encoding='utf-8').read()
i = t.find('def texto')
print(t[i:i + 1400] if i >= 0 else t[:1400])
