"""Extrae las entidades NPC_SPAWN (0x0008) de una captura del servidor oficial CN.

El _orden.jsonl del proxy solo anota frames SIN comprimir, y la tanda de spawns
de la entrada al mapa suele viajar comprimida (igual que el catalogo 0x005F del
mall). Por eso esta script prefiere el s2c.bin crudo con su clave de sesion:
relee los frames, descomprime los LZO y parte cada frame en sub-mensajes, con
el mismo camino que tools/extraer_mall_cn.py. Si no hay .bin/clave cae al
_orden.jsonl (solo frames sueltos sin comprimir).

Decodifica el 0x0008 con el mismo mapa de campos que usa server/login.py::
_npc_spawn y deja la tabla limpia en work/npcs_cn_<marca>.json para compararla
con lo que manda el servidor local.

Cuerpo del 0x0008 (sin el u16 del opcode; 63 bytes en las capturas oficiales):
    [0]  u32 entity_id
    [4]  u32 visible (1 = el nombre flota sobre la entidad)
    [8]  u32 tile_x
    [12] u32 tile_y
    [16] 17 bytes nombre (GBK, terminado en \\0)
    [33] u8  direccion (0..7; los hex capturados traen valores de angulo aqui)
    [34] u32 sprite (el dibujo; 40002 = angel generico, etc.)
    [40] u32 klass (200 NPC, 1 monstruo, 199 otro)
    [45] u16 npc_type (el prototipo de npc.xml)
    [47] 16 bytes restantes (van intactos)

Tambien se anotan los 0x0016 (rotar: [u32 entity][u8 angulo]) porque el oficial
corrige la orientacion aparte del spawn; la ultima rotacion gana.

Uso:
    python tools/extraer_npcs_cn.py               # todas las sesiones de mundo
    python tools/extraer_npcs_cn.py --solo mundo_212414_498628
    python tools/extraer_npcs_cn.py --archivo logs/proxy/mundo_212414_498628_orden.jsonl
"""
import argparse
import datetime
import json
import pathlib
import struct
import sys

RAIZ = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / 'proto'))
from framing import decode_header, iter_frames, submessages  # noqa: E402
from handshake import XorStatic  # noqa: E402
from lzo import descomprimir  # noqa: E402

LOGS_PROXY = RAIZ / 'logs' / 'proxy'
WORK = RAIZ / 'work'

NPC_SPAWN = 0x0008
ROTAR = 0x0016
CAMBIO_MAPA = 0x000C


def _nombre(crudo):
    try:
        return crudo.split(b'\x00')[0].decode('gbk', 'replace')
    except Exception:
        return ''


def _decodificar_spawn(b):
    if len(b) < 47:
        return None
    ent, visible, x, y = struct.unpack_from('<IIII', b, 0)
    sprite = struct.unpack_from('<I', b, 34)[0]
    klass = struct.unpack_from('<I', b, 40)[0] if len(b) >= 44 else None
    npc_type = struct.unpack_from('<H', b, 45)[0]
    return {
        'entity_id': ent,
        'visible': visible,
        'tile': [x, y],
        'nombre': _nombre(b[16:33]),
        'dir': b[33],
        'sprite': sprite,
        'klass': klass,
        'npc_type': npc_type,
        'extra': b[47:].hex(),
    }


def _descomprimir_seguro(plano):
    """Prueba las variantes razonables del stream LZO y devuelve lo que valide
    submessages. Devuelve (payload, variante) o (None, motivo)."""
    variantes = (
        ('directo', plano),
        ('sin u32 inicial', plano[4:] if len(plano) > 4 else plano),
    )
    for nombre, fuente in variantes:
        try:
            salida = descomprimir(fuente)
        except Exception:
            continue
        subs, usado = submessages(salida)
        if subs and usado == len(salida):
            return salida, nombre
        if subs:
            return salida, nombre + ' (usado %d de %d)' % (usado, len(salida))
    return None, 'ninguna variante valido submessages'


def extraer_de_bin(base):
    """base: ruta del *_s2c.bin. Devuelve (lista (op, cuerpo), contados)."""
    clave_txt = base.with_name(base.name.replace('_s2c.bin', '_clave.txt'))
    if not clave_txt.is_file():
        return None, None
    cr = XorStatic(bytes.fromhex(clave_txt.read_text().strip()))
    contados = {'frames': 0, 'compressed': 0, 'spawn': 0, 'rotar': 0,
                'cambio_mapa': 0, 'sin_descomprimir': 0}
    paquetes = []
    for h, cuerpo_crudo, off in iter_frames(base.read_bytes()):
        if h['seq'] == 0xFFFF:
            continue
        contados['frames'] += 1
        if h['encrypted']:
            plano = cr.decrypt(cuerpo_crudo)[:h['length']]
        else:
            plano = cuerpo_crudo[:h['length']]
        if h['compressed']:
            contados['compressed'] += 1
            salida, _como = _descomprimir_seguro(plano)
            if salida is None:
                contados['sin_descomprimir'] += 1
                continue
            plano = salida
        try:
            subs, _usado = submessages(plano)
        except Exception:
            continue
        for op, cuerpo in subs:
            if op == NPC_SPAWN:
                contados['spawn'] += 1
            elif op == ROTAR:
                contados['rotar'] += 1
            elif op == CAMBIO_MAPA:
                contados['cambio_mapa'] += 1
            paquetes.append((op, cuerpo))
    return paquetes, contados


