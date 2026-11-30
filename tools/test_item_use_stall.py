"""Regression checks for the first-use item stall fixed on 2026-11-30.

The live client waited five seconds on its first potion, then about 420 ms
per later potion. The causes were unindexed content.db lookups, lazy XML
parsing inside every 0x002E probe, and duplicate guardian requests.
"""
import pathlib
import sqlite3
import sys
from types import SimpleNamespace

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'server'))

import app
import house_services
import inventario
import misiones


def test_content_indexes_are_created_once(tmp_path):
    db = tmp_path / 'content.db'
    with sqlite3.connect(db) as con:
        con.execute('CREATE TABLE item (id TEXT, "基本名稱" TEXT)')
        con.execute('CREATE TABLE item2 (id TEXT, "基本名稱" TEXT)')
        con.execute('CREATE TABLE without_id (value TEXT)')
        con.execute('INSERT INTO item VALUES (?, ?)', ('31700', 'Potion'))
        con.execute('INSERT INTO item2 VALUES (?, ?)', ('72059', 'Box'))

    assert inventario.asegurar_indices_content(db) == 2
    assert inventario.asegurar_indices_content(db) == 0

    with sqlite3.connect(db) as con:
        indexes = {
            row[1]
            for table in ('item', 'item2')
            for row in con.execute('PRAGMA index_list("%s")' % table)
        }
        assert {'ix_item_id', 'ix_item2_id'} <= indexes
        plan = ' '.join(str(row) for row in con.execute(
            'EXPLAIN QUERY PLAN SELECT * FROM item WHERE id=?', ('31700',)))
        assert 'ix_item_id' in plan


def test_same_item_use_is_deduplicated_inside_the_window():
    ses = SimpleNamespace()
    assert app._admitir_uso_item(ses, 22, 31700, None, ahora=100.0)
    assert not app._admitir_uso_item(ses, 22, 31700, None, ahora=100.05)
    assert app._admitir_uso_item(ses, 22, 31700, None, ahora=100.16)
    assert app._admitir_uso_item(ses, 23, 31700, None, ahora=100.17)
    assert app._admitir_uso_item(ses, 22, 31701, None, ahora=100.18)
    assert app._admitir_uso_item(ses, 22, 31700, 99, ahora=100.19)


def test_rejected_use_can_be_retried_but_a_spent_item_is_still_deduplicated():
    ses = SimpleNamespace(inventario={22: 31700}, cantidades={22: 2})
    assert app._admitir_uso_item(ses, 22, 31700, None, ahora=200.0)
    assert app._admitir_uso_item(ses, 22, 31700, None, ahora=200.05)
    ses.cantidades[22] = 1
    assert not app._admitir_uso_item(ses, 22, 31700, None, ahora=200.06)


def test_item_english_name_uses_the_cached_ascii_table(monkeypatch):
    item_id = 987654321
    misiones._ITEM_NAMES_EN_CACHE.pop(item_id, None)
    calls = []

    def fake_ascii_names(name):
        calls.append(name)
        return {item_id: 'Cached English Name'} if name == 'item.xml' else {}

    def fail_variants(*args, **kwargs):
        raise AssertionError('xml_row_variants must not run per item')

    monkeypatch.setattr(house_services, 'xml_ascii_names', fake_ascii_names)
    monkeypatch.setattr(house_services, 'xml_row_variants', fail_variants)

    assert misiones.nombre_item_en(item_id) == 'Cached English Name'
    assert calls == ['item.xml']


def test_ascii_name_cache_is_per_table(monkeypatch):
    calls = []

    def fake_rutas(name, include_big5=False):
        calls.append((name, include_big5))
        return []

    monkeypatch.setattr(house_services, 'rutas_tabla', fake_rutas)
    house_services._xml_ascii_names.cache_clear()
    assert house_services._xml_ascii_names('probe.xml', 'gb') == {}
    assert house_services._xml_ascii_names('probe.xml', 'gb') == {}
    assert calls == [('probe.xml', True)]
