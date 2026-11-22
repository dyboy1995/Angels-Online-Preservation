# -*- coding: utf-8 -*-
"""Vuelca el pseudocodigo de los JSON de REA del banco a un TXT plano."""
import json, glob, os

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(BASE, 'scratch', 'rea-results')
SALIDA = os.path.join(BASE, 'scratch', 'bank-rea-summary.txt')

def dig(o):
    if isinstance(o, dict):
        if 'normalized_result' in o and o.get('operation'):
            yield (o.get('operation'), str(o.get('parameters', {})), o['normalized_result'])
        for v in o.values():
            yield from dig(v)
    elif isinstance(o, list):
        for v in o:
            yield from dig(v)

out = []
for f in sorted(glob.glob(os.path.join(D, 'bank-*.json'))):
    name = os.path.basename(f)
    try:
        data = json.load(open(f, encoding='utf-8'))
    except Exception as e:
        out.append('=== %s: LOAD ERROR %s' % (name, e))
        continue
    seen = set()
    for op, params, res in dig(data):
        key = (name, op, params)
        if key in seen:
            continue
        seen.add(key)
        out.append('=' * 20 + ' %s | op=%s params=%s' % (name, op, params[:120]))
        out.append(str(res)[:3500])

open(SALIDA, 'w', encoding='utf-8').write('\n'.join(out))
print('bytes:', os.path.getsize(SALIDA))
