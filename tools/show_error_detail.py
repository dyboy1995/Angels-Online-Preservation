# -*- coding: utf-8 -*-
import io
import re
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
t = open(r'C:\Users\Dy\AppData\Local\Temp\zcode-bash-EBYvZ9\sess_40d00b8b-112c-4594-93c8-9e670a968122\call_159af90fe34c40cfad9c43fe-stdout.log',
         encoding='utf-8', errors='replace').read()
i = t.find('ERROR at teardown of test_el_paquete_es_el_del_almacen')
print(t[i:i + 700])
print('=====')
i2 = t.find('_ test_mover_dentro_del_almacen')
if i2 < 0:
    i2 = t.find('test_mover_dentro_del_almacen_de_la_liga_no_toca_el_banco_personal _')
print(t[i2:i2 + 500] if i2 >= 0 else '(no block)')
