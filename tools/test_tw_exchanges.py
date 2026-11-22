"""Canjes TW separados de IGG, acceso real por Fortunia y persistencia atomica."""
import collections
import copy
import json
import pathlib
import sqlite3
import struct

import pytest
from test_competiciones import world, stored
from test_competition_proxy_admission import click, answer
import app
import dialogos
import house_services as hs
import recent_mall as rm
import restaurar_canjes_tw as build

CONFIG = json.loads(build.CONFIG.read_text(encoding='utf-8'))


def path_to_group(group, raiz='504131'):
    """Camino de indices desde una raiz del arbol vivo hasta el grupo.

    Ya no se usa el arbol TW de CONFIG['nodes'] (990200...): el cliente CN
    actual trae otro menu y es el que el servidor sirve ahora.
    """
    nodos = rm.datos()['nodes']
    pending = collections.deque([(str(raiz), [])])
    seen = set()
    while pending:
        key, path = pending.popleft()
        if key in seen or key == '0':
            continue
        seen.add(key)
        node = nodos.get(key)
        if not node:
            continue
        if [98, [group]] in node.get('a', []):
            return path
        pending.extend((str(dest), path + [index])
                       for index, (_, dest) in enumerate(node.get('o', [])))
    raise AssertionError(group)


def open_group(s, group):
    s.personaje.stage = 41
    s.personaje.tile_x, s.personaje.tile_y = 174, 82
    click(s, 401)
    # Menu oficial CN (captura 2026-11-23): 兑换券 / 集点券 / 端午 / 175重装 / 离开
    assert [mid for mid, _ in s.dlg_mapa['opciones']] == [504132, 504133, 504574, 504830, 5020]
    answer(s, 0)          # 我要使用兑换券兑换 -> submenu (mid 504134)
    for index in path_to_group(group):
        answer(s, index)
    assert s._lyceum_exchange == group and s._recent_mall_npc == 'Fortunia'
    assert struct.pack('<HI', 0x151, group) in s.packets


def grupos_fortunia():
    """Grupos alcanzables desde la raiz de Fortunia en el arbol vivo."""
    nodos = rm.datos()['nodes']
    grupos, vistos, pendiente = set(), set(), ['504131']
    while pendiente:
        nid = pendiente.pop()
        if nid in vistos or nid not in nodos:
            continue
        vistos.add(nid)
        nodo = nodos[nid]
        for _, params in nodo.get('a', []):
            grupos.update(int(g) for g in params)
        pendiente.extend(str(o[1]) for o in nodo.get('o', []) if len(o) > 1 and o[1])
    return grupos


def simple_recipe():
    """Receta viva, sin segundo material ni limite, en un grupo de Fortunia."""
    grupos = grupos_fortunia()
    return next(rid for rid, row in hs.xml_rows('exchange.xml').items()
                if int(row.get('群組') or 0) in grupos
                and row.get('材料1') and row.get('獎賞1')
                and '材料2' not in row and not row.get('限量類型'))


def total(s,item):
    return sum(s.cantidades.get(slot,1) for slot,i in s.inventario.items() if i == item)


def test_all_removed_recipes_keep_native_costs_rewards_and_separate_groups():
    # Las fuentes de la migracion TW (work/backup/20261026_*, limpiar_canjes_*)
    # ya no existen en este equipo: el test no puede comparar contra ellas.
    # Se conserva como registro de la migracion y se salta con motivo.
    if not build.SOURCE.exists() or not build.ORIGINAL.exists():
        pytest.skip('fuentes de la migracion TW ausentes (work/backup/...)')
    source = build.rows(build.SOURCE)
    original = build.rows(build.ORIGINAL)
    current = hs.xml_rows('exchange.xml')
    assert len(CONFIG['recipe_ids']) == 8470 and len(CONFIG['group_map']) == 191
    for key in CONFIG['recipe_ids']:
        old, now = source[str(key)], current[key]
        assert int(now['群組']) == CONFIG['group_map'][old['群組']] >= 2000
        assert {k:v for k,v in now.items() if k not in ('群組','獎賞說明')} == {
            k:v for k,v in old.items() if k not in ('群組','獎賞說明')}
    for key,row in original.items():
        assert {k:v for k,v in current[int(key)].items() if k != '獎賞說明'} == {
            k:v for k,v in row.items() if k != '獎賞說明'}
    assert sum(r.get('群組') == '607' for r in current.values()) == 2


def test_2026_anniversary_groups_are_the_native_cn_ones():
    """El oficial CN trae las cinco ondas en los grupos 683..687, nativos.

    Ya no hay copia aislada de recetas TW: el arbol sale de spmsg.xml y cada
    onda es un NPC con su propia raiz (verificado en el oficial 2026-11-23).
    """
    current = hs.xml_rows('exchange.xml')
    # El cliente CN trae las cinco ondas en los grupos 683..687.
    for group in range(683, 688):
        assert any(row.get('群組') == str(group) for row in current.values()), group
    # Localmente se sirven las dos ondas que el oficial tenia desplegadas
    # (captura 2026-11-23): 第二波(武器)=684 y 第三波(防具)=685.
    for group, raiz in ((684, 514662), (685, 514663)):
        assert rm.datos()['exchange_owners'][str(group)] == 'Anniversary Angel'
        assert path_to_group(group, raiz) is not None, group
    npcs = {n['entity_id']: n for n in rm.datos()['npcs'] if n.get('npc_type') == 14771}
    assert npcs[71410141]['root'] == 514662      # (168,85) 第二波 (武器类)
    assert npcs[71410010]['root'] == 514663      # (165,86) 第三波 (防具类)


