# -*- coding: utf-8 -*-
"""Escanea las grabaciones de sesion: histograma C2S y busqueda de paquetes
banco (opcode 47 y cuerpos con contenedores 14/16/17/23)."""
import io
import json
import sys
from collections import Counter

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
BASE = r'D:\Angels-Online-Preservation\logs\sesiones'
FILES = [
    BASE + r'\127_0_0_1_16769_20261121_222627_orden.jsonl',
    BASE + r'\127_0_0_1_16769_20261121_001801_orden.jsonl',
]

for path in FILES:
    print('=' * 20, path.split('\\')[-1])
    hist = Counter()
    rent_like = []
    drag_like = []
    with open(path, encoding='utf-8') as fh:
        for line in fh:
            try:
                r = json.loads(line)
            except Exception:
                continue
            if r.get('dir') != 'c2s':
                continue
            op = r.get('opcode')
            hist[op] += 1
            hx = r.get('hex', '')
            body = bytes.fromhex(hx)[2:] if len(hx) >= 4 else b''
            if op == 47:
                rent_like.append((r.get('t'), hx))
            if op in (14, 16, 17, 23) or (len(body) >= 1 and body[0] in (14, 16, 17, 23, 10, 0x34, 20, 21, 22)):
                drag_like.append((r.get('t'), op, hx[:80]))
    print('C2S histograma (top 30):', hist.most_common(30))
    print('opcode 47 (0x2f):', len(rent_like))
    for t, hx in rent_like[:12]:
        print('  t=%.1f %s' % (t, hx))
    print('paquetes con contenedor banco-like:', len(drag_like))
    for t, op, hx in drag_like[:25]:
        print('  t=%.1f op=%s %s' % (t, op, hx))
