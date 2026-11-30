# -*- coding: utf-8 -*-
"""Muestra las regiones de los ficheros upstream que toca el fix del banco."""
import io
import re
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
W = r'D:\Angels-Online-Preservation-banco-alquiler'


def show(path, pattern, before=2, after=30, limit=1):
    t = open(W + '\\' + path, encoding='utf-8', errors='replace').read()
    ms = list(re.finditer(pattern, t, re.M))
    if not ms:
        print('=== %s :: %r NO ENCONTRADO' % (path, pattern))
        return
    lines = t.splitlines()
    for m in ms[:limit]:
        ln = t.count('\n', 0, m.start())
        print('=== %s :: %r @ linea %d' % (path, pattern, ln + 1))
        print('\n'.join('%5d: %s' % (i + 1, lines[i])
                        for i in range(max(0, ln - before), min(len(lines), ln + after))))
        print()


show('server\\login.py', r'^    banco: dict', 1, 6)
show('server\\cuentas.py', r'banco=\{int\(k\)', 2, 8)
show('server\\cuentas.py', r'^def guardar_banco\(', 0, 8)
show('server\\inventario.py', r'^def almacen\(', 30, 22)
show('server\\app.py', r'^def _paquete_banco_personal\(', 0, 22)
show('server\\app.py', r'if _contenedor in \(14, 16, 17, 23\) and', 0, 6)
show('server\\app.py', r'if _contenedor in \(14, 23\):', 0, 6)
show('server\\app.py', r"any\(m\[:2\] == struct\.pack\('<H', 0x004E\)", 0, 26)
show(r'tools\test_competiciones.py', r"def player\(", 0, 24)
