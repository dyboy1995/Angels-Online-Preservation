# -*- coding: utf-8 -*-
import io
import json
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
W = r'D:\Angels-Online-Preservation-banco-alquiler'
t = json.load(open(W + r'\server\plantillas\nativas_lua.json', encoding='utf-8'))
for k in ('sendrentbank', 'isbankrent', 'hasbankkey', 'getbankbagmsg'):
    print(k, '->', json.dumps(t.get(k), ensure_ascii=False)[:420])
print()
o = json.load(open(W + r'\server\plantillas\opcodes_cliente.json', encoding='utf-8'))


def find(obj, needle, ruta=''):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if needle in str(k):
                print('CLAVE', ruta + '/' + str(k), '->', json.dumps(v, ensure_ascii=False)[:300])
            find(v, needle, ruta + '/' + str(k))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            if needle in str(v):
                print('LISTA', ruta + '[' + str(i) + ']', '->', str(v)[:300])
            find(v, needle, ruta + '[' + str(i) + ']')


find(o, 'sendrentbank')
