"""Big5 recipe-book compatibility for the Simplified Chinese client."""
import struct

from test_competiciones import world, stored
import app
import house_services as hs
import production_sites as sites


SCREENSHOT_RECIPE_BOOKS = (
    1086, 1087, 1088, 3136, 3154, 1089, 1090, 1091, 1092, 1093,
    3172, 3190, 1094, 1095, 1096, 1097, 1098, 1099, 3137, 3155,
    1100, 1101, 1102, 1103, 1104, 3173, 3191,
)


def _use(session, slot):
    app.Servidor.__new__(app.Servidor).manejar(
        session, 0x2E, None, None, 'test', struct.pack('<BI', slot, 0))


def test_recipe_book_tables_use_the_installed_big5_data():
    rows = hs.xml_rows('item.xml', include_big5=True)
    assert rows[1086]['\u7269\u54c1\u985e\u5225'] == '\u914d\u65b9'
    assert rows[1086]['\u52d5\u614b\u8cc7\u65991'] == '175'
    plans = sites.plans()
    assert {ident: plans.get(ident) for ident in SCREENSHOT_RECIPE_BOOKS} == {
        1086: 175, 1087: 176, 1088: 177, 3136: 407, 3154: 425,
        1089: 178, 1090: 179, 1091: 180, 1092: 181, 1093: 182,
        3172: 443, 3190: 461, 1094: 183, 1095: 184, 1096: 185,
        1097: 186, 1098: 187, 1099: 188, 3137: 408, 3155: 426,
        1100: 189, 1101: 190, 1102: 191, 1103: 192, 1104: 193,
        3173: 444, 3191: 462,
    }
    recipe = hs.recipe(175)
    assert recipe['\u6280\u80fd1'] == '28'
    assert recipe['\u7b49\u7d1a1'] == '1'


def test_cn_recipe_book_is_learned_persisted_and_consumed(world):
    session = world.player(items={21: 1086})
    character = session.personaje
    character.habilidades = [(28, 85, 0)]
    session.cantidades[21] = 1
    world.save(session)

    _use(session, 21)

    assert 21 not in session.inventario
    assert 21 not in session.cantidades
    assert character.recetas == [175]
    assert stored(world, session)['recetas'] == [175]
    assert sites.learned_packet(character, 175) in session.packets
    assert any(b'Production recipe learned.' in packet for packet in session.packets)


def test_cn_recipe_book_is_not_consumed_when_already_known(world):
    session = world.player(items={21: 1086})
    character = session.personaje
    character.habilidades = [(28, 85, 0)]
    character.recetas = [175]
    session.cantidades[21] = 1
    world.save(session)
    before = stored(world, session)

    _use(session, 21)

    assert session.inventario == {21: 1086}
    assert session.cantidades == {21: 1}
    assert character.recetas == [175]
    assert stored(world, session) == before
    assert any(b'You already know this production recipe.' in packet
               for packet in session.packets)


def test_cn_recipe_book_is_not_consumed_without_the_required_skill(world):
    session = world.player(items={21: 1086})
    character = session.personaje
    character.habilidades = []
    session.cantidades[21] = 1
    world.save(session)
    before = stored(world, session)

    _use(session, 21)

    assert session.inventario == {21: 1086}
    assert session.cantidades == {21: 1}
    assert character.recetas == []
    assert stored(world, session) == before
    assert any(b'Your production skill level is insufficient.' in packet
               for packet in session.packets)
