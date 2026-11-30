"""Vuelca los nombres de mascota del pet.xml chino (gb) a un JSON.

El volcado de pet.xml que usa el servidor (`mascotas.json`) salio de un
cliente en ingles: por eso el panel de la mascota enseñaba "Water Elf Egg"
aunque el cliente fuera el chino. El nombre por defecto no lo pone el
cliente, viaja en el paquete, asi que hay que mandarlo ya en chino.

Aqui se leen SOLO las carpetas `setting/gb/` de los paks ya extraidos y se
deja un mapa {sprite: 名稱}. El servidor lo usa para las mascotas que el
jugador no ha renombrado; los apodos se respetan tal cual.

    python tools/nombres_mascota_zh.py
"""
import json
import pathlib
import re
import sys

RAIZ = pathlib.Path(__file__).parent.parent
SALIDA = RAIZ / 'server' / 'plantillas' / 'mascotas_nombres_zh.json'
MASCOTAS = RAIZ / 'server' / 'plantillas' / 'mascotas.json'


def _orden(path):
    """data1 primero y los update numerados despues, de menor a mayor."""
    carpeta = path.parts[-4]
    if carpeta == 'data1':
        return (0, 0)
    if carpeta == 'update':
        return (1, 0)
    m = re.search(r'(\d+)', carpeta)
    return (2, int(m.group(1)) if m else 0)


def nombres(raiz=None):
    """{sprite: nombre gb}; gana el pak mas nuevo."""
    raiz = pathlib.Path(raiz or RAIZ)
    # petex.xml va primero para que pet.xml pueda pisarlo, igual que en
    # pets_de_pet_xml.py.
    files = []
    for patron in ('extracted_paks/*/setting/gb/petex.xml',
                   'extracted_paks/*/setting/gb/pet.xml'):
        files += sorted(raiz.glob(patron), key=_orden)
    out = {}
    for f in files:
        txt = f.read_text(encoding='utf-8', errors='replace')
        for trozo in re.findall(r'<pet\s([^>]*?)/>', txt):
            a = dict(re.findall(r'(\S+?)="([^"]*)"', trozo))
            if a.get('編號', '').isdigit() and a.get('名稱', '').strip():
                out[int(a['編號'])] = a['名稱'].strip()
    return out


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    idx = nombres()
    if not idx:
        print('no encontre ningun pet.xml gb en extracted_paks/')
        return 1
    SALIDA.write_text(json.dumps({str(k): v for k, v in sorted(idx.items())},
                                 ensure_ascii=False, indent=1),
                      encoding='utf-8')
    print('%d nombres -> %s' % (len(idx), SALIDA.relative_to(RAIZ)))
    try:
        sprites = {int(k) for k in json.loads(MASCOTAS.read_text(encoding='utf-8'))}
    except (OSError, ValueError):
        sprites = set()
    faltan = sorted(sprites - set(idx))
    if sprites:
        print('%d/%d sprites de mascotas.json tienen nombre gb'
              % (len(sprites & set(idx)), len(sprites)))
        if faltan:
            print('sin nombre gb:', faltan[:20])
    return 0


if __name__ == '__main__':
    sys.exit(main())
