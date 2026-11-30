# -*- coding: utf-8 -*-
"""Busca en upstream cualquier rastro de alquiler de cofres del banco."""
import io
import os
import re
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
W = r'D:\Angels-Online-Preservation-banco-alquiler'

PATRONES = [
    r'rent', r'Rent', r'RENT',                     # ingles
    r'alquil', r'Alquil',                          # espanol
    r'isbankrent', r'sendrentbank', r'hasbankkey', r'getbankbagmsg', r'RentBank',
    r'bankbag', r'BankBag', r'BANKBAG', r'bank_bag',
    r'\b79742\b', r'\b79743\b', r'\b79744\b', r'\b2734\b', r'\b35771\b',
    r'\b1999\b', r'\b2000\b', r'\b2001\b', r'\b19243\b',
    r'llave', r'Llave', r'钥匙', r'承租', r'保险箱',
    r'0x61d0', r'0x74\+', r'0x186',
]

resultados = {}
for root, dirs, files in os.walk(os.path.join(W, 'server')):
    for f in files:
        if not f.endswith('.py'):
            continue
        p = os.path.join(root, f)
        try:
            t = open(p, encoding='utf-8', errors='replace').read()
        except Exception:
            continue
        for pat in PATRONES:
            for m in re.finditer(pat, t):
                ln = t.count('\n', 0, m.start()) + 1
                linea = t.splitlines()[ln - 1].strip()
                # descartar falsos positivos triviales por palabra corta
                if pat in (r'rent',) and not re.search(r'(?i)rent', linea):
                    continue
                resultados.setdefault((pat, os.path.relpath(p, W)), []).append((ln, linea[:120]))

for (pat, rel), hits in sorted(resultados.items()):
    print('### patron %r en %s' % (pat, rel))
    for ln, linea in hits[:8]:
        print('  %5d: %s' % (ln, linea))
    if len(hits) > 8:
        print('  ... %d hits' % len(hits))
if not resultados:
    print('SIN NINGUN RESULTADO')
