"""Recent original bundles, level gates, atomic claims and NPC redemptions."""
import copy
import sqlite3
import struct

import pytest
from test_competiciones import world,stored
from test_competition_proxy_admission import click,answer,mid
import app
import recent_mall as rm
import item_mall as mall


def test_party_blessing_original_menu_applies_native_stats_rates_and_persistence(world):
    import configuracion,lyceum_services
    s=world.player();s.personaje.stage=41;s.personaje.tile_x,s.personaje.tile_y=174,91
    before=stored(world,s);click(s,71410006);answer(s,3)
    buff=s.personaje.buffs[14955]
    assert buff['fin']==world.now[0]+43200 and buff['persist_death']
    assert buff['hp_bonus']==10000 and buff['mp_bonus']==8000
    assert buff['atk']==buff['matk']==buff['def']==buff['mdef']==4000
    assert buff['recoleccion_pct']==buff['fabricacion_pct']==40
    assert configuracion.multiplicador_exp(s.personaje.buffs)==configuracion.multiplicador_exp()+1
    assert configuracion.multiplicador_skill_exp(s.personaje.buffs)==configuracion.multiplicador_skill_exp()+1
    assert configuracion.multiplicador_drop(s.personaje.buffs)==configuracion.multiplicador_drop()+0.4
    assert stored(world,s)['buffs']['14955']['fin']==buff['fin']
    assert stored(world,s)['custom_field']==before['custom_field']
    s.personaje.tile_x=200
    assert not lyceum_services.bendicion_party(s)


def test_compensation_angel_is_not_published_or_accessible():
    assert all(n['nombre']!='Compensation Angel' and n['entity_id']!=71410009 for n in rm.datos()['npcs'])
    assert '513497' not in rm.datos()['nodes']


def test_2026_anniversary_angel_opens_and_runs_the_isolated_coin_exchange(world):
    import house_services as hs
    s=world.player(items={20:85007});s.cantidades[20]=10;world.save(s)
    s.personaje.stage=41;s.personaje.tile_x,s.personaje.tile_y=165,86
    spawns=rm.poblar(41)
    assert sum(struct.unpack_from('<I',packet,2)[0]==71410010 for packet in spawns)==1
    assert sum(struct.unpack_from('<I',packet,2)[0]==71410141 for packet in spawns)==1
    # Disposicion del oficial CN 8.6.5.7 (captura del 22/11/2026): dos
    # 周年庆天使, en (165,86) y (168,85), direccion 5 y klass 400.
    cuerpos={struct.unpack_from('<I',packet,2)[0]:packet[2:]
             for packet in spawns if packet[:2]==b'\x08\0'}
    for entity,tile in ((71410010,(165,86)),(71410141,(168,85))):
        body=cuerpos[entity]
        assert struct.unpack_from('<II',body,8)==tile
        assert body[33]==5
        assert struct.unpack_from('<I',body,34)[0]==40786
        assert struct.unpack_from('<I',body,40)[0]==400
        assert struct.unpack_from('<H',body,45)[0]==14771
    click(s,71410010)
    assert mid(s)==514661
    answer(s,1)
    assert mid(s)==509279
    answer(s,0)
    assert s._lyceum_exchange==685
    assert s._recent_mall_npc=='Anniversary Angel'
    assert struct.pack('<HI',0x151,685) in s.packets

    # Arbol oficial CN (spmsg, captura 2026-11-23): este NPC sirve la 第三波
    # (防具类) = grupo 685; el de (168,85) sirve la 第二波 (武器类) = 684.
    recipe_id=next(rid for rid,row in hs.xml_rows('exchange.xml').items()
                   if row.get('群組')=='685' and row.get('材料1')=='85007')
    app.Servidor.__new__(app.Servidor).manejar(
        s,0x160,None,None,'test',struct.pack('<II',recipe_id,1))
    assert total(s,85007)==0 and total(s,85008)==1


