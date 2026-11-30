# -*- coding: utf-8 -*-
"""git grep sobre el arbol LIMPIO de upstream/main buscando alquiler de cofres."""
import io
import subprocess
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
GIT = r'C:\Program Files\WindowsApps\OpenAI.CodexPrimaryRuntime.v26-1119-907-0_26.1119.907.0_x64__3k8sg7r9htsxt\dependencies\native\git\cmd\git.exe'
REPO = r'D:\Angels-Online-Preservation'

BUSQUEDAS = [
    ('API Lua / rent', ['-i', '-E', r'isbankrent|sendrentbank|hasbankkey|getbankbagmsg|rentbank|rent_bank']),
    ('espanol', ['-i', '-E', r'alquil|cofre|llave del banco|casilla alquilada']),
    ('chino', ['-E', r'承租|保险箱|银行保险箱']),
    ('ids llaves', ['-n', '-E', r'\b(79742|79743|79744|2734|35771)\b']),
    ('0x17 en app.py', ['-n', '-E', r'0x17\b', 'server/app.py']),
    ('banco_alquiler', ['-n', '-E', r'banco_alquiler']),
]

for titulo, args in BUSQUEDAS:
    cmd = [GIT, 'grep', '-I'] + args + ['upstream/main', '--', 'server/', 'tools/', 'docs/']
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=REPO,
                       encoding='utf-8', errors='replace')
    print('### %s (exit %d)' % (titulo, r.returncode))
    salida = r.stdout.strip()
    if salida:
        for l in salida.splitlines()[:40]:
            print('  ' + l[:160])
        if len(salida.splitlines()) > 40:
            print('  ... total %d lineas' % len(salida.splitlines()))
    else:
        print('  (sin resultados)')
    if r.stderr.strip():
        print('  stderr:', r.stderr.strip()[:300])
    print()
