"""Extrae los dialogos de NPC de una captura del oficial CN (proxy).

Lee las DOS direcciones del .bin de una sesion mundo_* (descifra con la clave
de la sesion, descomprime LZO) y reconstruye, por NPC:

  c2s 0x0005 [u32 entidad]            clic del jugador en el NPC
  s2c 0x0012  dialogo                 [u32 mid][u16 val][u8 ?][u8 n][u8 ?]
                                      n x [u32 msg_opcion]  n x [u32 accion]
  c2s 0x000B  respuesta               valor = PRIMERA_OPCION + indice
  s2c 0x0151 [u32 grupo]              abre la ventana de intercambio
  c2s 0x0160 [u32 receta][u32 veces]  canje
  s2c 0x0034 [u16 tienda]             abre tienda
  s2c 0x000D  aviso con texto

Los textos NO se capturan: cada mid se resuelve contra el msg.xml del cliente
CN (update29/gb). El nombre de cada NPC sale de sus propios 0x0008 en la misma
captura, asi que no hay que suponer a que mapa pertenece la sesion.

    python tools/extraer_dialogos_cn.py                 # la sesion mas nueva
    python tools/extraer_dialogos_cn.py --todas         # todas las sesiones
    python tools/extraer_dialogos_cn.py --sesion logs/proxy/mundo_....bin
"""
import argparse
import datetime as dt
import glob
import json
import pathlib
import re
import struct
import sys

RAIZ = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / 'proto'))
sys.path.insert(0, str(RAIZ / 'tools'))
from framing import iter_frames, submessages          # noqa: E402
from handshake import XorStatic, XorEvolving          # noqa: E402
from lzo import descomprimir                          # noqa: E402

GB = RAIZ / 'extracted_paks' / 'update29' / 'setting' / 'gb'
SALIDA_JSON = RAIZ / 'work' / 'dialogos_cn.json'
SALIDA_TXT = RAIZ / 'work' / 'dialogos_cn.txt'
PRIMERA_OPCION = 10            # 0x000B: 10 = opcion 0 (medido en la captura CN)


# --------------------------------------------------------------------------
# lectura de la sesion (las dos direcciones)
# --------------------------------------------------------------------------
def _planos(base, sufijo, cifrador):
    ruta = base.with_name(base.name.replace('_s2c.bin', sufijo))
    if not ruta.is_file():
        return
    crudo = ruta.read_bytes()
    for h, cuerpo, off in iter_frames(crudo):
        if h['seq'] == 0xFFFF:
            continue                      # Hello, sin cifrar y sin datos
        plano = cuerpo[:h['length']]
        if h['encrypted']:
            plano = cifrador.decrypt(cuerpo)[:h['length']]
        if h['compressed']:
            salida = None
            for fuente in (plano, plano[4:] if len(plano) > 4 else plano):
                try:
                    posible = descomprimir(fuente)
                except Exception:
                    continue
                subs, usado = submessages(posible)
                if subs and usado == len(posible):
                    salida = posible
                    break
            if salida is None:
                yield off, None, None
                continue
            plano = salida
        yield off, plano, h