def test_daily_clerk_exchange_then_blue_stall_card_use(world):
    import inventario
    # A) Canje real del Daily Clerk con una receta VIVA del grupo 347
    #    (2026-11-23: el cliente CN actual cambio las recetas del grupo; la
    #    摆攤藍卡 ya no se entrega aqui, asi que se prueba el flujo de canje
    #    con 甜蜜娃娃兑换券 -> 布偶装扮).
    s=world.player(items={20:48730});s.cantidades[20]=1;world.save(s)
    s.personaje.stage=41;s.personaje.tile_x,s.personaje.tile_y=161,93
    click(s,71410004);answer(s,1);answer(s,5)
    assert s._lyceum_exchange==347
    app.Servidor.__new__(app.Servidor).manejar(s,0x160,None,None,'test',struct.pack('<II',18124,1))
    assert not total(s,48730) and total(s,48736)==1
    assert stored(world,s)['inventario']=={str(k):v for k,v in s.inventario.items()}
    # B) La 摆攤藍卡 sigue abriendo el puesto: se prueba con el objeto directo.
    t=world.player(items={20:15715})
    use(t,20)
    assert t.inventario=={166:15718} and inventario.limite_ranuras_puesto(t.inventario)==35
    data=stored(world,t)
    assert data['inventario']=={'166':15718} and data['expiracion_puesto']==0
    assert data['custom_field']=='preserve me'


@pytest.mark.parametrize('voucher,card',[(491,511),(492,512),(493,513),(15715,15718),
                                      (15716,15719),(15717,15720),(79745,511),
                                      (79746,512),(79747,513),(2701,2725)])
def test_stall_service_cards_are_not_treated_as_random_boxes(world,voucher,card):
    import inventario
    s=world.player(items={20:voucher})
    activated,deadline=rm.activar_puesto(s,20)
    assert activated==card and s.inventario=={166:card}
    assert stored(world,s)['inventario']=={'166':card}
    duration=inventario.duracion_tarjeta_puesto(card)
    assert deadline==(world.now[0]+duration if duration else 0)


def test_stall_card_activation_sql_failure_consumes_nothing(world):
    s=world.player(items={20:15715});before=copy.deepcopy(stored(world,s))
    with sqlite3.connect(world.db) as con:
        con.execute("CREATE TRIGGER fail_card BEFORE UPDATE ON personajes BEGIN SELECT RAISE(ABORT,'test'); END")
    with pytest.raises(sqlite3.IntegrityError):rm.activar_puesto(s,20)
    assert stored(world,s)==before and s.inventario=={20:15715}
    assert not any(b'You used' in p for p in s.packets)


def use(s,slot):
    app.Servidor.__new__(app.Servidor).manejar(s,0x2e,None,None,'test',struct.pack('<I',slot))


def total(s,item):
    return sum(s.cantidades.get(k,1) for k,v in s.inventario.items() if v==item)


def test_newbie_box_grants_every_original_reward_and_preserves_data(world):
    s=world.player(items={20:81972,21:74136})
    use(s,20)
    assert 81972 not in s.inventario.values() and total(s,74136)==1
    assert {28866,71987,71988,81974,82004,81999,81973,52201}<=set(s.inventario.values())
    assert stored(world,s)['custom_field']=='preserve me'
    assert any(b'You received' in p for p in s.packets)


def test_full_bundle_failure_keeps_every_item_and_retry_succeeds(world,monkeypatch):
    s=world.player(items={20:81972})
    snapshot=copy.deepcopy(stored(world,s))
    monkeypatch.setattr(app,'_tope_bolsa',lambda bag:22)
    use(s,20)
    assert s.inventario=={20:81972} and stored(world,s)==snapshot
    monkeypatch.setattr(app,'_tope_bolsa',lambda bag:120)
    use(s,20)
    assert total(s,81974)==1 and total(s,71987)==1


def test_database_failure_rolls_back_whole_bundle_and_session(world):
    s=world.player(items={20:81972});before=copy.deepcopy(stored(world,s))
    with sqlite3.connect(world.db) as con:
        con.execute("CREATE TRIGGER fail_bundle BEFORE UPDATE ON personajes BEGIN SELECT RAISE(ABORT,'test'); END")
    with pytest.raises(sqlite3.IntegrityError):rm.usar(s,20)
    assert s.inventario=={20:81972} and stored(world,s)==before


