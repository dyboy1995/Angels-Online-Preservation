# -*- coding: utf-8 -*-
import io
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
LOG = r'C:\Users\Dy\AppData\Local\Temp\zcode-bash-EBYvZ9\sess_40d00b8b-112c-4594-93c8-9e670a968122\call_e4b506c647a848299de6f5ae-stdout.log'
t = open(LOG, encoding='utf-8', errors='replace').read()
blocks = t.split('=== ')
hits = [b for b in blocks if '0x7b0' in b or 'a41c3c' in b or 'a41c38' in b]
print('bloques con 0x7b0/a41c3c/a41c38:', len(hits))
for b in hits[:14]:
    print('=== ' + b[:1100])
    print('---')
