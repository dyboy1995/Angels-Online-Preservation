# -*- coding: utf-8 -*-
import sqlite3
import io
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

db = sqlite3.connect(r'D:\Angels-Online-Preservation\corpus\content.db')
cur = db.cursor()
cur.execute("select name, sql from sqlite_master where type='table'")
rows = cur.fetchall()
print('TABLES:', [r[0] for r in rows])
for name, sql in rows:
    print('---', name)
    print((sql or '')[:400])
    try:
        cur.execute('select count(*) from "%s"' % name)
        print('rows:', cur.fetchone()[0])
    except Exception as e:
        print('count err', e)

t = open(r'D:\Angels-Online-Preservation\tools\mall_tw.py', encoding='utf-8', errors='replace').read()
print('=== mall_tw.py head ===')
print(t[:2500])
