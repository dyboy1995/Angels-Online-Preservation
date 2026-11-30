"""Migra el update29 oficial del 26/11/2026 al cliente local.

La instalacion conserva el angel.dat actual. Solo sustituye update29.pak,
su .bak oficial, las tablas extraidas y las filas nuevas de content.db.

    python -I tools/migrar_update29_oficial.py
    python -I tools/migrar_update29_oficial.py --aplicar

Sin --aplicar construye y verifica un pak fusionado en work/update29_oficial/.
Con --aplicar crea un respaldo fechado, instala el pak, actualiza
extracted_paks/update29 y sincroniza content.db. Las filas ausentes se
insertan; las filas de IDs que aparecen por primera vez en este update se
alinean con el cliente, y los IDs antiguos conservan sus valores locales.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import pathlib
import shutil
import sqlite3
import sys
import xml.etree.ElementTree as ET


RAIZ = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / 'server'))
sys.path.insert(0, str(RAIZ / 'tools'))

os.environ.setdefault('AO_LOCALE', 'zh_CN')
os.environ.setdefault('AO_CLIENT_PROTOCOL', 'cn-8.6.5.7')

import cliente_local as cl
import extract_content
import pak_tool


HASH_OFICIAL = '0d952e0b5794d8f62caa224068d28792f4b5c2ad4171dc73a05441929ddccb9e'
ENTRADAS_OFICIAL = 2187
FILAS_ITEM9_OFICIAL = 4547
FILAS_ITEM9_FINAL = 4548
ITEM_MEDALLA = 89992
ITEM_NUEVO_MIN = 82270
ITEM_NUEVO_MAX = 87668

TABLAS_DB = (
    ('item', 'item.xml'),
    ('item2', 'item2.xml'),
    ('item3', 'item3.xml'),
    ('item4', 'item4.xml'),
    ('item5', 'item5.xml'),
    ('item6', 'item6.xml'),
    ('item7', 'item7.xml'),
    ('item8', 'item8.xml'),
    ('item9', 'item9.xml'),
    ('magic', 'magic.xml'),
    ('drop_table', 'drop.xml'),
)

ORIGEN = pathlib.Path(r'D:\天使之恋OL\update29.pak')
CLIENTE = pathlib.Path(r'D:\天使之恋Online')
EXTRAIDO = RAIZ / 'extracted_paks' / 'update29'
DB = RAIZ / 'corpus' / 'content.db'
CLIENT_TABLES = RAIZ / 'server' / 'plantillas' / 'client_tables.json'


def sha256(ruta: pathlib.Path) -> str:
    h = hashlib.sha256()
    with ruta.open('rb') as f:
        for bloque in iter(lambda: f.read(1024 * 1024), b''):
            h.update(bloque)
    return h.hexdigest()


def leer_entradas(pak: pathlib.Path) -> tuple[bytes, list[dict]]:
    data = pak.read_bytes()
    entradas, _ = pak_tool.leer_indice(data)
    return data, entradas


def mapa_entradas(entradas: list[dict]) -> dict[str, dict]:
    return {
        entrada['nombre'].replace('/', '\\').lower(): entrada
        for entrada in entradas
    }


def leer_entrada(data: bytes, entradas: dict[str, dict], ruta: str) -> tuple[str, bytes]:
    clave = ruta.replace('/', '\\').lower()
    if clave not in entradas:
        raise KeyError('falta %s en el pak' % ruta)
    entrada = entradas[clave]
    return entrada['nombre'], pak_tool.leer_entrada(data, entrada)


def ids_xml(raw: bytes) -> set[str]:
    raiz = ET.fromstring(raw)
    return {
        str(int(valor))
        for el in raiz
        if (valor := (el.get('編號') or el.get('编号') or '').strip()).isdigit()
    }


def ids_de_paquete(pak: pathlib.Path) -> dict[str, set[str]]:
    data, entradas = leer_entradas(pak)
    indice = mapa_entradas(entradas)
    resultado = {}
    for tabla, archivo in TABLAS_DB:
        _, raw = leer_entrada(data, indice, r'SETTING\GB\%s' % archivo)
        ids = ids_xml(raw)
        if not ids:
            raise SystemExit('%s no tiene IDs en %s' % (tabla, pak))
        resultado[tabla] = ids
    return resultado


def verificar_origen(pak: pathlib.Path) -> dict:
    if not pak.is_file():
        raise SystemExit('no existe el pak oficial: %s' % pak)
    digest = sha256(pak)
    if digest.lower() != HASH_OFICIAL:
        raise SystemExit(
            'el update29 oficial cambio de nuevo: %s (esperado %s)'
            % (digest, HASH_OFICIAL))
    data, entradas = leer_entradas(pak)
    if len(entradas) != ENTRADAS_OFICIAL:
        raise SystemExit('entradas oficiales %d != %d' % (len(entradas), ENTRADAS_OFICIAL))
    indice = mapa_entradas(entradas)
    _, item9 = leer_entrada(data, indice, r'SETTING\GB\ITEM9.XML')
    raiz = ET.fromstring(item9)
    filas = [
        el for el in raiz
        if (el.get('編號') or el.get('编号') or '').strip().isdigit()
    ]
    if len(filas) != FILAS_ITEM9_OFICIAL:
        raise SystemExit('item9 oficial %d filas != %d' % (len(filas), FILAS_ITEM9_OFICIAL))
    ids = {int(el.get('編號') or el.get('编号')) for el in filas}
    if ITEM_NUEVO_MIN not in ids or ITEM_NUEVO_MAX not in ids:
        raise SystemExit('item9 oficial sin los IDs nuevos esperados')
    return {
        'sha256': digest,
        'bytes': pak.stat().st_size,
        'entradas': len(entradas),
        'item9_filas': len(filas),
    }


def crear_paquete(
        origen: pathlib.Path,
        salida: pathlib.Path,
        puerto_http: int,
) -> dict:
    data, entradas = leer_entradas(origen)
    indice = mapa_entradas(entradas)
    reemplazos = {}
    cambios = []

    for numero in range(1, 10):
        nombre = 'ITEM.XML' if numero == 1 else 'ITEM%d.XML' % numero
        ruta_api, original = leer_entrada(data, indice, r'SETTING\GB\%s' % nombre)
        nuevo = cl._parchear_equipo_ligado_vendible_xml_bytes(original)
        if numero == 9:
            nuevo = cl._parchear_item9_xml_bytes(nuevo)
        if nuevo != original:
            reemplazos[ruta_api] = nuevo
            cambios.append(ruta_api)

    ruta_api, original = leer_entrada(data, indice, r'SETTING\BATTLEPASS.XML')
    nuevo = cl._parchear_battlepass_xml_bytes(original)
    if nuevo != original:
        reemplazos[ruta_api] = nuevo
        cambios.append(ruta_api)

    cl._PUERTOS_ELEGIDOS['PUERTO_UPDATE_HTTP'] = int(puerto_http)
    cl._PUERTOS_ELEGIDOS['PUERTO_UPDATE_FTP'] = 2121
    ruta_api, original = leer_entrada(data, indice, r'SETTING\GB\ACTIVITYURL.XML')
    nuevo = cl._parchear_activityurl_xml_bytes(original)
    if nuevo != original:
        reemplazos[ruta_api] = nuevo
        cambios.append(ruta_api)

    if len(cambios) != 11:
        raise SystemExit('se esperaban 11 archivos locales, salieron %d: %s'
                         % (len(cambios), cambios))

    salida.parent.mkdir(parents=True, exist_ok=True)
    for ruta in (salida, salida.with_name(salida.name + '.bak')):
        if ruta.exists():
            ruta.unlink()
    shutil.copy2(origen, salida)
    cl.actualizar_pak_cliente(salida, reemplazos)
    datos, _ = leer_entradas(salida)
    entradas_nuevas, _ = pak_tool.leer_indice(datos)
    if len(entradas_nuevas) != ENTRADAS_OFICIAL:
        raise SystemExit('pak fusionado %d entradas != %d'
                         % (len(entradas_nuevas), ENTRADAS_OFICIAL))
    return {
        'ruta': str(salida),
        'bytes': salida.stat().st_size,
        'sha256': sha256(salida),
        'reemplazos': cambios,
    }


def buscar_texto(data: bytes, entradas: dict[str, dict], ruta: str) -> str:
    _, crudo = leer_entrada(data, entradas, ruta)
    return crudo.decode('utf-8-sig', errors='replace')


def verificar_paquete(pak: pathlib.Path, puerto_http: int) -> dict:
    data, entradas = leer_entradas(pak)
    if len(entradas) != ENTRADAS_OFICIAL:
        raise SystemExit('pak final %d entradas != %d' % (len(entradas), ENTRADAS_OFICIAL))
    for entrada in entradas:
        pak_tool.leer_entrada(data, entrada)
    indice = mapa_entradas(entradas)

    _, item9 = leer_entrada(data, indice, r'SETTING\GB\ITEM9.XML')
    raiz = ET.fromstring(item9)
    filas = [
        el for el in raiz
        if (el.get('編號') or el.get('编号') or '').strip().isdigit()
    ]
    ids = [int(el.get('編號') or el.get('编号')) for el in filas]
    if len(filas) != FILAS_ITEM9_FINAL or len(ids) != len(set(ids)):
        raise SystemExit('item9 final: %d filas, %d IDs unicos'
                         % (len(filas), len(set(ids))))
    faltan = {ITEM_MEDALLA, ITEM_NUEVO_MIN, ITEM_NUEVO_MAX} - set(ids)
    if faltan:
        raise SystemExit('faltan IDs en item9 final: %s' % sorted(faltan))

    texto_bp = buscar_texto(data, indice, r'SETTING\BATTLEPASS.XML')
    raiz_bp = ET.fromstring(texto_bp)
    temporada = str(getattr(__import__('pase'), 'TEMPORADA'))
    fila_bp = next((el for el in raiz_bp if el.get('編號') == temporada), None)
    if fila_bp is None:
        raise SystemExit('battlepass sin la temporada %s' % temporada)
    if (fila_bp.get('開始時間'), fila_bp.get('結束時間')) != (
            '2601010000', '2912312359'):
        raise SystemExit('battlepass con fechas inesperadas: %s' % fila_bp.attrib)

    activity = buscar_texto(data, indice, r'SETTING\GB\ACTIVITYURL.XML')
    esperado = '127.0.0.1:%d/news.htm' % int(puerto_http)
    if activity.count(esperado) != 4:
        raise SystemExit('activityurl no apunta cuatro veces a %s' % esperado)

    return {
        'sha256': sha256(pak),
        'bytes': pak.stat().st_size,
        'entradas': len(entradas),
        'item9_filas': len(filas),
        'item9_ids': len(set(ids)),
        'battlepass_temporada': temporada,
        'activity_url': esperado,
    }


def copiar_respaldo(origen: pathlib.Path, destino: pathlib.Path):
    destino.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(origen, destino)


def crear_respaldo(cliente: pathlib.Path, extraido: pathlib.Path, db: pathlib.Path) -> pathlib.Path:
    marca = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
    base = RAIZ / 'work' / 'backup' / ('update29_oficial_' + marca)
    base.mkdir(parents=True, exist_ok=False)

    destino_cliente = base / 'cliente'
    for nombre in ('update29.pak', 'update29.pak.bak', 'angel.dat', 'reg.ini', 'midage.ini'):
        ruta = cliente / nombre
        if ruta.is_file():
            copiar_respaldo(ruta, destino_cliente / nombre)

    destino_extraido = base / 'extracted_paks' / 'update29'
    if extraido.is_dir():
        shutil.copytree(extraido, destino_extraido)

    destino_db = base / 'corpus'
    for ruta in sorted(db.parent.glob(db.name + '*')):
        if ruta.is_file():
            copiar_respaldo(ruta, destino_db / ruta.name)

    if CLIENT_TABLES.is_file():
        copiar_respaldo(CLIENT_TABLES, base / 'server' / 'plantillas' / CLIENT_TABLES.name)

    (base / 'RESTAURAR.txt').write_text(
        'Cierra el cliente y el servidor antes de restaurar.\r\n'
        '1. Copia cliente/update29.pak y update29.pak.bak a %s\r\n'
        '2. Copia extracted_paks/update29 sobre %s\r\n'
        '3. Copia corpus/content.db* sobre %s\r\n'
        % (cliente, extraido, db.parent),
        encoding='utf-8')
    return base


def reemplazar_archivo(origen: pathlib.Path, destino: pathlib.Path):
    destino.parent.mkdir(parents=True, exist_ok=True)
    temporal = destino.with_name(destino.name + '.nuevo')
    if temporal.exists():
        temporal.unlink()
    shutil.copy2(origen, temporal)
    os.replace(temporal, destino)


def instalar_paquete(cliente: pathlib.Path, fusionado: pathlib.Path, oficial: pathlib.Path):
    reemplazar_archivo(oficial, cliente / 'update29.pak.bak')
    reemplazar_archivo(fusionado, cliente / 'update29.pak')
    if sha256(cliente / 'update29.pak.bak').lower() != HASH_OFICIAL:
        raise SystemExit('.pak.bak instalado no coincide con el oficial')
    if sha256(cliente / 'update29.pak') != sha256(fusionado):
        raise SystemExit('.pak instalado no coincide con el fusionado')


def extraer_datos(pak: pathlib.Path, destino: pathlib.Path) -> int:
    escritos = pak_tool.extraer(pak, destino)
    data, entradas = leer_entradas(pak)
    indice = mapa_entradas(entradas)
    _, esperado = leer_entrada(data, indice, r'SETTING\GB\ITEM9.XML')
    ruta_item9 = destino / 'setting' / 'gb' / 'item9.xml'
    if ruta_item9.read_bytes() != esperado:
        raise SystemExit('item9 extraido no coincide con el pak')
    return escritos


def filas_xml(ruta: pathlib.Path) -> list[dict]:
    _, filas = extract_content.parse_xml(ruta)
    return filas


def esquema_tabla(con: sqlite3.Connection, tabla: str) -> tuple[list[str], dict[str, str], str]:
    columnas = [r[1] for r in con.execute('pragma table_info("%s")' % tabla)]
    if not columnas:
        raise ValueError('no existe la tabla %s' % tabla)
    por_nombre = {c.lower(): c for c in columnas}
    clave = 'id' if 'id' in por_nombre else 'level' if 'level' in por_nombre else None
    if clave is None:
        raise ValueError('%s no tiene id ni level' % tabla)
    return columnas, por_nombre, por_nombre[clave]


def planificar_db(db: pathlib.Path, extraido: pathlib.Path,
                  base_ids: dict[str, set[str]]) -> dict:
    con = sqlite3.connect(str(db), timeout=30)
    resumen = {}
    try:
        for tabla, archivo in TABLAS_DB:
            if not base_ids.get(tabla):
                raise SystemExit('falta la referencia de IDs de %s' % tabla)
            filas = filas_xml(extraido / 'setting' / 'gb' / archivo)
            columnas, por_nombre, clave_real = esquema_tabla(con, tabla)
            xml_ids = {
                str(int(fila['id']))
                for fila in filas
                if str(fila.get('id') or '').strip().isdigit()
            }
            db_ids = {
                str(fila[0])
                for fila in con.execute('select "%s" from "%s"' % (clave_real, tabla))
                if fila[0] is not None
            }
            nuevos = xml_ids - base_ids[tabla]
            conflictos = nuevos & db_ids
            resumen[tabla] = {
                'filas_xml': len(filas),
                'ids_xml': len(xml_ids),
                'ids_nuevos': len(nuevos),
                'insertar': len(xml_ids - db_ids),
                'actualizar_conflictos': len(conflictos),
                'preservar_existentes': len((xml_ids & db_ids) - nuevos),
                'db_sin_xml': len(db_ids - xml_ids),
                'muestra_conflictos': sorted(conflictos, key=int)[:5],
            }
    finally:
        con.close()
    return resumen


def sincronizar_tabla(con: sqlite3.Connection, tabla: str, filas: list[dict],
                      ids_nuevos: set[str], pak: str = 'update29') -> dict:
    columnas, por_nombre, clave_real = esquema_tabla(con, tabla)
    clave = 'id' if 'id' in por_nombre else 'level'
    existentes = {
        str(fila[0])
        for fila in con.execute('select "%s" from "%s"' % (clave_real, tabla))
        if fila[0] is not None
    }
    insertadas = 0
    actualizadas = 0
    preservadas = 0
    faltantes = set()
    for fila in filas:
        ident = fila.get(clave)
        if ident is None or not str(ident).strip().isdigit():
            continue
        ident = str(int(ident))
        datos = {}
        for nombre, valor in fila.items():
            columna = por_nombre.get(nombre.lower())
            if columna:
                datos[columna] = valor
            elif valor not in (None, ''):
                faltantes.add(nombre)
        if ident in existentes and ident not in ids_nuevos:
            preservadas += 1
            continue
        datos[clave_real] = ident
        if '_pak' in por_nombre:
            datos[por_nombre['_pak']] = pak
        if ident not in existentes:
            nombres = list(datos)
            sql = 'INSERT INTO "%s" (%s) VALUES (%s)' % (
                tabla,
                ', '.join('"%s"' % nombre for nombre in nombres),
                ', '.join('?' for _ in nombres),
            )
            con.execute(sql, [datos[nombre] for nombre in nombres])
            existentes.add(ident)
            insertadas += 1
            continue
        valores = {columna: None for columna in columnas}
        valores.update(datos)
        nombres = [columna for columna in columnas
                   if columna.lower() != clave_real.lower()]
        sql = 'UPDATE "%s" SET %s WHERE "%s" = ?' % (
            tabla,
            ', '.join('"%s" = ?' % nombre for nombre in nombres),
            clave_real,
        )
        con.execute(sql, [valores[nombre] for nombre in nombres] + [ident])
        actualizadas += 1
    return {
        'filas_xml': len(filas),
        'insertadas': insertadas,
        'actualizadas': actualizadas,
        'preservadas': preservadas,
        'columnas_desconocidas': sorted(faltantes),
    }


def sincronizar_db(db: pathlib.Path, extraido: pathlib.Path,
                   base_ids: dict[str, set[str]]) -> dict:
    con = sqlite3.connect(str(db), timeout=30)
    resumen = {}
    try:
        con.execute('BEGIN IMMEDIATE')
        for tabla, archivo in TABLAS_DB:
            if not base_ids.get(tabla):
                raise SystemExit('falta la referencia de IDs de %s' % tabla)
            filas = filas_xml(extraido / 'setting' / 'gb' / archivo)
            xml_ids = {
                str(int(fila['id']))
                for fila in filas
                if str(fila.get('id') or '').strip().isdigit()
            }
            ids_nuevos = xml_ids - base_ids[tabla]
            resumen[tabla] = sincronizar_tabla(
                con, tabla, filas, ids_nuevos)
            resumen[tabla]['ids_nuevos'] = len(ids_nuevos)
        con.commit()
        integridad = con.execute('pragma quick_check').fetchone()[0]
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()
    if integridad != 'ok':
        raise SystemExit('content.db quick_check: %s' % integridad)
    resumen['integridad'] = integridad
    return resumen


def ejecutar(args) -> dict:
    origen = pathlib.Path(args.origen)
    cliente = pathlib.Path(args.cliente)
    extraido = pathlib.Path(args.extraido)
    db = pathlib.Path(args.db)
    puerto = int(args.puerto_http)
    if args.base:
        base_pak = pathlib.Path(args.base)
    else:
        base_pak = cliente / 'update29.pak'
        if not base_pak.is_file():
            base_pak = cliente / 'update29.pak.bak'
    if not base_pak.is_file():
        raise SystemExit('no existe el pak base: %s' % base_pak)

    oficial = verificar_origen(origen)
    base = {
        'ruta': str(base_pak),
        'sha256': sha256(base_pak),
        'entradas': len(leer_entradas(base_pak)[1]),
    }
    base_ids = ids_de_paquete(base_pak)
    salida = RAIZ / 'work' / 'update29_oficial' / 'update29.pak'
    fusionado = crear_paquete(origen, salida, puerto)
    final = verificar_paquete(salida, puerto)
    resultado = {
        'oficial': oficial,
        'base': base,
        'fusionado': fusionado,
        'verificacion': final,
        'aplicado': False,
    }
    if not args.aplicar:
        control = RAIZ / 'work' / 'update29_oficial' / 'extract_test'
        resultado['extraidos_control'] = extraer_datos(salida, control)
        resultado['db_plan'] = planificar_db(db, control, base_ids)
        return resultado

    respaldo = crear_respaldo(cliente, extraido, db)
    resultado['respaldo'] = str(respaldo)
    instalar_paquete(cliente, salida, origen)
    resultado['extraidos'] = extraer_datos(salida, extraido)
    resultado['db_plan'] = planificar_db(db, extraido, base_ids)
    resultado['db'] = sincronizar_db(db, extraido, base_ids)
    resultado['aplicado'] = True
    (respaldo / 'resultado.json').write_text(
        json.dumps(resultado, ensure_ascii=False, indent=1),
        encoding='utf-8')
    return resultado


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--origen', default=str(ORIGEN))
    parser.add_argument('--cliente', default=str(CLIENTE))
    parser.add_argument('--extraido', default=str(EXTRAIDO))
    parser.add_argument('--db', default=str(DB))
    parser.add_argument('--base', default=None,
                        help='pak actual de referencia para detectar IDs nuevos')
    parser.add_argument('--puerto-http', type=int, default=8280)
    parser.add_argument('--aplicar', action='store_true')
    args = parser.parse_args(argv)
    resultado = ejecutar(args)
    print(json.dumps(resultado, ensure_ascii=False, indent=1))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
