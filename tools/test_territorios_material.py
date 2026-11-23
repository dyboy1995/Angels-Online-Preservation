"""Territory Areas I-IV: cada recurso gatherable tiene material valido.

2026-11-23 (upstream 06eda17): las plantillas de territorio no traian
'material', asi que el servidor caia a la tabla 'vetas' de materiales.json y
algunas vetas daban el objeto equivocado. Ahora cada recurso gatherable lleva
su id de material.xml y un nombre_visible de 16 bytes para el cartel 0x000F.
"""
import json
import pathlib
import sys

RAIZ = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / 'server'))
P = RAIZ / 'server' / 'plantillas'
AREAS = {1: 50, 2: 100, 3: 117, 4: 377}
DECORADO = 60300          # objeto de escena, no es veta


def _materiales():
    return json.loads((P / 'materiales.json').read_text(encoding='utf-8'))['materiales']


def test_cada_recurso_gatherable_tiene_material_valido():
    import app
    materiales = _materiales()
    for area, stage in AREAS.items():
        recursos = json.loads(
            (P / ('territory_area_%d.json' % area)).read_text(encoding='utf-8')
        ).get('recursos') or []
        assert len(recursos) > 20, area
        for r in recursos:
            if r.get('sprite') == DECORADO:
                assert 'material' not in r
                continue
            mid = r.get('material')
            assert isinstance(mid, int), (area, r.get('entity_id'))
            assert str(mid) in materiales, (area, r.get('entity_id'), mid)
            nombre = r.get('nombre_visible')
            assert nombre and len(nombre) <= 16, (area, r.get('entity_id'), nombre)
            # El consumidor (_veta_de) usa el material explicito de la plantilla.
            assert app._veta_de(stage, r['entity_id'])[0] == mid


def test_los_nombres_visibles_son_los_del_material():
    materiales = _materiales()
    for area in AREAS:
        recursos = json.loads(
            (P / ('territory_area_%d.json' % area)).read_text(encoding='utf-8')
        ).get('recursos') or []
        for r in recursos:
            mid = r.get('material')
            if not isinstance(mid, int):
                continue
            completo = materiales[str(mid)]['nombre']
            # El cartel se corta a 16 bytes; el prefijo debe coincidir.
            assert completo.startswith(r['nombre_visible'].strip()), (
                area, r['entity_id'], r['nombre_visible'], completo)
