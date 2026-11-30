"""Cupid checkpoint persistence and the native Angel Wings tooltip (isolated SQL)."""
import copy
import struct

import pytest

from test_competiciones import world, stored  # noqa: F401
import app
import cuentas
import dialogos
import login
import seguridad_comercio as security


@pytest.fixture(autouse=True)
def cn_profile(monkeypatch):
    monkeypatch.setenv('AO_CLIENT_PROTOCOL', security.CN_PROFILE)


def set_checkpoint(s):
    # The same NPC/menu choice as the user's capture: Cupid 33, option 11.
    app.Servidor.manejar(None, s, 0x0005, None, None, 'test',
                        struct.pack('<IH', 33, 0))
    app.Servidor.manejar(None, s, 0x000B, None,
                        {'valor': dialogos.PRIMERA_OPCION + 1}, 'test')


def checkpoint_updates(s):
    return [p for p in s.packets if p[:2] == b'\x1d\x00'
            and len(p) == 16 and p[6:8] == b'\x01\x0e']


def test_cupid_saves_and_pushes_checkpoint_without_resetting_inventory(world):
    s = world.player(items={2: 26, 20: 1905, 21: 3694})
    s.personaje.stage = 41
    s.personaje.tile_x, s.personaje.tile_y = 156, 77
    s.cantidades[20] = 10
    s.personaje.travel_mark = dict(stage=7, x=83, y=136)
    before_items = copy.deepcopy((s.inventario, s.cantidades))

    set_checkpoint(s)

    assert stored(world, s)['checkpoint'] == dict(stage=41, tile=[156, 77])
    assert stored(world, s)['custom_field'] == 'preserve me'
    assert (s.personaje.checkpoint_stage, s.personaje.checkpoint_x,
            s.personaje.checkpoint_y) == (41, 156, 77)
    assert checkpoint_updates(s) == [
        struct.pack('<HIBBII', 0x001D, s.personaje.entity_id, 1, 14, 41, 0)]
    assert (s.inventario, s.cantidades) == before_items
    assert s.personaje.travel_mark == dict(stage=7, x=83, y=136)
    assert not any(p[:2] in (b'\x02\x00', b'\x1a\x00', b'\x0c\x00')
                   for p in s.packets)
    assert any(p[:2] == b'\x12\x00' and struct.unpack_from('<I', p, 2)[0] == 5751
               for p in s.packets)


def test_repeated_checkpoint_choice_sends_latest_saved_point(world):
    s = world.player(items={20: 1905})
    s.personaje.stage = 41
    s.personaje.tile_x, s.personaje.tile_y = 156, 78
    set_checkpoint(s)
    s.personaje.tile_y = 77
    set_checkpoint(s)
    assert len(checkpoint_updates(s)) == 2
    assert stored(world, s)['checkpoint'] == dict(stage=41, tile=[156, 77])


@pytest.mark.parametrize('checkpoint_stage', [0, 3, 41])
def test_login_scene_and_refresh_keep_checkpoint_separate_from_map_and_mark(world, checkpoint_stage):
    cuentas._init_db()
    s = world.player()
    p = s.personaje
    p.stage = 26
    p.checkpoint_stage = checkpoint_stage
    p.travel_mark = dict(stage=7, x=83, y=136)
    packets = [login.ficha_actual(p)]
    packets += [q for q in login.secuencia(p) if q[:2] == b'\x02\x00']
    assert len(packets) == 2
    for packet in packets:
        assert len(packet) == 0x1819
        assert struct.unpack_from('<I', packet, 0x1755)[0] == checkpoint_stage
        assert struct.unpack_from('<I', packet, 0x1773)[0] == 26
        assert struct.unpack_from('<IHH', packet, 0x1763) == (7, 83, 136)


def test_reloaded_existing_checkpoint_is_sent_without_setting_it_again(world):
    s = world.player()
    cuentas.guardar_checkpoint(s.usuario, s.personaje.char_id, 41, 156, 77)
    saved = stored(world, s)
    saved.update(char_id=s.personaje.char_id, ranura=0, barra=[], quests=[],
                 stage_id=3)
    reloaded = cuentas.personaje_de({'personajes': [saved]})
    packet = login.ficha_actual(reloaded)
    assert (reloaded.checkpoint_stage, reloaded.checkpoint_x,
            reloaded.checkpoint_y) == (41, 156, 77)
    assert struct.unpack_from('<I', packet, 0x1755)[0] == 41
    assert struct.unpack_from('<I', packet, 0x1773)[0] == 3


def test_other_profiles_keep_existing_packets_and_cupid_persistence(world, monkeypatch):
    monkeypatch.setenv('AO_CLIENT_PROTOCOL', 'igg')
    s = world.player()
    s.personaje.stage = 41
    s.personaje.tile_x, s.personaje.tile_y = 156, 77
    set_checkpoint(s)
    assert stored(world, s)['checkpoint'] == dict(stage=41, tile=[156, 77])
    assert not checkpoint_updates(s)