def test_285_and_295_bags_have_level_gates_and_give_all_stones(world):
    s=world.player(level=280,items={20:81974})
    use(s,20)
    assert s.inventario=={20:81974}
    s.personaje.nivel=285;world.save(s);use(s,20)
    assert total(s,71989)==total(s,71990)==total(s,81975)==1
    slot=next(k for k,v in s.inventario.items() if v==81975)
    use(s,slot);assert total(s,81975)==1 and not total(s,81997)
    s.personaje.nivel=295;world.save(s);use(s,slot)
    assert total(s,81997)==total(s,81998)==total(s,81978)==1
    assert total(s,25832)==40


def test_newbie_timed_boosts_have_real_deadlines_and_upper_level_bound(world):
    s=world.player(level=301,items={20:81999})
    use(s,20)
    for item in (82000,82001,82002,82003):
        slot=next(k for k,v in s.inventario.items() if v==item)
        assert s.personaje.mejoras[slot]['mall_fin']==world.now[0]+60*86400
        assert s.personaje.mejoras[slot]['mall_item']==item
        before=copy.deepcopy(stored(world,s));use(s,slot)
        assert stored(world,s)==before and not s.personaje.buffs


def test_original_random_weights_are_not_uniform_or_entire_bundle(world,monkeypatch):
    s=world.player(items={20:82660})
    def choose(rows,*,weights,k):
        assert k==1 and len(rows)==18 and weights[:5]==[2,2,10,20,40]
        assert sum(weights)==10000
        return [rows[2]]
    monkeypatch.setattr(rm.random,'choices',choose)
    use(s,20)
    assert total(s,82665)==20 and len(s.inventario)==1 and not total(s,82661)


def test_original_fixed_bag_with_bag_in_its_name_is_not_random(world):
    s=world.player(items={20:82005});use(s,20)
    assert all(total(s,item)==2 for item in range(82006,82012))


def test_native_gear_menu_exposes_cn_box_exchange(world):
    # 2026-11-23: menu oficial CN del 产包兑换员 (raiz 511139, captura del
    # mundo_014731): 我要兑换 -> 欢庆新生 -> 装备与装扮礼盒 = grupo 400.
    s=world.player(items={20:52192});s.cantidades[20]=2;world.save(s)
    s.personaje.stage=41
    s.personaje.tile_x,s.personaje.tile_y=170,93
    click(s,406)
    assert mid(s)==505825
    answer(s,0)                     # 我要兑换
    assert [mid for mid,_ in s.dlg_mapa['opciones']]==[511139,517277,5366,5368]
    answer(s,0)                     # 欢庆新生 - 天使突破礼盒
    assert [mid for mid,_ in s.dlg_mapa['opciones']]==[510044,509143,509144,5020]
    answer(s,0)                     # 装备与装扮礼盒
    assert s._lyceum_exchange==400 and struct.pack('<HI',0x151,400) in s.packets
    app.Servidor.__new__(app.Servidor).manejar(s,0x160,None,None,'test',struct.pack('<II',20849,1))
    assert total(s,52192)==1 and total(s,52225)==1
    assert rm.canjear(s,20849,1) and total(s,52225)==2


def test_latest_fashion_menu_and_exchange_require_nearby_npc(world):
    # 2026/11/22: arbol desde spmsg.xml, pagina 1 = 湛蓝祭典(715)+魅影舞者(716).
    s=world.player(items={20:84004});s.personaje.stage=41
    s.personaje.tile_x,s.personaje.tile_y=158,91
    click(s,71410003);assert mid(s)==504816
    answer(s,0)
    assert s._lyceum_exchange==715 and struct.pack('<HI',0x151,715) in s.packets
    s.personaje.tile_x=200
    assert rm.canjear(s,34948,1) and total(s,84004)==1
    s.personaje.tile_x=158
    assert rm.canjear(s,34948,1) and total(s,83989)==1 and not total(s,84004)


def test_latest_gear_full_backpack_never_consumes_voucher(world,monkeypatch):
    # Bolsa llena: el material sobra una unidad (la casilla sigue ocupada) y no
    # hay hueco para el premio -> se rechaza entero, sin consumir nada.
    s=world.player(items={20:52192});s.cantidades[20]=2;s.personaje.stage=41
    s.personaje.tile_x,s.personaje.tile_y=170,93
    click(s,406);answer(s,0);answer(s,0);answer(s,0)
    assert s._lyceum_exchange==400
    monkeypatch.setattr(app,'_tope_bolsa',lambda bag:20)
    before=copy.deepcopy(stored(world,s))
    assert rm.canjear(s,20849,1)
    assert stored(world,s)==before and s.inventario=={20:52192}
    assert s.cantidades[20]==2