def eventos(base):
    """[(sentido, opcode, cuerpo)] en orden cronologico.

    Se usa el _orden.jsonl que escribe el proxy: ya viene con las DOS
    direcciones intercaladas y con marca de tiempo. Leer primero todo el c2s
    y despues todo el s2c (como hacia la version anterior) rompia la
    correlacion clic -> respuesta: los 17 clics caian antes que los spawns y
    ninguno se asociaba a su NPC. Los frames comprimidos no estan en el
    jsonl, pero los paquetes de dialogo son pequenos y nunca se comprimen.
    """
    orden = base.with_name(base.name.replace('_s2c.bin', '_orden.jsonl'))
    if orden.is_file():
        for linea in orden.read_text(encoding='utf-8', errors='replace').splitlines():
            if not linea.strip():
                continue
            r = json.loads(linea)
            op = r.get('opcode')
            if op is None or op < 0:
                continue
            yield r.get('dir'), int(op), bytes.fromhex(r.get('hex') or '')
        return
    # sin jsonl: se leen los .bin (las dos direcciones, sin orden global)
    clave = bytes.fromhex(base.with_name(
        base.name.replace('_s2c.bin', '_clave.txt')).read_text(encoding='utf-8').strip())
    for sentido, sufijo, cifrador in (('c2s', '_c2s.bin', XorEvolving(clave)),
                                      ('s2c', '_s2c.bin', XorStatic(clave))):
        for off, plano, h in _planos(base, sufijo, cifrador):
            if plano is None:
                continue
            subs, _ = submessages(plano)
            for op, cuerpo in subs:
                yield sentido, op, cuerpo


def spawns_de_bin(base):
    """entidad -> ficha, de TODOS los 0x0008 (incluye frames comprimidos)."""
    clave = bytes.fromhex(base.with_name(
        base.name.replace('_s2c.bin', '_clave.txt')).read_text(encoding='utf-8').strip())
    salida = {}
    for off, plano, h in _planos(base, '_s2c.bin', XorStatic(clave)):
        if plano is None:
            continue
        subs, _ = submessages(plano)
        for op, cuerpo in subs:
            if op != 0x0008:
                continue
            f = spawn(cuerpo)
            if f and f['klass'] != 1:
                salida[f['entidad']] = f
    return salida


# --------------------------------------------------------------------------
# textos del cliente CN
# --------------------------------------------------------------------------
def textos_msg():
    ruta = GB / 'msg.xml'
    if not ruta.is_file():
        return {}
    t = ruta.read_text(encoding='utf-8', errors='replace')
    return {int(a): b for a, b in
            re.findall(r'編號="(\d+)"\s+文字="([^"]*)"', t)}


def texto(msg, mid):
    t = msg.get(mid)
    return t if t is not None else '<msg %d?>' % mid


# --------------------------------------------------------------------------
# decodificadores
# --------------------------------------------------------------------------
def dialogo(b):
    """0x0012 sin opcode -> dict o None."""
    if len(b) < 9:
        return None
    mid, val, unk6, n, unk8 = struct.unpack_from('<IHBBB', b, 0)
    if n > 8 or 9 + n * 8 > len(b):
        return None
    ops = list(struct.unpack_from('<%dI' % n, b, 9)) if n else []
    acc = list(struct.unpack_from('<%dI' % n, b, 9 + n * 4)) if n else []
    return dict(mid=mid, retrato=val, opciones=ops, acciones=acc)


def spawn(b):
    if len(b) < 47:
        return None
    return dict(
        entidad=int.from_bytes(b[0:4], 'little'),
        nombre=b[16:33].split(b'\0')[0].decode('gbk', 'replace'),
        x=int.from_bytes(b[8:12], 'little'),
        y=int.from_bytes(b[12:16], 'little'),
        sprite=int.from_bytes(b[34:38], 'little'),
        klass=int.from_bytes(b[40:44], 'little'),
        npc_type=int.from_bytes(b[45:47], 'little'),
        largo=len(b))


def indice_opcion(valor):
    return valor - PRIMERA_OPCION


