"""Chinese msg.xml loading and the Sea Farm quest offers."""
import pathlib
import struct
import sys
from types import SimpleNamespace

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'server'))
import app
import dialogos
import login


@pytest.fixture(autouse=True)
def clear_dialogue_cache():
    dialogos.recargar_msg_dict()
    yield
    dialogos.recargar_msg_dict()


@pytest.fixture
def cn_locale(monkeypatch):
    monkeypatch.setenv('AO_LOCALE', 'zh_CN')
    dialogos.recargar_msg_dict()


def _player(level=10):
    player = login.Personaje(nivel=level, stage=6, faction='Aurora')
    player.quests = []
    packets = []
    session = SimpleNamespace(
        personaje=player, inventario=player.inventario, cantidades={},
        rol='mundo', entity_id=player.entity_id, monstruos={}, usuario=None,
        muerto=False, oro=0, quest_kills={},
        enviar=lambda *pk: packets.extend(pk),
        enviar_inmediato=lambda *pk: packets.extend(pk),
    )
    return SimpleNamespace(session=session, player=player, packets=packets,
                           server=app.Servidor.__new__(app.Servidor))


def _click(world, entity):
    world.server.manejar(
        world.session, 0x0005, None, None, 'test',
        struct.pack('<IH', entity, 0))


def _choose(world, option_index=0):
    world.server.manejar(
        world.session, 0x000B, None,
        {'valor': dialogos.PRIMERA_OPCION + option_index}, 'test')


def _next(world):
    world.server.manejar(
        world.session, 0x000B, None, {'valor': 1}, 'test')


def _last_dialogue(world):
    for packet in reversed(world.packets):
        if packet[:2] == b'\x12\x00' and len(packet) >= 11:
            return packet
    raise AssertionError('No 0x0012 dialogue packet was sent')


def _message_and_options(packet):
    return (struct.unpack_from('<I', packet, 2)[0],
            dialogos.opciones_de(packet[2:]))


def _dialogue_ids(world):
    return [struct.unpack_from('<I', packet, 2)[0]
            for packet in world.packets
            if packet[:2] == b'\x12\x00' and len(packet) >= 6]


def test_simplified_chinese_loader_falls_back_from_missing_english(cn_locale):
    messages = dialogos._cargar_msg_dict()
    assert 20101 in messages and 20501 in messages
    assert '\u7a57\u6d77\u519c\u573a' in messages[20101]
    assert '\u519c\u573a\u7684\u5927\u53a8' in messages[20501]


def test_traditional_client_prefers_big5(monkeypatch):
    monkeypatch.setenv('AO_LOCALE', 'zh_TW')
    messages = dialogos._cargar_msg_dict()
    assert '\u7a57\u6d77\u8fb2\u5834' in messages[20101]


@pytest.mark.parametrize(
    'entity,npc,quest,opening,opening_options,proposal,proposal_options',
    [
        (121724, 'Spike Farmer', 201, 20101, [20102, 20103], 20105,
         [20106, 20107]),
        (121725, 'Farm Cook', 205, 20501, [20502, 20503], 20506,
         [20507, 20508]),
    ],
)
def test_sea_farm_npc_offers_quest_and_accepts_without_early_mutation(
        cn_locale, entity, npc, quest, opening, opening_options,
        proposal, proposal_options):
    world = _player()

    _click(world, entity)
    assert _message_and_options(_last_dialogue(world)) == (
        opening, opening_options)
    assert world.player.quests == []

    _choose(world)
    assert world.player.quests == []
    for _ in range(4):
        if _message_and_options(_last_dialogue(world)) == (
                proposal, proposal_options):
            break
        _next(world)
    assert _message_and_options(_last_dialogue(world)) == (
        proposal, proposal_options)
    assert world.player.quests == []

    _choose(world)
    assert (quest, 1) in world.player.quests


@pytest.mark.parametrize(
    'entity,quest,rejection',
    [(121724, 201, 20108), (121725, 205, 20512)],
)
def test_sea_farm_npc_uses_chinese_level_rejection(
        cn_locale, entity, quest, rejection):
    world = _player(level=5)

    _click(world, entity)

    assert _message_and_options(_last_dialogue(world)) == (rejection, [])
    assert world.player.quests == []


