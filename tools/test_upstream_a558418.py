"""Upstream a558418: item wire formats, skill EXP, and mercenary targeting.

Run with AO_DATOS pointing to a temporary directory before importing app.
The AI selector is compiled from the actual nested coroutine, without starting
the world server, timers, a game client, or any account session.
"""
import ast
import copy
import pathlib
import struct
from types import SimpleNamespace

import pytest

from test_competiciones import world, stored
import app
import clases
import holy_battlefield
import inventario
import travel_items


@pytest.fixture(params=['cn-8.6.5.7', 'igg'])
def profile(request, monkeypatch):
    monkeypatch.setenv('AO_CLIENT_PROTOCOL', request.param)
    monkeypatch.setenv('AO_LOCALE', 'zh_CN' if request.param.startswith('cn-') else 'en')
    return request.param


def use(session, body):
    app.Servidor.__new__(app.Servidor).manejar(
        session, 0x002E, None, None, 'offline-test', body)


def item_body(size, slot, target):
    if size == 4:
        return struct.pack('<I', slot)
    if size == 'legacy5':
        return struct.pack('<IB', slot, 0)
    prefix = struct.pack('<BI' if size in (5, 13) else '<II', slot, target)
    return prefix + (b'\x12\x34\x56\x78\x9a\xbc\xde\xf0' if size in (13, 16) else b'')


@pytest.mark.parametrize('size,slot', [(4, 20), (5, 20), (8, 300),
                                      (13, 20), (16, 300), ('legacy5', 300)])
@pytest.mark.parametrize('target', [0, 30])
def test_item_prefix_keeps_slot_and_target(world, profile, monkeypatch, size, slot, target):
    session = world.player(items={slot: 12772})
    seen = []
    monkeypatch.setattr(travel_items, 'usar', lambda s, r, t: seen.append((r, t)) or True)
    use(session, item_body(size, slot, target))
    expected_target = None if size in (4, 'legacy5') or target == 0 else target
    assert seen == [(slot, expected_target)]
    assert session.inventario == {slot: 12772}


@pytest.mark.parametrize('size', [5, 8, 13, 16])
@pytest.mark.parametrize('skill', [30, 31])
def test_voucher_consumes_once_syncs_exp_and_persists_correct_branch(
        world, profile, monkeypatch, size, skill):
    session = world.player(level=20, items={20: 12772})
    session.personaje.habilidades = [(30, 5, 7), (31, 5, 7), (32, 5, 7)]
    session.cantidades[20] = 2
    world.save(session)
    assert inventario.vale_de_exp(12772) == (inventario.VALE_HABILIDAD, 50)
    monkeypatch.setattr(clases, 'exp_requerida_skill', lambda *args: 10)
    use(session, item_body(size, 20, skill))
    expected = [(sid, 10, 7) if sid == skill else (sid, 5, 7) for sid in (30, 31, 32)]
    assert session.personaje.habilidades == expected
    assert session.cantidades[20] == 1
    assert stored(world, session)['habilidades'] == [list(row) for row in expected]
    assert stored(world, session)['custom_field'] == 'preserve me'
    assert session.packets.count(struct.pack(
        '<HIBBII', 0x001D, session.personaje.entity_id, 1, 0, skill, 7)) == 1


@pytest.mark.parametrize('size', [5, 8, 13, 16])
@pytest.mark.parametrize('skill', [0, 29])
def test_voucher_without_owned_branch_never_consumes(world, profile, size, skill):
    session = world.player(items={20: 12772})
    session.personaje.habilidades = [(30, 5, 7)]
    session.cantidades[20] = 2
    world.save(session)
    before = copy.deepcopy(stored(world, session))
    use(session, item_body(size, 20, skill))
    assert session.cantidades[20] == 2
    assert session.personaje.habilidades == [(30, 5, 7)]
    assert stored(world, session) == before


@pytest.fixture(scope='module')
def select_target():
    tree = ast.parse((pathlib.Path(app.__file__)).read_text(encoding='utf-8'))
    ai = next(n for n in ast.walk(tree) if isinstance(n, ast.AsyncFunctionDef)
              and n.name == '_ia_monstruos')
    loop = next(n for n in ast.walk(ai) if isinstance(n, ast.For)
                and isinstance(n.target, ast.Tuple)
                and [v.id for v in n.target.elts] == ['inv_key', 'inv'])
    active = loop.body[0].orelse
    start = next(i for i, n in enumerate(active) if isinstance(n, ast.Assign)
                 and isinstance(n.targets[0], ast.Name) and n.targets[0].id == 'targ')
    stop = next(i for i, n in enumerate(active) if isinstance(n, ast.If)
                and isinstance(n.test, ast.Name) and n.test.id == 'targ')
    fn = ast.parse('def select(ses, p, inv):\n    pass\n').body[0]
    fn.body = copy.deepcopy(active[start:stop]) + [ast.Return(value=ast.Name(id='targ', ctx=ast.Load()))]
    module = ast.fix_missing_locations(ast.Module(body=[fn], type_ignores=[]))
    namespace = {}
    exec(compile(module, app.__file__, 'exec'), namespace)
    return namespace['select']


def monster(x, y=50, **extra):
    return SimpleNamespace(tile_x=x, tile_y=y, vivo=extra.get('vivo', True),
                           hp=extra.get('hp', 100), encantado=extra.get('encantado', False))


def scenario(monsters, **extra):
    player = SimpleNamespace(tile_x=50, tile_y=50, stage=1)
    session = SimpleNamespace(personaje=player, monstruos=dict(enumerate(monsters)))
    summon = dict(es_mercenario=True, move_speed=50, tile_x=50, tile_y=50,
                  objetivo=None, atk_range=1)
    summon.update(extra)
    return session, player, summon


def test_mercenary_selects_nearest_eligible_enemy_not_insertion_order(select_target, monkeypatch):
    near, far, friendly = monster(53), monster(59), monster(51)
    monkeypatch.setattr(holy_battlefield, 'puede_atacar', lambda s, m: m is not friendly)
    args = scenario([far, friendly, monster(51, vivo=False), monster(51, hp=0),
                     monster(51, encantado=True), monster(61), near])
    assert select_target(*args) is near
    assert args[2]['objetivo'] is near


@pytest.mark.parametrize('owner_dx,summon_x,expected',
                         [(10, 45, True), (11, 50, False), (10, 44, False)])
def test_mercenary_respects_both_distance_limits(select_target, owner_dx, summon_x, expected):
    target = monster(50 + owner_dx)
    args = scenario([target], tile_x=summon_x)
    assert select_target(*args) is (target if expected else None)


def test_mercenary_keeps_valid_target_and_replaces_charmed_target(select_target):
    old, near = monster(59), monster(51)
    args = scenario([near, old], objetivo=old)
    assert select_target(*args) is old
    old.encantado = True
    assert select_target(*args) is near


def test_mobile_summons_do_not_gain_mercenary_behavior_and_totems_keep_range(select_target):
    target = monster(53)
    assert select_target(*scenario([target], es_mercenario=False)) is None
    assert select_target(*scenario([target], es_mercenario=False, move_speed=0, atk_range=3)) is target
    assert select_target(*scenario([target], es_mercenario=False, move_speed=0, atk_range=2)) is None
