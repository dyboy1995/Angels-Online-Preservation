# -*- coding: utf-8 -*-
import io
import json
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
W = r'D:\Angels-Online-Preservation-banco-alquiler'
o = json.load(open(W + r'\server\plantillas\opcodes_cliente.json', encoding='utf-8'))
print(json.dumps(o.get('opcodes', {}).get('0x002F'), ensure_ascii=False, indent=1)[:1600])
