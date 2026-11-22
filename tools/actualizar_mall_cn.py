"""Reconstruye server/plantillas/item_mall.json desde la captura oficial CN.

Fuente: work/mall_cn_captura.json (producido por tools/extraer_mall_cn.py
desde logs/proxy/mundo_*; captura del 2026-11-22). El servidor oficial
responde al 0x012D con DOS paquetes 0x005F seguidos de 0x0062/0x0061:

    lote 1: flags 0x01 (limpia la tabla)  -> 1052 filas
    lote 2: flags 0x04 (refresca la UI)   ->  182 filas nuevas (ids mas altos)

Este script reemplaza el catalogo entero por esas filas, con limpieza del
campo end (el oficial deja bytes sin inicializar donde no hay fecha; el
cliente solo acepta 10 digitos ASCII, FUN_0061f700 exige strlen==10 y
FUN_00620d30 exige digitos) y conserva la configuracion de servicio
(initial_angel_gold, top_sale, purchases_enabled, historical_rows).

    python tools/actualizar_mall_cn.py             # respalda y reconstruye
    python tools/actualizar_mall_cn.py --solo-informe   # solo el CSV/chequeo
"""
import argparse
import csv
import datetime as dt
import json
import pathlib
import re
import shutil
import sys

RAIZ = pathlib.Path(__file__).resolve().parents[1]
CAPTURA = RAIZ / 'work' / 'mall_cn_captura.json'
MALL = RAIZ / 'server' / 'plantillas' / 'item_mall.json'
RESPALDOS = RAIZ / 'data' / 'backups'
CSV = RAIZ / 'work' / 'mall_cn_captura.csv'
ZH = RAIZ / 'data' / 'localization' / 'zh_CN.json'
FUENTE = ('Captura del servidor oficial CN 2026-11-22 (logs/proxy/mundo_212414_498628, '
          'S2C 0x005F lote 0x01+0x04); ver tools/extraer_mall_cn.py y '
          'tools/actualizar_mall_cn.py')
PROVENIENCIA = 'captura CN 2026-11-22'
FECHA = re.compile(r'^\d{10}$')
CONSERVAR = ('initial_angel_gold', 'top_sale', 'purchases_enabled', 'historical_rows')


def filas_limpias():
    cats = json.loads(CAPTURA.read_text(encoding='utf-8'))
    zh = json.loads(ZH.read_text(encoding='utf-8-sig')).get('item', {})
    salida = []
    for marca, cat in ((1, cats[0]), (2, cats[1])):
        for f in cat['filas']:
            f = dict(f)
            f['batch'] = marca
            f['end'] = f['end'] if FECHA.match(f.get('end') or '') else ''
            f['start'] = ''
            f['price_source'] = PROVENIENCIA
            if not 0 < f['id'] < 40001:
                raise SystemExit('id de producto fuera del rango del cliente: %r' % f)
            if f['quantity'] < 1:
                raise SystemExit('cantidad invalida en id %d' % f['id'])
            salida.append(f)
    ids = [f['id'] for f in salida]
    if len(ids) != len(set(ids)):
        raise SystemExit('ids de producto repetidos en la captura')
    return salida, zh


def exportar_csv(filas, zh):
    with CSV.open('w', newline='', encoding='utf-8-sig') as stream:
        escritor = csv.writer(stream)
        escritor.writerow(['producto', 'item', 'nombre', 'lote', 'categoria', 'cantidad',
                           'precio', 'especial', 'duracion_min', 'fin', 'flags', 'sort'])
        for f in filas:
            escritor.writerow([f['id'], f['item'], zh.get(str(f['item']), '?'),
                               f['batch'], f['category'], f['quantity'], f['price'],
                               f['special_price'], f['duration'], f['end'],
                               '0x%X' % f['flags'], f['sort']])
    print('informe: %s' % CSV)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--solo-informe', action='store_true')
    a = ap.parse_args()
    filas, zh = filas_limpias()
    exportar_csv(filas, zh)

    n1 = sum(1 for f in filas if f['batch'] == 1)
    n2 = len(filas) - n1
    con_fin = sorted({f['end'] for f in filas if f['end']})
    sin_nombre = sorted({f['item'] for f in filas if str(f['item']) not in zh})
    print('filas: %d (lote 0x01=%d, lote 0x04=%d)' % (len(filas), n1, n2))
    print('paquete 1: %d B | paquete 2: %d B' % (7 + 57 * n1, 7 + 57 * n2))
    print('ends validos: %s' % (con_fin or 'ninguno'))
    print('items sin nombre en el cliente: %d %s' % (len(sin_nombre), sin_nombre[:10]))
    cronos = [f for f in filas if f['duration'] and f['flags'] & 8
              and not f['flags'] & (0x20 | 0x200)]
    print('filas de entrega temporizada (flags&8, duracion): %d; primera id=%d item=%d '
          'duracion=%d min' % (len(cronos), cronos[0]['id'], cronos[0]['item'],
                               cronos[0]['duration']) if cronos else '')
    if a.solo_informe:
        return

    respaldo = RESPALDOS / ('item_mall.pre-captura-cn-%s.json'
                            % dt.datetime.now().strftime('%Y%m%d_%H%M%S'))
    RESPALDOS.mkdir(parents=True, exist_ok=True)
    shutil.copy2(MALL, respaldo)
    print('respaldo: %s' % respaldo)

    actual = json.loads(MALL.read_text(encoding='utf-8'))
    nuevo = {clave: actual[clave] for clave in CONSERVAR if clave in actual}
    nuevo['rows'] = filas
    nuevo['source'] = FUENTE
    nuevo.pop('taiwan_source', None)
    MALL.write_text(json.dumps(nuevo, ensure_ascii=False, indent=1), encoding='utf-8')
    print('escrito %s con %d filas' % (MALL, len(filas)))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
