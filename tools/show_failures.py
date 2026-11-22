# -*- coding: utf-8 -*-
import io
import re
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
t = open(r'C:\Users\Dy\AppData\Local\Temp\zcode-bash-EBYvZ9\sess_40d00b8b-112c-4594-93c8-9e670a968122\call_159af90fe34c40cfad9c43fe-stdout.log',
         encoding='utf-8', errors='replace').read()
for m in re.finditer(r'_{10,}\s+(test_\w+)', t):
    print(m.group(1))
print('---short summary---')
i = t.find('short test summary')
print(t[i:i + 2000] if i >= 0 else '(no summary)')
