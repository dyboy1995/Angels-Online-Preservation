# -*- coding: utf-8 -*-
import io
import re
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
t = open(r'C:\Users\Dy\AppData\Local\Temp\zcode-bash-EBYvZ9\sess_40d00b8b-112c-4594-93c8-9e670a968122\call_159af90fe34c40cfad9c43fe-stdout.log',
         encoding='utf-8', errors='replace').read()
# por cada bloque de fallo, mostrar la ULTIMA linea de excepcion (la causa raiz)
blocks = re.split(r'_{10,} ', t)
causas = set()
for b in blocks[1:]:
    if 'PermissionError' in b:
        causas.add('PermissionError(WinError 32)')
    else:
        for m in re.finditer(r'^E\s+(.{0,120})$', b, re.M):
            causas.add(m.group(1)[:100])
for c in sorted(causas):
    print(c)
