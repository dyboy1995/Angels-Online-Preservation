"""Regresion: TODO spawn 0x0008 mide 63 bytes (registro nativo).

2026-11-22: el spawn de Fortunia quedo en 62 bytes al editar el hex a mano
(inspirado en la captura CN). El cliente avanza por registros nativos de 63
y con uno corto se desalinea: crash determinista EIP 0x510AB6 leyendo un
prototipo NULL, al cargar el mapa 41. Este test impide que vuelva a pasar.
"""
import json
import pathlib
import struct
import sys

RAIZ = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / 'server'))

PLANTILLAS = RAIZ / 'server' / 'plantillas'
NATIVO = 63


def test_todas_las_plantillas_hex_de_spawn_miden_63():
    for archivo in ('lyceum.json', 'recent_mall.json', 'tw_exchanges.json'):
        ruta = PLANTILLAS / archivo
        datos = json.loads(ruta.read_text(encoding='utf-8'))
        for entrada in datos.get('spawns', []):
            crudo = entrada.get('hex')
            if not crudo:
                continue
            assert len(bytes.fromhex(crudo)) == NATIVO, (
                '%s: spawn %r mide %d bytes' % (archivo, entrada.get('nombre'),
                                                len(bytes.fromhex(crudo))))


def test_poblar_emite_solo_registros_de_63_bytes():
    import login
    for paquete in login.poblar(41):
        if paquete[:2] != struct.pack('<H', 0x0008):
            continue
        assert len(paquete) - 2 == NATIVO, paquete[2:19]


def test_el_normalizador_rellena_un_hex_corto(monkeypatch):
    """Un JSON mal editado no debe tumbar el cliente: se rellena a 63."""
    import login
    original = json.loads((PLANTILLAS / 'lyceum.json').read_text(encoding='utf-8'))
    recortado = json.loads(json.dumps(original))
    for entrada in recortado['spawns']:
        if entrada.get('hex'):
            entrada['hex'] = entrada['hex'][:-2]
            break
    monkeypatch.setattr(login, 'PLANTILLAS', RAIZ / 'scratch')
    (RAIZ / 'scratch' / 'lyceum.json').write_text(
        json.dumps(recortado, ensure_ascii=False), encoding='utf-8')
    try:
        paquetes = login.poblar(41)
    finally:
        (RAIZ / 'scratch' / 'lyceum.json').unlink()
    cuerpos = [p for p in paquetes if p[:2] == struct.pack('<H', 0x0008)]
    assert cuerpos and all(len(p) - 2 == NATIVO for p in cuerpos)
