# -*- coding: utf-8 -*-
import io
import sys
import re

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
LOG = r'C:\Users\Dy\AppData\Local\Temp\zcode-bash-EBYvZ9\sess_40d00b8b-112c-4594-93c8-9e670a968122\call_e4b506c647a848299de6f5ae-stdout.log'
t = open(LOG, encoding='utf-8', errors='replace').read()
blocks = t.split('=== ')
calls_mem = re.compile(r'call\s+(dword ptr )?\[')
hits = []
for b in blocks:
    if not b.strip():
        continue
    if calls_mem.search(b):
        hits.append(b)
print('bloques shl/imul con call [mem]:', len(hits))
for b in hits:
    print('=== ' + b[:1200])
    print('---')
