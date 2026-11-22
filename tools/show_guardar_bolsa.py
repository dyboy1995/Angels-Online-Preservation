# -*- coding: utf-8 -*-
import io
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
t = open(r'D:\Angels-Online-Preservation\server\app.py', encoding='utf-8').read()
i = t.find('def _guardar_bolsa')
print(t[i:i + 750] if i >= 0 else 'no encontrada')
