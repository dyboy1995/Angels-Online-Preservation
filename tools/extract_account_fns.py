# -*- coding: utf-8 -*-
"""Extrae pseudocodigo de funciones concretas de all-procedures.json."""
import json
import io
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

PATH = r'D:\Angels-Online-Preservation\scratch\rea-results\all-procedures.json'
WANT = ['511a50', '60bdd0', '60c250', '5117f0', '5117a0', '5ceb00',
        '5f86a0', '605480', '605670', '605890', '518ec0', '5e2b70']

raw = json.load(open(PATH, encoding='utf-8'))
inner = []
for item in raw.get('content', []):
    if item.get('type') == 'text':
        try:
            inner.append(json.loads(item['text']))
        except Exception as e:
            print('parse err', e)


def walk(o):
    if isinstance(o, dict):
        if 'normalized_result' in o:
            proc = str(o.get('parameters', {}).get('procedure', ''))
            yield proc, o['normalized_result']
        for v in o.values():
            yield from walk(v)
    elif isinstance(o, list):
        for v in o:
            yield from walk(v)


found = {}
total = 0
for doc in inner:
    for proc, res in walk(doc):
        total += 1
        p = proc.lower().split('x')[-1].lstrip('0')
        if not p:
            p = '0'
        for w in WANT:
            if p == w.lstrip('0'):
                found[w] = (proc, res)
print('procedimientos en el fichero:', total)
for w in WANT:
    if w in found:
        proc, res = found[w]
        print('=' * 30, '0x' + w, '(param %s)' % proc, 'len', len(res))
        print(res[:6000])
    else:
        print('=' * 30, '0x' + w, 'NO ENCONTRADO')