@pytest.mark.parametrize(
    'quest,progress,completed',
    [(206, 20606, [20607, 20609]), (207, 20706, [20707, 20709])],
)
def test_farm_cook_single_confirmation_quest_flow(
        cn_locale, quest, progress, completed):
    flow = dialogos.info_flujo_mision(quest)

    assert flow['intro'] == [quest * 100 + 1]
    assert flow['pregunta'] == quest * 100 + 2
    assert flow['ops_preg'] == [quest * 100 + 3, quest * 100 + 4]
    assert flow['propuesta'] == quest * 100 + 5
    assert flow['ops_prop'] == []
    assert flow['rechazo_nivel'] == quest * 100 + 8
    assert flow['exito'] is None
    assert flow['progreso'] == progress
    assert flow['completada'] == completed


def test_farm_cook_206_acceptance_does_not_send_level_warning(cn_locale):
    world = _player(level=19)
    world.player.quests = [(205, 999), (207, 999)]

    _click(world, 121725)
    assert _message_and_options(_last_dialogue(world)) == (20601, [])

    _next(world)
    assert _message_and_options(_last_dialogue(world)) == (
        20602, [20603, 20604])

    _choose(world, 0)
    assert _message_and_options(_last_dialogue(world)) == (20605, [])

    _next(world)
    assert (206, 1) in world.player.quests
    assert 20608 not in _dialogue_ids(world)


def test_farm_cook_206_rejects_level_five_with_20608(cn_locale):
    world = _player(level=5)
    world.player.quests = [(205, 999), (207, 999)]

    _click(world, 121725)

    assert _message_and_options(_last_dialogue(world)) == (20608, [])
    assert world.player.quests == [(205, 999), (207, 999)]


@pytest.mark.parametrize(
    'quest,required',
    [
        (171, 85),
        (216, 15),
        (301, 6),
        (305, 6),
        (314, 10),
        (318, 15),
        (525, 10),
        (624, 75),
        (645, 70),
        (1008, 140),
    ],
)
def test_generic_level_gate_is_moved_to_rejection(
        cn_locale, quest, required):
    flow = dialogos.info_flujo_mision(quest)
    rejection = flow['rechazo_nivel']

    assert dialogos.nivel_minimo_de_mensaje(rejection) == required
    assert flow['exito'] != rejection
    assert flow['propuesta'] != rejection
    assert flow['progreso'] != rejection
    assert rejection not in (flow.get('completada') or [])
    assert rejection not in (flow.get('ops_preg') or [])
    assert rejection not in (flow.get('ops_prop') or [])


def test_no_level_gate_is_used_as_mission_content(cn_locale):
    offenders = []
    for quest in range(1, 2001):
        if quest == 1491:  # Aliua tiene su flujo aparte en supremo.py.
            continue
        flow = dialogos.info_flujo_mision(quest)
        if not flow:
            continue
        for field in ('exito', 'progreso'):
            mid = flow.get(field)
            if mid and dialogos.nivel_minimo_de_mensaje(mid):
                offenders.append((quest, field, mid))
        for field in ('completada', 'ops_preg', 'ops_prop'):
            for mid in flow.get(field) or []:
                if dialogos.nivel_minimo_de_mensaje(mid):
                    offenders.append((quest, field, mid))

    assert offenders == []


def test_final_acceptance_rechecks_level(cn_locale):
    world = _player(level=5)
    world.player.quests = []
    world.session.dlg_ent = 121725
    world.session.dlg_paso = 1
    world.session.dlg_val = dialogos.val_por_entidad(121725)
    world.session.dlg_quest_ofrecida = 205
    world.session.dlg_quest_fase = 'propuesta'
    world.session.dlg_guion = [
        dialogos.armar_linea(
            20506, world.session.dlg_val, [20507, 20508],
            strings=['1', world.player.nombre])[2:]]

    _choose(world, 0)

    assert _message_and_options(_last_dialogue(world)) == (20512, [])
    assert world.player.quests == []
