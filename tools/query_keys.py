# -*- coding: utf-8 -*-
"""Busca llaves de banco (item ids concretos y por nombre) en corpus/content.db."""
import io
import sys
import sqlite3

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

db = sqlite3.connect(r'D:\Angels-Online-Preservation\corpus\content.db')
cur = db.cursor()

IDS = [1999, 2000, 2001, 2734, 35771, 79742, 79744, 19243]
for t in ['item', 'item2', 'item3', 'item4', 'item5', 'item6', 'item7', 'item8', 'item9']:
    cols = [r[1] for r in cur.execute('PRAGMA table_info(%s)' % t)]
    if '持續時間' not in cols or '基本名稱' not in cols:
        continue
    q = 'select id, 基本名稱, 原型名稱, 持續時間, 物品類別 from "%s" where id in (%s)' % (
        t, ','.join(str(i) for i in IDS))
    for row in cur.execute(q):
        print(t, row)

print('--- por nombre (鑰匙/钥匙) ---')
for t in ['item', 'item2', 'item3', 'item4', 'item5', 'item6', 'item7', 'item8', 'item9']:
    cols = [r[1] for r in cur.execute('PRAGMA table_info(%s)' % t)]
    if '基本名稱' not in cols:
        continue
    have = [c for c in ('原型名稱', '持續時間') if c in cols]
    q = ('select id, 基本名稱, %s from "%s" where 基本名稱 like %%鑰匙%% or 基本名稱 like %%钥匙%%'
         % (','.join(have) or "''", t))
    n = 0
    for row in cur.execute(q):
        if n < 40:
            print(t, row)
        n += 1
    print(t, 'total:', n)
