# -*- coding: utf-8 -*-
import io
import re
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
t = open(r'C:\Users\Dy\AppData\Local\Temp\zcode-bash-EBYvZ9\sess_40d00b8b-112c-4594-93c8-9e670a968122\call_159af90fe34c40cfad9c43fe-stdout.log',
         encoding='utf-8', errors='replace').read()
# primer bloque de fallo completo
i = t.find('_______ TestBancoLiga.test_oro_y_limite')
if i < 0:
    i = t.find('_______ TestBancoLiga')
print(t[i:i + 2600])