def extraer_de_orden(ruta):
    contados = {'frames': None, 'compressed': None, 'spawn': 0, 'rotar': 0,
                'cambio_mapa': 0, 'sin_descomprimir': 0, 'lineas': 0}
    paquetes = []
    with open(ruta, encoding='utf-8') as fh:
        for linea in fh:
            try:
                reg = json.loads(linea)
            except ValueError:
                continue
            if reg.get('opcode', -1) < 0 or reg.get('dir') != 's2c':
                continue
            contados['lineas'] += 1
            op = reg['opcode']
            cuerpo = bytes.fromhex(reg.get('hex', ''))
            if op == NPC_SPAWN:
                contados['spawn'] += 1
            elif op == ROTAR:
                contados['rotar'] += 1
            elif op == CAMBIO_MAPA:
                contados['cambio_mapa'] += 1
            paquetes.append((op, cuerpo))
    return paquetes, contados


def tabla(paquetes):
    """Entidades unicas por entity_id (la ultima aparicion gana) + rotaciones."""
    entidades, rotaciones = {}, {}
    for op, b in paquetes:
        if op == NPC_SPAWN:
            fila = _decodificar_spawn(b)
            if fila:
                entidades[fila['entity_id']] = fila
        elif op == ROTAR and len(b) >= 5:
            ent, angulo = struct.unpack_from('<IB', b, 0)
            rotaciones[ent] = angulo
    for ent, angulo in rotaciones.items():
        if ent in entidades:
            entidades[ent]['dir'] = angulo
            entidades[ent]['dir_de_rotar'] = True
    return entidades


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--archivo', help='un _orden.jsonl concreto (sin .bin)')
    ap.add_argument('--solo', help='prefijo de sesion, p.ej. mundo_212414_498628')
    ap.add_argument('--todas', action='store_true', default=True,
                    help='(por defecto) procesar todas las sesiones de mundo')
    ap.add_argument('--clase', type=int, default=None,
                    help='filtrar por klass (200 NPC, 1 monstruo)')
    ap.add_argument('--nombre', default=None,
                    help='solo entidades cuyo nombre contenga este texto')
    a = ap.parse_args()

    if a.archivo:
        pares = [(pathlib.Path(a.archivo), None)]
    else:
        if not LOGS_PROXY.is_dir():
            raise SystemExit('no existe %s; corre la captura primero' % LOGS_PROXY)
        bins = sorted(LOGS_PROXY.glob('mundo_*_s2c.bin'))
        if a.solo:
            bins = [b for b in bins if b.name.startswith(a.solo)]
        if bins:
            pares = [(b, b.with_name(b.name.replace('_s2c.bin', '_orden.jsonl')))
                     for b in bins]
        else:
            pares = [(p, None) for p in sorted(LOGS_PROXY.glob('mundo_*_orden.jsonl'))]
    if not pares:
        raise SystemExit('no hay capturas de mundo en %s' % LOGS_PROXY)

    marca = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
    reporte = []
    algo_visto = False
    for base, orden in pares:
        paquetes, contados = extraer_de_bin(base)
        fuente = base.name
        if paquetes is None:
            ruta_orden = orden or (base.with_name(base.name.replace('_s2c.bin',
                                                                 '_orden.jsonl')))
            if not ruta_orden.is_file():
                print('== %s == (sin clave ni orden.jsonl; se salta)' % base.name)
                continue
            paquetes, contados = extraer_de_orden(ruta_orden)
            fuente = ruta_orden.name
        entidades = tabla(paquetes)
        filas = sorted(entidades.values(), key=lambda e: (e['tile'][1], e['tile'][0]))
        if a.clase is not None:
            filas = [f for f in filas if f['klass'] == a.clase]
        if a.nombre:
            filas = [f for f in filas if a.nombre in f['nombre']]
        algo_visto = algo_visto or bool(filas)
        print('=' * 86)
        print('%s: %d spawns (%d entidades unicas)' % (fuente, contados['spawn'],
                                                       len(entidades)))
        if contados.get('frames') is not None:
            print('frames: %d (comprimidos %d, sin descomprimir %d); '
                  '0x0016: %d; cambios de mapa: %d' %
                  (contados['frames'], contados['compressed'],
                   contados['sin_descomprimir'], contados['rotar'],
                   contados['cambio_mapa']))
        print('%-10s %-7s %-17s %-4s %-8s %-5s %-9s %s' %
              ('entity', 'type', 'nombre', 'dir', 'sprite', 'klass', 'x,y', 'extra'))
        for f in filas:
            print('%-10d %-7d %-17s %-4d %-8d %-5s %-9s %s' % (
                f['entity_id'], f['npc_type'], f['nombre'], f['dir'],
                f['sprite'], f['klass'], '%d,%d' % tuple(f['tile']), f['extra']))
        reporte.append({'captura': fuente, 'contados': contados,
                        'entidades': filas})

    if not algo_visto:
        print('')
        print('ATENCION: ningun 0x0008 en las capturas revisadas.')
        return 1

    WORK.mkdir(parents=True, exist_ok=True)
    salida = WORK / ('npcs_cn_%s.json' % marca)
    salida.write_text(json.dumps(reporte, ensure_ascii=False, indent=1),
                      encoding='utf-8')
    print('')
    print('tabla guardada en %s' % salida)
    return 0


if __name__ == '__main__':
    sys.exit(main())
