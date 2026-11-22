# -*- coding: utf-8 -*-
import io
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
t = open(r'D:\Angels-Online-Preservation\server\localizacion.py', encoding='utf-8').read()
i = t.find('def traducir')
print(t[i:i + 900] if i >= 0 else 'no traducir; buscando mensajes_zh_cn')
if i < 0:
    j = t.find('mensajes_zh_cn')
    print(t[max(0, j - 400):j + 400])
