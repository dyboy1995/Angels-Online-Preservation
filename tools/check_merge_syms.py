# -*- coding: utf-8 -*-
import io
import re
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
t = open(r'D:\Angels-Online-Preservation\server\app.py', encoding='utf-8', errors='replace').read()
lines = t.splitlines()
for sym in ('def _aliua_baja', 'def _grupo_en_sala', 'def _entregar_botin_mision',
            'def _pasos_tras_botin', 'def _repartir_muerte', '_cartas.registrar(',
            '_entregar_botin_mision(', '_aliua_baja('):
    hits = ['%d' % (i + 1) for i, l in enumerate(lines) if sym in l]
    print('%-28s -> %s' % (sym, hits[:12]))
