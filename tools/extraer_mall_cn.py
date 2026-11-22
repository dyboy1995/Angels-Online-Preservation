"""Extrae el catalogo del Item Mall (S2C 0x005F) de la captura del oficial CN.

El _orden.jsonl del proxy solo anota frames SIN comprimir, y el catalogo es
justo el paquete mas grande de la sesion: si el oficial lo manda comprimido
(FLAG_CMP) solo existe en el s2c.bin crudo. Esta script relee el .bin con la
clave de sesion, descomprime los frames LZO y saca las filas del catalogo.

    python tools/extraer_mall_cn.py            # escanea y vuelca en work/

Formato de fila (57 bytes, igual que server/item_mall.py catalogo()):
    <9I11siIH  id, item, flags, sort, category, quantity, price,
               special_price, duration, end('yymmddHHMM'), limit,
               gift, gift_quantity
El cuerpo del 0x005F es: u8 flags + u32 count + count filas.
"""
import json
import pathlib
import struct
import sys

RAIZ = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / 'proto'))
from framing import decode_header, iter_frames, submessages  # noqa: E402
from handshake import XorStatic  # noqa: E402
from lzo import descomprimir  # noqa: E402

LOGS = RAIZ / 'logs' / 'proxy'
SALIDA = RAIZ / 'work' / 'mall_cn_captura.json'
FILA = '<9I11siIH'
assert struct.calcsize(FILA) == 57


def desencriptar_plano(h, crudo, cr):
    """Texto claro del frame: Hello sin cifrar, resto XOR estatico."""
    if h['seq'] == 0xFFFF or not h['encrypted']:
        return crudo[:h['length']]
    return cr.decrypt(crudo)[:h['length']]


def descomprimir_seguro(plano):
    """Prueba las variantes razonables del stream LZO y devuelve lo que valide
    submessages. Devuelve (payload, variante) o (None, motivo)."""
    variantes = (
        ('directo', plano),
        ('sin u32 inicial', plano[4:] if len(plano) > 4 else plano),
    )
    for nombre, fuente in variantes:
        try:
            salida = descomprimir(fuente)
        except Exception as exc:
            continue
        subs, usado = submessages(salida)
        if subs and usado == len(salida):
            return salida, nombre
        if subs:
            return salida, nombre + ' (usado %d de %d)' % (usado, len(salida))
    return None, 'ninguna variante valido submessages'


def escanear_sesion(base):
    """Recorre el s2c.bin de una sesion. Devuelve (paquetes, hallazgos)."""
    clave = bytes.fromhex((base.with_name(base.name.replace('_s2c.bin', '_clave.txt'))
                           ).read_text().strip())
    cr = XorStatic(clave)
    crudo = base.read_bytes()
    paquetes, hallazgos = [], []
    for h, cuerpo_crudo, off in iter_frames(crudo):
        if h['seq'] == 0xFFFF:
            continue
        plano = desencriptar_plano(h, cuerpo_crudo, cr)
        if h['compressed']:
            salida, como = descomprimir_seguro(plano)
            if salida is None:
                hallazgos.append('off %d: compressed len=%d SIN descomprimir (%s)'
                                 % (off, h['length'], como))
                continue
            paquetes.append((off, h, salida, como))
        else:
            paquetes.append((off, h, plano, ''))
    return paquetes, hallazgos


def decode_fila(bruta):
    (pid, item, flags, sort, category, quantity, price, special_price,
     duration) = struct.unpack_from('<9I', bruta, 0)
    fin = bruta[36:47].rstrip(b'\0').decode('ascii', 'replace')
    limit, gift, gift_quantity = struct.unpack_from('<iIH', bruta, 47)
    return dict(id=pid, item=item, flags=flags, sort=sort, category=category,
                quantity=quantity, price=price, special_price=special_price,
                duration=duration, end=fin, limit=limit, gift=gift,
                gift_quantity=gift_quantity)


def main():
    sesiones = sorted(LOGS.glob('mundo_*_s2c.bin'))
    if not sesiones:
        raise SystemExit('no hay capturas mundo_*_s2c.bin en %s' % LOGS)
    catalogos = []
    for base in sesiones:
        print('== %s ==' % base.name)
        paquetes, avisos = escanear_sesion(base)
        total_sin = sum(len(p[2]) for p in paquetes)
        print('%d frames, %d bytes de payload' % (len(paquetes), total_sin))
        for aviso in avisos:
            print('  AVISO %s' % aviso)
        ops = {}
        for off, h, payload, como in paquetes:
            subs, usado = submessages(payload)
            for op, cuerpo in subs:
                ops[op] = ops.get(op, 0) + 1
                if op == 0x005F:
                    marca = struct.unpack_from('<B', cuerpo, 0)[0]
                    cuenta = struct.unpack_from('<I', cuerpo, 1)[0]
                    resto = len(cuerpo) - 5
                    fila, mod = divmod(resto, cuenta) if cuenta else (0, resto)
                    print('  0x005F off=%d flags=0x%02X count=%d resto=%d '
                          'fila=%s(+%d) %s' % (off, marca, cuenta, resto,
                                               fila, mod, como))
                    if fila == 57 and mod == 0:
                        filas = [decode_fila(cuerpo[5 + i * 57: 5 + (i + 1) * 57])
                                 for i in range(cuenta)]
                        catalogos.append(dict(sesion=base.name, flags=marca,
                                              filas=filas))
                    else:
                        print('  AVISO: el tamano de fila no cuadra con 57')
        print('opcodes:', ' '.join('0x%04X:%d' % (op, n)
                                   for op, n in sorted(ops.items())))
    if not catalogos:
        raise SystemExit('no se encontro ningun 0x005F: el oficial no mando '
                         'catalogo por esta sesion')
    SALIDA.write_text(json.dumps(catalogos, ensure_ascii=False, indent=1),
                      encoding='utf-8')
    print('')
    print('%d catalogo(s) -> %s' % (len(catalogos), SALIDA))
    for cat in catalogos:
        filas = cat['filas']
        por_cat = {}
        for f in filas:
            por_cat[f['category']] = por_cat.get(f['category'], 0) + 1
        print('%s: %d filas; categorias %s'
              % (cat['sesion'], len(filas),
                 ' '.join('%d:%d' % kv for kv in sorted(por_cat.items()))))
        items = sorted({f['item'] for f in filas})
        print('  items unicos: %d; precio min..max: %d..%d; ids producto '
              'max: %d' % (len(items), min(f['price'] for f in filas),
                           max(f['price'] for f in filas),
                           max(f['id'] for f in filas)))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