# --------------------------------------------------------------------------
# reconstruccion
# --------------------------------------------------------------------------
def procesar(base, msg):
    # Los nombres salen de los spawns reales del mapa (incluye comprimidos);
    # el jsonl solo se usa para el orden de los eventos de dialogo.
    npcs = {eid: dict(ficha, interacciones=[])
            for eid, ficha in spawns_de_bin(base).items()}
    grupos = {}        # grupo -> [recetas pedidas]
    actual = None      # entidad del ultimo clic
    esperando_respuesta = None
    opcion_pendiente = None   # (nodo, indice) esperando su resultado

    def anotar_resultado(clave, valor):
        """El servidor responde a una opcion elegida (0x0151/0x0034/0x0012...)."""
        nonlocal opcion_pendiente
        if opcion_pendiente is None:
            return
        nodo, indice = opcion_pendiente
        if 0 <= indice < len(nodo['opciones']):
            nodo['opciones'][indice]['resultado'] = {clave: valor}
        opcion_pendiente = None

    for sentido, op, cuerpo in eventos(base):
        if sentido == 'c2s' and op == 0x0005 and len(cuerpo) >= 4:
            actual = int.from_bytes(cuerpo[0:4], 'little')
            ficha = npcs.get(actual)
            if ficha is not None:
                ficha['interacciones'].append(dict(nodos=[], grupos=[], recetas=[],
                                                   tiendas=[], avisos=[]))
        elif sentido == 's2c' and op == 0x0012:
            d = dialogo(cuerpo)
            if d is None:
                continue
            if d['mid'] == 0:
                # 0x0012 con mid 0 = el servidor CIERRA la ventana (llega justo
                # despues de elegir una opcion que abre un intercambio).
                opcion_pendiente = None
                continue
            anotar_resultado('siguiente', d['mid'])
            ficha = npcs.get(actual)
            if ficha is None or not ficha['interacciones']:
                continue
            nodo = dict(mid=d['mid'], texto=texto(msg, d['mid']),
                        retrato=d['retrato'],
                        opciones=[dict(mid=m, texto=texto(msg, m),
                                       accion=d['acciones'][i] if i < len(d['acciones']) else 0)
                                  for i, m in enumerate(d['opciones'])],
                        elegida=None)
            ficha['interacciones'][-1]['nodos'].append(nodo)
            esperando_respuesta = nodo
        elif sentido == 'c2s' and op == 0x000B and cuerpo:
            valor = cuerpo[-1] if len(cuerpo) == 1 else int.from_bytes(cuerpo[0:4], 'little')
            if valor >= PRIMERA_OPCION and esperando_respuesta is not None:
                i = indice_opcion(valor)
                if 0 <= i < len(esperando_respuesta['opciones']):
                    esperando_respuesta['elegida'] = i
                    opcion_pendiente = (esperando_respuesta, i)
            esperando_respuesta = None
        elif sentido == 's2c' and op == 0x0151 and len(cuerpo) >= 4:
            grupo = int.from_bytes(cuerpo[0:4], 'little')
            grupos.setdefault(grupo, [])
            anotar_resultado('grupo', grupo)
            ficha = npcs.get(actual)
            if ficha is not None and ficha['interacciones']:
                ficha['interacciones'][-1]['grupos'].append(grupo)
        elif sentido == 'c2s' and op == 0x0160 and len(cuerpo) >= 4:
            if len(cuerpo) >= 8:
                receta, veces = struct.unpack_from('<II', cuerpo, 0)
            else:
                receta, veces = int.from_bytes(cuerpo[0:4], 'little'), 1
            opcion_pendiente = None
            ficha = npcs.get(actual)
            if ficha is not None and ficha['interacciones']:
                ficha['interacciones'][-1]['recetas'].append(dict(receta=receta, veces=veces))
        elif sentido == 's2c' and op == 0x0034 and len(cuerpo) >= 2:
            tienda = int.from_bytes(cuerpo[0:2], 'little')
            anotar_resultado('tienda', tienda)
            ficha = npcs.get(actual)
            if ficha is not None and ficha['interacciones']:
                ficha['interacciones'][-1]['tiendas'].append(tienda)
        elif sentido == 's2c' and op == 0x000D and len(cuerpo) >= 4:
            mid = int.from_bytes(cuerpo[0:2], 'little')
            t = cuerpo[3:].split(b'\0')[0].decode('gbk', 'replace')
            ficha = npcs.get(actual)
            if ficha is not None and ficha['interacciones']:
                ficha['interacciones'][-1]['avisos'].append(dict(mid=mid, texto=t))

    return dict(npcs=npcs, grupos=grupos)


