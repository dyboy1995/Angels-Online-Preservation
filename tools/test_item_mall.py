"""Native mall packets; temporary accounts, no paid currency or live stock.

2026/11/22 商城重构（第二次）：目录 = 官方 CN 服务器实时抓包（tools/extraer_mall_cn.py
解包 logs/proxy 的世界服会话，tools/actualizar_mall_cn.py 重建 item_mall.json）。
官方对 0x012D 的应答是两个 0x005F（0x01 清表 1052 行 + 0x04 补充 182 行）+
0x0062 + 0x0061；目录相关用例按抓包口径重写。购物/仓库/赠礼流程用例不变——
官方目录里商品 52 恰好也是速行卷轴（2020，3 AG），样例常量沿用。
"""
import copy
import struct
import sqlite3

import pytest
from test_competiciones import world,stored
import app
import item_mall as mall

# CN 官方目录里的固定样例商品：速行卷轴（永久，无买就送/不可赠送限制）。
PRODUCTO_MUESTRA = 52
ITEM_MUESTRA = 2020
PRECIO_MUESTRA = 3
# 限时样例由目录里第一个 flags&8 的商品动态选取（当前为 64：怪物气息 24h）。

_CLIENTE = None


def client_items():
    """CN 客户端 item 表（本次测试会话内只读一次 pak）。"""
    global _CLIENTE
    if _CLIENTE is None:
        from build_item_catalog_zh_cn import read_client_items, default_client, looks_chinese
        _CLIENTE = (read_client_items(default_client()), looks_chinese)
    return _CLIENTE


def dispatch(s,op,body=b''):
    app.Servidor.__new__(app.Servidor).manejar(s,op,None,None,'test',body)


def test_catalog_is_the_cn_official_server_capture():
    data=mall.datos()
    assert len(data['rows'])==1234 and data['historical_rows']==1075
    assert data['purchases_enabled']
    assert data['source'].startswith('Captura del servidor oficial CN')
    assert {r['batch'] for r in data['rows']}=={1,2}
    # 抓包里实际出现的分类：0x01 批次 11..35；40 号页签只在 0x04 批次出现
    assert {r['category'] for r in data['rows']} >= {11,12,13,16,17,19,22,23,24,25,27,28,29,30,31,32,33,34,35}
    assert {r['category'] for r in data['rows']} <= set(range(11,20))|set(range(22,41))
    assert {r['category'] for r in data['rows'] if r['batch']==2}=={11,16,17,19,23,24,25,27,28,29,30,31,35,40}


def test_catalog_items_all_exist_and_display_chinese_in_the_cn_client():
    rows=mall.datos()['rows'];ids={r['item'] for r in rows}
    # TW 采集目录里 CN 客户端无法显示的道具不再出现：
    # 82270/82408/82660/82872 客户端没有，12876/12877 是未翻译英文行（Dragon EggLucky Bag），
    # 37930/42475 等 XXの卵 是日文残留行。
    assert not ids.intersection({82270,82408,82660,82872,12876,12877,
        37930,42475,44540,47490,48604,52642,55103,63229,74434,81414,
        81425,81426,82599,82000,82001,82002,82003,*range(9407,9417),14487,14488})
    client,looks_chinese=client_items()
    for item in ids:
        entry=client.get(str(item))
        assert entry is not None,item
        assert looks_chinese(entry[1].get('基本名稱') or ''),item


def test_rows_carry_the_official_capture_provenance():
    rows=mall.datos()['rows']
    assert all(r.get('price_source')=='captura CN 2026-11-22' for r in rows)
    # 抓包锚点行：商品 1 = 角色卡（cat 11，300 AG，数量 1）
    ancla=next(r for r in rows if r['id']==1)
    assert (ancla['item'],ancla['category'],ancla['quantity'],ancla['price'])==(29,11,1,300)
    # 官方自己的福袋（苑能剑士宝袋，0x01 批次）与 0x04 批次的分类 40
    assert {r['category'] for r in rows if r['item']==64901}=={23}
    assert {r['item'] for r in rows if r['category']==40}=={74226,74220}


AHORA_CAPTURA=1_794_000_000   # 抓包时刻附近；必须早于最早的 end（2611231930 = 2026-11-23 19:30）