def test_atomic_reward_stacking_splits_at_999_without_metadata_loss(world):
    s=world.player(items={20:52201,21:8101});s.cantidades[21]=950;world.save(s)
    use(s,20)
    assert total(s,8101)==1150
    assert sorted(s.cantidades[k] for k,v in s.inventario.items() if v==8101)==[151,999]


def test_actual_newbie_boosts_are_reusable_apply_rates_and_expire(world,monkeypatch):
    import configuracion as cfg
    import lyceum_services as ly
    s=world.player(level=300,items={20:82000,21:82001,22:82002,23:82003})
    monkeypatch.setattr(app,'_stats_ses',lambda s:b'')
    monkeypatch.setattr(cfg,'es_fin_de_semana',lambda:False)
    for slot in range(20,24):use(s,slot)
    assert s.inventario=={20:82000,21:82001,22:82002,23:82003}
    assert cfg.multiplicador_exp(s.personaje.buffs)==cfg.TASA_EXP_BASE+4
    assert cfg.multiplicador_skill_exp(s.personaje.buffs)==cfg.TASA_SKILL_EXP_BASE+4
    assert ly.bono(s.personaje.buffs,'recoleccion_pct')==50
    assert ly.bono(s.personaje.buffs,'fabricacion_pct')==50
    assert all(v['persist_death'] for v in s.personaje.buffs.values())
    assert all(v['fin']==world.now[0]+1800 for v in s.personaje.buffs.values())


def test_mall_purchase_cabinet_claim_are_persisted(world):
    s=world.player()
    product=next(r for r in mall.disponibles() if r['item']==2020)
    assert product['price']==3 and product['quantity']==1
    ident,target=mall.comprar(s,product['id'])
    assert target==s.usuario and mall.saldo(s.usuario)==999997
    mall.retirar(s,ident)
    assert 2020 in s.inventario.values()
    assert set(map(int,stored(world,s)['inventario'].values()))==set(s.inventario.values())


def test_recent_catalog_serves_the_official_capture_with_provenance():
    rows={r['id']:r for r in mall.disponibles()}
    # 2026/11/22 抓包：目录=官方实时目录，全部行带抓包来源。旧目录的补充商品
    # （金牛座职业福袋 80489..80495、新手礼盒 81972）不再上架——官方有自己的
    # 福袋（64901..），81972 的开盒行为仍按背包道具保留；旧目录备份在
    # data/backups/item_mall.pre-captura-cn-*.json。注意同一个道具可以对应
    # 多个商品行（如速行卷轴 1 个 3 AG 和 10 个 30 AG），锚点按商品 id 查。
    assert all(r['price_source']=='captura CN 2026-11-22' for r in rows.values())
    assert (rows[1]['item'],rows[1]['price'],rows[1]['category'])==(29,300,11)
    assert (rows[52]['item'],rows[52]['price'],rows[52]['category'])==(2020,3,13)
    assert not {r['item'] for r in rows.values()} & {81972,80489,80490,80491,80492,80493,80494,80495}
    assert not {r['item'] for r in rows.values()} & {82270,82408,82660,12876,12877}


def test_lyceum_has_astral_party_chatbubble_and_fashionable_npcs(world):
    spawns = rm.poblar(41)
    # NPCs must be spawned in stage 41
    names = {s['nombre']: s for s in rm.datos()['npcs']}
    for name in ('Astral Angel', 'Party Angel', 'Chat Bubble Exchange', 'Fashionable'):
        assert name in names
    s = world.player()
    s.personaje.stage = 41
    # Astral Angel dialogue and Star Key exchange
    s.personaje.tile_x, s.personaje.tile_y = 177, 100
    click(s, 71410005); assert mid(s) == 514506
    answer(s, 1); assert s._lyceum_exchange == 393
    # Chat Bubble Exchange dialogue and groups 559, 570
    s.personaje.tile_x, s.personaje.tile_y = 151, 87
    click(s, 71410007); assert mid(s) == 516360
    answer(s, 1); assert mid(s) == 516365
    answer(s, 0); assert s._lyceum_exchange == 559
    click(s, 71410007); answer(s, 1); answer(s, 1); assert s._lyceum_exchange == 570