def test_menu_labels_are_installed_english_and_every_group_is_reachable():
    texts = dialogos._cargar_msg_dict()
    for key,value in CONFIG['messages'].items():
        assert texts[int(key)] == value and value.isascii()
    # El arbol de Fortunia ahora es el oficial CN (spmsg, captura 2026-11-23):
    # todos sus grupos tienen recetas y dueno, y cada opcion lleva a un nodo.
    grupos = grupos_fortunia()
    assert grupos == {4, 5, 6, 7, 9, 10, 11, 25, 38, 125, 495, 496,
                      514, 515, 549, 630, 631}
    filas = hs.xml_rows('exchange.xml')
    for group in grupos:
        assert any(row.get('群組') == str(group) for row in filas.values()), group
        assert rm.datos()['exchange_owners'][str(group)] == 'Fortunia'
        assert path_to_group(group) is not None
    fashion = rm.datos()['nodes']['504816']['o']
    # 2026/11/22: arbol reconstruido desde spmsg.xml (pagina 1 vigente del
    # oficial: 湛蓝祭典+魅影舞者+下一页); sin huecos 敬请期待.
    assert [517689,2023215] in fashion and [514005,0] not in fashion
    assert rm.datos()['nodes']['2023215']['a'] == [[98,[715]]]
    assert texts[514661].startswith("It's time for the 2026 Mall Anniversary!")
    assert texts[513667] == 'Anniversary Wave 1 (Badges)'


def test_fortunia_is_not_spawned_twice_and_original_shops_still_open(world):
    import login
    packets = login.poblar(41)
    assert sum(pk[:2] == b'\x08\0' and struct.unpack_from('<I',pk,2)[0] == 401 for pk in packets) == 1
    assert sum(pk[:2] == b'\x08\0' and struct.unpack_from('<I',pk,2)[0] == 404 for pk in packets) == 1
    # CN 8.6.5.7 (captura del 22/11/2026): el 扭蛋兑换专员 esta en (175,82)
    # y su spawn viene sin los bytes 48/49 (80 0c) que traia la captura de
    # Celestia; el oficial los manda a cero.
    pk401 = next(pk for pk in packets if pk[:2] == b'\x08\0'
                 and struct.unpack_from('<I',pk,2)[0] == 401)
    assert struct.unpack_from('<II', pk401, 10) == (175, 82)
    assert pk401[50:52] == b'\0\0'
    s = world.player();s.personaje.stage=41;s.personaje.tile_x,s.personaje.tile_y=174,82
    click(s,401)
    # Menu oficial CN: la opcion 0 entra al submenu y la 0 del submenu abre 组4.
    assert [mid for mid,_ in s.dlg_mapa['opciones']]==[504132,504133,504574,504830,5020]
    answer(s,0);answer(s,0)
    assert struct.pack('<HI',0x151,4) in s.packets


# Mapeo oficial CN del submenu 504134 (captura 2026-11-23):
#   兑换券 -> index 0..3 = 组 4,5,6,7 ; index 4 abre 513800 (630,515,514,549)
#   集点券 -> index 0..2 = 组 9,10,11
@pytest.mark.parametrize('index,group',list(enumerate((4,5,6,7))))
def test_original_fortunia_categories_open_populated_exchanges(world,index,group):
    s=world.player();s.personaje.stage=41;s.personaje.tile_x,s.personaje.tile_y=174,82
    click(s,401);answer(s,0);answer(s,index)
    assert struct.pack('<HI',0x151,group) in s.packets
    assert not any(pk[:2]==b'\x34\0' for pk in s.packets)
    assert any(row.get('群組')==str(group) for row in hs.xml_rows('exchange.xml').values())
    assert s._lyceum_exchange==group


@pytest.mark.parametrize('index,group',list(enumerate((630,515,514,549))))
def test_fortunia_star_ranges_open_their_groups(world,index,group):
    s=world.player();s.personaje.stage=41;s.personaje.tile_x,s.personaje.tile_y=174,82
    click(s,401);answer(s,0);answer(s,4)      # 强化道具或加倍卡 -> 513800
    assert [mid for mid,_ in s.dlg_mapa['opciones']]==[513801,513802,513803,514463,5020]
    answer(s,index)
    assert struct.pack('<HI',0x151,group) in s.packets
    assert s._lyceum_exchange==group