def test_catalog_wire_matches_native_two_batches_and_57_byte_records():
    packets=mall.catalogo(now=AHORA_CAPTURA)
    assert [struct.unpack_from('<H',p,0)[0] for p in packets]==[0x005F]*len(packets)
    assert [p[2] for p in packets]==[0x01,0x04]
    counts=[struct.unpack_from('<I',p,3)[0] for p in packets]
    assert counts==[1052,182]
    filas=mall.disponibles(AHORA_CAPTURA)
    assert len(filas)==sum(counts)==1234
    i=0
    for p,count in zip(packets,counts):
        assert len(p)==7+57*count and 7+57*count<=65500
        for j in range(count):
            r=filas[i];i+=1
            data=struct.unpack_from('<9I11siIH',p,7+57*j)
            assert data[:2]==(r['id'],r['item'])
            assert data[4:7]==(r['category'],r['quantity'],r['price'])
            assert len(data[9])==11 and data[9][-1]==0
    # Regresion 2026-11-22: cada mensaje debe caber en SU PROPIO frame (el
    # largo de frame es u16); enviar() con todas las tandas juntas envolvio
    # el largo y el cliente se cayo al abrir el Mall.
    from framing import build_frame, pack_submessages
    for p in packets:
        assert len(build_frame(pack_submessages([p]),1))<=65535


def test_top_sale_serves_the_official_capture_order_untouched_by_purchases(world):
    s=world.player()
    ids_antes=[r['id'] for r in mall.disponibles() if r['category']==22]
    assert len(ids_antes)==4
    mall.comprar(s,ids_antes[0])
    # 官方抓包的 Top Sale 顺序不被本地购买记录重排
    assert [r['id'] for r in mall.disponibles() if r['category']==22]==ids_antes


def test_open_replies_with_two_catalogs_balance_then_cabinet(world):
    s=world.player();before=copy.deepcopy(stored(world,s))
    dispatch(s,0x012D)
    assert [p[:2] for p in s.packets]==[b'\x5f\0',b'\x5f\0',b'\x62\0',b'\x61\0']
    assert s.packets[-1]==struct.pack('<HB',0x61,0)
    assert s.packets[-2]==struct.pack('<HI',0x62,1000000)
    assert stored(world,s)==before


@pytest.mark.parametrize('opcode',[0x012B,0x012C])
def test_invalid_buy_gift_requests_never_charge_or_create_items(world,opcode):
    s=world.player();before=copy.deepcopy(stored(world,s))
    dispatch(s,opcode,struct.pack('<IB',0xffffffff,0))
    assert stored(world,s)==before and not s.inventario
    assert mall.saldo(s.usuario)==1000000


@pytest.mark.parametrize('command',[20,21,22])
def test_cabinet_requests_do_not_fall_into_inventory_split(world,command):
    s=world.player(items={20:74136});before=copy.deepcopy(stored(world,s))
    dispatch(s,0x002F,struct.pack('<BII',command,20,1))
    assert stored(world,s)==before and s.inventario=={20:74136}


def test_expired_historical_promotions_are_not_listed(monkeypatch):
    expired=[dict(mall.datos()['rows'][0],end='1301010000')]
    monkeypatch.setattr(mall,'datos',lambda:{'rows':expired})
    active={r['id'] for r in mall.disponibles(2_000_000_000)}
    assert all(r['id'] not in active for r in expired)


def receipt(w,s):
    with sqlite3.connect(w.db) as con:
        return con.execute('SELECT id,item,cantidad FROM item_mall_cabinet WHERE usuario=? ORDER BY id',(s.usuario,)).fetchall()


def test_native_purchase_cabinet_claim_and_duplicate_claim(world):
    s=world.player()
    dispatch(s,0x012B,struct.pack('<IB',PRODUCTO_MUESTRA,0))
    assert mall.saldo(s.usuario)==1000000-PRECIO_MUESTRA and not s.inventario
    rows=receipt(world,s);assert len(rows)==1 and rows[0][1:]==(ITEM_MUESTRA,1)
    dispatch(s,0x002F,struct.pack('<BII',22,rows[0][0],0xffffffff))
    assert ITEM_MUESTRA in s.inventario.values() and receipt(world,s)==[]
    saved=copy.deepcopy(stored(world,s))
    dispatch(s,0x002F,struct.pack('<BII',22,rows[0][0],0xffffffff))
    assert stored(world,s)==saved and mall.saldo(s.usuario)==999997


def test_gift_is_charged_to_sender_and_claimed_only_by_receiver(world):
    a,b,c=world.player(),world.player(),world.player()
    body=struct.pack('<I17s',PRODUCTO_MUESTRA,b.personaje.nombre.encode())
    dispatch(a,0x012C,body)
    rows=receipt(world,b)
    assert len(rows)==1 and mall.saldo(a.usuario)==999997 and mall.saldo(b.usuario)==1000000
    with pytest.raises(mall.Rechazo):mall.retirar(c,rows[0][0])
    assert receipt(world,b)==rows
    mall.retirar(b,rows[0][0])
    assert ITEM_MUESTRA in b.inventario.values() and not a.inventario and not c.inventario


def test_no_funds_or_missing_recipient_never_creates_delivery(world):
    s=world.player();mall.saldo(s.usuario)
    with sqlite3.connect(world.db) as con:con.execute('UPDATE item_mall_wallet SET ag=1')
    with pytest.raises(mall.Rechazo):mall.comprar(s,PRODUCTO_MUESTRA)
    assert mall.saldo(s.usuario)==1 and not receipt(world,s)
    with pytest.raises(mall.Rechazo):mall.comprar(s,PRODUCTO_MUESTRA,'MissingPlayer')
    assert mall.saldo(s.usuario)==1


