# -*- coding: utf-8 -*-
import io
import re
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
t = open(r'D:\Angels-Online-Preservation\server\app.py', encoding='utf-8').read()
for m in re.finditer(r'def .*(consum|gastar|restar).*|_restar_(objeto|item|monton)', t):
    ln = t.count(chr(10), 0, m.start()) + 1
    print('%5d: %s' % (ln, m.group(0).strip()[:120]))
