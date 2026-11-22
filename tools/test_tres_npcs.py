"""Los tres NPC de la captura 2026-11-23: spawn, arbol y acciones.

回馈小天使 / 学习天使 salen de spmsg (raices 507117 y 142405) y 菁英兑换员
se armo con la captura (raiz 507415, grupos 181/182). 学习天使 abre tiendas
con 動作 14; el resto abre intercambios con 動作 98.
"""
import struct

from test_competiciones import world
from test_competition_proxy_admission import click, answer, mid
import recent_mall as rm


def test_los_tres_npcs_se_generan_en_el_lyceum():
    paquetes = rm.poblar(41)
    cuerpos = {struct.unpack_from('<I', p, 2)[0]: p[2:] for p in paquetes
               if p[:2] == b'\x08\0'}
    esperado = {71410142: (11427, 40003, (77, 75)),
                71410143: (14697, 40195, (201, 76)),
                71410144: (14209, 40003, (115, 35))}
    for eid, (tipo, sprite, tile) in esperado.items():
        cuerpo = cuerpos[eid]
        assert len(cuerpo) == 63
        assert struct.unpack_from('<H', cuerpo, 45)[0] == tipo
        assert struct.unpack_from('<I', cuerpo, 34)[0] == sprite
        assert struct.unpack_from('<II', cuerpo, 8) == tile
        assert cuerpo[33] == 5
        assert struct.unpack_from('<I', cuerpo, 40)[0] == 200


def test_arboles_registrados_y_sin_nodos_huerfanos():
    nodos = rm.datos()['nodes']
    duenos = rm.datos()['node_owners']
    for root, nombre in ((507117, 'Feedback Angel'),
                         (142405, 'Learning Angel'),
                         (507415, 'Elite Clerk')):
        vistos, pendiente = set(), [str(root)]
        while pendiente:
            nid = pendiente.pop()
            if nid in vistos or nid not in nodos:
                continue
            vistos.add(nid)
            assert duenos[nid] == nombre, (nid, nombre)
            nodo = nodos[nid]
            pendiente.extend(str(o[1]) for o in nodo.get('o', [])
                             if len(o) > 1 and o[1])
        assert len(vistos) > 2


def test_feedback_angel_abre_sus_grupos(world):
    s = world.player()
    s.personaje.stage = 41
    s.personaje.tile_x, s.personaje.tile_y = 77, 75
    click(s, 71410142)
    assert mid(s) == 507118
    answer(s, 0)                      # 我要兑换
    assert mid(s) == 507119
    answer(s, 0)                      # 圣诞晶球耳饰
    assert s._lyceum_exchange == 692
    assert struct.pack('<HI', 0x151, 692) in s.packets
    assert s._recent_mall_npc == 'Feedback Angel'


def test_elite_clerk_abre_181_y_182(world):
    for indice, grupo in ((0, 181), (1, 182)):
        s = world.player()
        s.personaje.stage = 41
        s.personaje.tile_x, s.personaje.tile_y = 115, 35
        click(s, 71410144)
        assert mid(s) == 507415
        answer(s, indice)
        assert s._lyceum_exchange == grupo
        assert struct.pack('<HI', 0x151, grupo) in s.packets
        assert s._recent_mall_npc == 'Elite Clerk'


def test_learning_angel_abre_la_tienda_del_pueblo(world):
    s = world.player()
    s.personaje.stage = 41
    s.personaje.tile_x, s.personaje.tile_y = 201, 76
    click(s, 71410143)
    assert mid(s) == 142405
    answer(s, 0)                      # 我想看看你卖的东西
    assert mid(s) == 142408
    answer(s, 1)                      # 法术
    assert mid(s) == 142413
    answer(s, 0)                      # 喧闹市集 -> tienda 220
    assert struct.pack('<HH', 0x0034, 220) in s.packets


def test_learning_angel_el_mismo_pueblo_vende_otra_cosa_por_rama(world):
    """La misma ciudad aparece en cada rama con OTRA tienda (220 vs 219...)."""
    s = world.player()
    s.personaje.stage = 41
    s.personaje.tile_x, s.personaje.tile_y = 201, 76
    click(s, 71410143)
    answer(s, 0)                      # quiero ver
    answer(s, 2)                      # 战技
    assert mid(s) == 142436
    answer(s, 0)                      # 喧闹市集 (rama 战技) -> tienda 219
    assert struct.pack('<HH', 0x0034, 219) in s.packets
