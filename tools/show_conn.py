# -*- coding: utf-8 -*-
import io
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
t = open(r'D:\Angels-Online-Preservation\server\cuentas.py', encoding='utf-8').read()
i = t.find('def _get_conn')
print(t[i:i + 800] if i >= 0 else 'no _get_conn')
