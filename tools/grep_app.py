# -*- coding: utf-8 -*-
import io
import re
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
t = open(r'D:\Angels-Online-Preservation\server\app.py', encoding='utf-8').read()
for m in re.finditer(r'banco_activo', t):
    ln = t.count(chr(10), 0, m.start()) + 1
    line = t.splitlines()[ln - 1].strip()
    print('%5d: %s' % (ln, line[:135]))