def test_backfill_and_new_account_trigger_grant_once_not_on_login_or_new_character(world):
    s=world.player()
    with sqlite3.connect(world.db) as con:
        con.execute('CREATE TABLE IF NOT EXISTS cuentas(usuario TEXT PRIMARY KEY,password TEXT)')
        con.execute('INSERT INTO cuentas VALUES(?,?)',(s.usuario,''))
        assert mall.inicializar_cuentas(con)==1
        assert mall.inicializar_cuentas(con)==0
        con.execute("INSERT INTO cuentas VALUES('future','')")
    assert mall.saldo('future')==1000000
    assert mall.saldo(s.usuario.upper())==1000000
    mall.comprar(s,PRODUCTO_MUESTRA)
    with sqlite3.connect(world.db) as con:
        assert mall.inicializar_cuentas(con)==0
        assert con.execute("SELECT COUNT(*) FROM item_mall_movimientos WHERE motivo='initial'").fetchone()[0]==2
    assert mall.saldo(s.usuario)==999997
    other=world.player();other.usuario=s.usuario
    assert mall.saldo(other.usuario)==999997  # same account, different character


def test_full_bag_and_sql_failure_leave_entire_delivery_pending(world,monkeypatch):
    s=world.player(items={20:74136})
    ident,_=mall.comprar(s,PRODUCTO_MUESTRA)
    monkeypatch.setattr(app,'_tope_bolsa',lambda bag:20)
    before=copy.deepcopy(stored(world,s))
    with pytest.raises(mall.Rechazo):mall.retirar(s,ident)
    assert stored(world,s)==before and receipt(world,s)
    monkeypatch.setattr(app,'_tope_bolsa',lambda bag:40)
    with sqlite3.connect(world.db) as con:
        con.execute("CREATE TRIGGER fail_claim BEFORE DELETE ON item_mall_cabinet BEGIN SELECT RAISE(ABORT,'test failure'); END")
    with pytest.raises(sqlite3.IntegrityError):mall.retirar(s,ident)
    assert stored(world,s)==before and s.inventario=={20:74136} and receipt(world,s)


def test_purchase_sql_failure_rolls_back_gold_and_delivery(world):
    s=world.player();mall.saldo(s.usuario)
    with sqlite3.connect(world.db) as con:
        con.execute("CREATE TRIGGER fail_purchase BEFORE INSERT ON item_mall_cabinet BEGIN SELECT RAISE(ABORT,'test failure'); END")
    with pytest.raises(sqlite3.IntegrityError):mall.comprar(s,PRODUCTO_MUESTRA)
    assert mall.saldo(s.usuario)==1000000 and not receipt(world,s)


def test_cabinet_wire_is_native_33_byte_record(world):
    s=world.player();ident,_=mall.comprar(s,PRODUCTO_MUESTRA)
    packet=mall.almacen(s.usuario)
    assert len(packet)==36 and packet[:3]==b'\x61\0\x01'
    assert struct.unpack_from('<IIHI',packet,3)==(ident,ITEM_MUESTRA,1,PRECIO_MUESTRA)


def test_timed_delivery_preserves_deadline_through_save_move_and_expiry(world):
    import cuentas,inventario
    s=world.player()
    row=next(r for r in mall.disponibles()
             if r['duration'] and r['flags']&8 and not r['flags']&(0x20|0x200))
    ident,_=mall.comprar(s,row['id']);mall.retirar(s,ident)
    slot=next(iter(s.inventario));meta=s.personaje.mejoras[slot].copy()
    assert meta['mall_item']==row['item'] and meta['mall_fin']==world.now[0]+row['duration']*60
    cuentas.guardar_inventario(s.usuario,s.personaje.char_id,s.inventario,s.cantidades,s.personaje.mejoras)
    assert stored(world,s)['mejoras'][str(slot)]==meta
    pkt=inventario.actualizar_ranuras(s.personaje.char_id,[(slot,row['item'],s.cantidades[slot],None)],mejoras=s.personaje.mejoras)
    assert struct.unpack_from('<I',pkt,6+47)[0]==int(meta['mall_fin'])
    world.now[0]=meta['mall_fin']+1
    mall.caducados(s)
    assert not s.inventario and not s.personaje.mejoras


def test_product_ids_fit_the_client_table():
    # El 0x005F del cliente (REA FUN_0061f700) descarta id >= 40001 y deja de
    # avanzar: con los de Taiwan en 50000+ no salia ninguno.
    ids=[r['id'] for r in mall.datos()['rows']]
    assert all(0<i<40001 for i in ids) and len(ids)==len(set(ids))