def informe(datos, base):
    npcs = datos['npcs']
    tocados = {k: v for k, v in npcs.items() if v['interacciones']}
    lineas = ['# Dialogos capturados: %s' % base.name,
              '# NPCs con al menos un clic: %d de %d' % (len(tocados), len(npcs)), '']
    for eid, f in sorted(tocados.items(), key=lambda kv: kv[1]['nombre']):
        lineas.append('=' * 70)
        lineas.append('%s  (entidad %d, npc_type %d, sprite %d, tile %d,%d)'
                      % (f['nombre'], eid, f['npc_type'], f['sprite'], f['x'], f['y']))
        for n, inter in enumerate(f['interacciones'], 1):
            if len(f['interacciones']) > 1:
                lineas.append('  -- interaccion %d --' % n)
            for nodo in inter['nodos']:
                marca = '' if nodo['elegida'] is None else \
                    '   <== eligio %d' % nodo['elegida']
                lineas.append('  [%d] %s%s' % (nodo['mid'], nodo['texto'].replace('\n', ' / '), marca))
                for i, o in enumerate(nodo['opciones']):
                    lineas.append('      %d) [%d] %s  (accion %d)'
                                  % (i, o['mid'], o['texto'].replace('\n', ' / '), o['accion']))
            if inter['grupos']:
                lineas.append('  grupos de intercambio abiertos: %s' % inter['grupos'])
            if inter['recetas']:
                lineas.append('  canjes pedidos: %s' % inter['recetas'])
            if inter['tiendas']:
                lineas.append('  tiendas abiertas: %s' % inter['tiendas'])
            for aviso in inter['avisos']:
                lineas.append('  aviso: %s' % aviso['texto'])
        lineas.append('')
    grupos = datos['grupos']
    if grupos:
        lineas.append('=' * 70)
        lineas.append('Grupos de intercambio vistos: %s' % sorted(grupos))
    return '\n'.join(lineas)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--sesion', help='ruta del mundo_*_s2c.bin a analizar')
    ap.add_argument('--todas', action='store_true', help='todas las sesiones')
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding='utf-8')

    if a.sesion:
        sesiones = [pathlib.Path(a.sesion)]
    else:
        sesiones = sorted((pathlib.Path(p) for p in
                           glob.glob(str(RAIZ / 'logs' / 'proxy' / 'mundo_*_s2c.bin'))),
                          key=lambda p: p.stat().st_mtime)
        if not a.todas:
            sesiones = sesiones[-1:]
    if not sesiones:
        raise SystemExit('no hay capturas mundo_*_s2c.bin en logs/proxy')

    msg = textos_msg()
    print('textos msg.xml: %d' % len(msg))
    todo = []
    for base in sesiones:
        print('')
        print('== %s ==' % base.name)
        if not base.with_name(base.name.replace('_s2c.bin', '_clave.txt')).is_file():
            print('  sin archivo de clave; se salta')
            continue
        datos = procesar(base, msg)
        tocados = sum(1 for f in datos['npcs'].values() if f['interacciones'])
        print('  NPCs vistos: %d | clicados: %d | grupos: %s'
              % (len(datos['npcs']), tocados, sorted(datos['grupos'])))
        todo.append((base.name, datos))

    SALIDA_JSON.write_text(json.dumps(
        [dict(sesion=n, npcs=d['npcs']) for n, d in todo],
        ensure_ascii=False, indent=1), encoding='utf-8')
    SALIDA_TXT.write_text('\n'.join(
        informe(d, base) for base, (_, d) in zip(sesiones, todo)), encoding='utf-8')
    print('')
    print('JSON: %s' % SALIDA_JSON)
    print('TXT : %s' % SALIDA_TXT)


if __name__ == '__main__':
    main()