@pytest.mark.parametrize('index,group',list(enumerate((9,10,11))))
def test_fortunia_point_coupon_categories_open_their_groups(world,index,group):
    s=world.player();s.personaje.stage=41;s.personaje.tile_x,s.personaje.tile_y=174,82
    click(s,401);answer(s,1)                  # 我要使用集点券兑换
    assert [mid for mid,_ in s.dlg_mapa['opciones']]==[504142,504141,504140]
    answer(s,index)
    assert struct.pack('<HI',0x151,group) in s.packets
    assert s._lyceum_exchange==group


@pytest.mark.parametrize('branch,index,group',[(1,i,374+i) for i in range(4)] +
                          [(2,i,g) for i,g in enumerate((378,379,380,381,382,477))])
def test_scrollmaker_full_native_menu_opens_each_exchange(world,branch,index,group):
    s=world.player();s.personaje.stage=41;s.personaje.tile_x,s.personaje.tile_y=169,71
    click(s,404)
    assert [mid for mid,_ in s.dlg_mapa['opciones']]==[513262,513265,513266,513263]
    answer(s,branch);answer(s,index)
    assert struct.pack('<HI',0x151,group) in s.packets
    assert s._lyceum_exchange==group and s._recent_mall_npc=='Scrollmaker'
    assert any(row.get('群組')==str(group) for row in hs.xml_rows('exchange.xml').values())


def test_real_fortunia_voucher_exchange_persists_exact_cost_and_reward(world):
    rid = simple_recipe();recipe=app._obtener_receta_exchange(rid)
    item,qty = recipe['materiales'][0]
    s=world.player(items={20:item});s.cantidades[20]=qty*2;world.save(s)
    before=stored(world,s)
    group=int(hs.xml_rows('exchange.xml')[rid]['群組'])
    open_group(s,group)
    app.Servidor.__new__(app.Servidor).manejar(s,0x160,None,None,'test',struct.pack('<II',rid,1))
    assert total(s,item)==qty
    for item,qty in recipe['premios']: assert total(s,item)==qty
    assert stored(world,s)['custom_field']==before['custom_field']
    assert stored(world,s)['inventario']=={str(k):v for k,v in s.inventario.items()}


def test_new_exchange_requires_its_npc_open_group_and_distance(world):
    rid=simple_recipe();recipe=app._obtener_receta_exchange(rid);item,qty=recipe['materiales'][0]
    s=world.player(items={20:item});s.cantidades[20]=qty;world.save(s)
    before=copy.deepcopy(stored(world,s))
    assert rm.canjear(s,rid,1)
    assert stored(world,s)==before
    group=int(hs.xml_rows('exchange.xml')[rid]['群組']);open_group(s,group)
    s.personaje.tile_x=200
    assert rm.canjear(s,rid,1)
    assert stored(world,s)==before and total(s,item)==qty


def test_failed_exchange_transaction_never_consumes_vouchers(world):
    rid=simple_recipe();recipe=app._obtener_receta_exchange(rid);item,qty=recipe['materiales'][0]
    s=world.player(items={20:item});s.cantidades[20]=qty;world.save(s)
    open_group(s,int(hs.xml_rows('exchange.xml')[rid]['群組']))
    before=copy.deepcopy(stored(world,s))
    with sqlite3.connect(world.db) as con:
        con.execute("CREATE TRIGGER fail_tw BEFORE UPDATE ON personajes BEGIN SELECT RAISE(ABORT,'test'); END")
    with pytest.raises(sqlite3.IntegrityError):rm.canjear(s,rid,1)
    assert stored(world,s)==before and total(s,item)==qty


def test_daily_limit_is_atomic_and_survives_reconnect(world, monkeypatch):
    """Limite diario (限量類型=日) atomico y persistido en SQLite.

    La tabla exchange.xml del cliente CN ya no trae recetas con limite en los
    grupos de Fortunia, asi que el limite se inyecta sobre una receta viva
    (el mecanismo que se prueba es el mismo).
    """
    rid = simple_recipe()
    original = hs.xml_rows

    def con_limite(nombre, *args, **kwargs):
        filas = original(nombre, *args, **kwargs)
        if nombre == 'exchange.xml' and rid in filas:
            filas = dict(filas)
            filas[rid] = dict(filas[rid], 限量類型='日', 動態參數2='10')
        return filas

    monkeypatch.setattr(hs, 'xml_rows', con_limite)
    recipe = app._obtener_receta_exchange(rid)
    item, qty = recipe['materiales'][0]
    s = world.player(items={20: item}); s.cantidades[20] = qty * 12; world.save(s)
    group = int(original('exchange.xml')[rid]['群組'])
    open_group(s, group)
    assert rm.canjear(s, rid, 10)
    assert stored(world, s)['exchange_daily'][str(rid)]['used'] == 10
    before = copy.deepcopy(stored(world, s))
    assert rm.canjear(s, rid, 1)
    assert stored(world, s) == before and total(s, item) == qty * 2
    # El contador procede de SQLite, no de un atributo de la sesion.
    s._lyceum_exchange = None
    open_group(s, group)
    assert rm.canjear(s, rid, 1) and stored(world, s) == before
