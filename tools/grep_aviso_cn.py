# -*- coding: utf-8 -*-
import io
import re
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
t = open(r'D:\Angels-Online-Preservation\server\app.py', encoding='utf-8').read()
n = 0
for m in re.finditer(r'aviso\(([^)\n]{0,150})', t):
    s = m.group(1)
    if any(ord(c) > 127 for c in s):
        ln = t.count(chr(10), 0, m.start()) + 1
        print('%5d: %s' % (ln, t.splitlines()[ln - 1].strip()[:160]))
        n += 1
        if n > 12:
            break
if n == 0:
    print('no hay avisos con CJK en app.py; mirando mensajes_zh_cn.py')
    t2 = open(r'D:\Angels-Online-Preservation\server\mensajes_zh_cn.py', encoding='utf-8').read()
    print(t2[:1500])
