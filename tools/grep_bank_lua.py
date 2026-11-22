# -*- coding: utf-8 -*-
import io
import re
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
t = open(r'D:\Angels-Online-Preservation\extracted_luas\bank.lua', encoding='utf-8', errors='replace').read()
lines = t.splitlines()
print('TOTAL LINES:', len(lines))
for i, l in enumerate(lines, 1):
    if re.search(r'RENTBANK|sendrentbank|isbankrent|hasbankkey|getbankbagmsg|initbankwnd|MAX_BANKBAG', l):
        print('%5d: %s' % (i, l.rstrip()))
