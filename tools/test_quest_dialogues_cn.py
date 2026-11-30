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
import dialogos_mapa
import misiones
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


CITY_GUARD_QUESTS = tuple(
    list(range(240, 252))
    + list(range(253, 256))
    + list(range(343, 358))
    + list(range(443, 455))
    + list(range(456, 459))
    + list(range(542, 557))
)
CITY_GUARD_GATED_QUESTS = frozenset((343, 443, 542))


def _selector_nodes():
    dialogos_mapa._arbol(0)
    found = []
    for stage, tree in (dialogos_mapa._TODO or {}).items():
        if not str(stage).isdigit() or not isinstance(tree, dict):
            continue
        for node, data in tree.items():
            action, pairs = dialogos_mapa._pares_de_seleccion_de_mision(data)
            if action:
                found.append((int(stage), int(node), action, pairs))
    return found


class _SelectorContext:
    def __init__(self, running=(), completed=()):
        self.running = frozenset(running)
        self.completed = frozenset(completed)

    def mision_en_curso(self, quest):
        return quest in self.running

    def mision_terminada(self, quest):
        return quest in self.completed


def test_city_guard_dialogue_template_covers_the_complete_msg_batch(cn_locale):
    messages = dialogos._cargar_msg_dict()
    discovered = []
    for quest in range(1, 2001):
        base = quest * 100

        def text(delta):
            return messages.get(base + delta, '').strip()

        if (
            text(3) == '关于帮忙'
            and text(4) in ('离开', '离开。')
            and len(text(5)) >= 30
            and text(6) == '好的'
            and '危险' in text(7)
            and ('消息' in text(8) or '委派' in text(8))
            and '守秩序' in text(9)
            and '大功一件' in text(10)
            and '奖品' in text(11)
        ):
            discovered.append(quest)

    assert tuple(discovered) == CITY_GUARD_QUESTS


@pytest.mark.parametrize('quest', CITY_GUARD_QUESTS)
def test_city_guard_flow_keeps_acceptance_and_completion_as_prose(
        cn_locale, quest):
    base = quest * 100
    flow = dialogos.info_flujo_mision(quest)

    assert flow['tipo'] == 'largo'
    assert flow['intro'] == []
    assert flow['pregunta'] == base + 2
    assert flow['ops_preg'] == [base + 3, base + 4]
    assert flow['historia'] == []
    assert flow['propuesta'] == base + 5
    assert flow['ops_prop'] == [base + 6, base + 7]
    assert flow['exito'] == base + 8
    assert flow['progreso'] == base + 9
    assert flow['completada'] == [base + 10, base + 11]
    if quest in CITY_GUARD_GATED_QUESTS:
        assert flow['rechazo_nivel'] == base + 12
        assert dialogos.nivel_minimo_de_mensaje(flow['rechazo_nivel']) == 10
    else:
        assert flow['rechazo_nivel'] is None

    script = dialogos.guion_de_mision(
        quest, 'City Guard', 'Test', completada=True)
    assert [struct.unpack_from('<I', line)[0] for line in script] == [
        base + 10, base + 11]
    assert all(dialogos.opciones_de(line) == [] for line in script)


def test_every_native_quest_selector_has_a_valid_mission_destination(cn_locale):
    selectors = _selector_nodes()
    assert sum(action == 26 for _stage, _node, action, _pairs in selectors) == 18
    assert sum(action == 27 for _stage, _node, action, _pairs in selectors) == 74

    for stage, node, action, pairs in selectors:
        tree = dialogos_mapa._arbol(stage, con_sp=False)
        assert pairs, (stage, node, action)
        resolved_quest, resolved_node = (
            dialogos_mapa.resolver_selector_de_mision(
                tree, node, _SelectorContext()))
        assert (resolved_quest, resolved_node) in pairs
        for quest, destination in pairs:
            assert str(destination) in tree, (stage, node, action, quest)
            assert dialogos_mapa._mira_misiones(tree, str(destination)), (
                stage, node, action, quest, destination)


def test_every_native_quest_selector_renders_a_real_dialogue(cn_locale):
    selectors = _selector_nodes()
    for stage, node, _action, _pairs in selectors:
        world = _player(level=20)
        world.player.stage = stage
        assert app._recorrer_dialogo_mapa(
            world.session, 'test', stage, node), (stage, node)
        assert _dialogue_ids(world), (stage, node)


def test_quest_selectors_prefer_active_and_skip_completed_missions(cn_locale):
    tree = dialogos_mapa._arbol(3, con_sp=False)

    running_quest, running_node = dialogos_mapa.resolver_selector_de_mision(
        tree, 1000251, _SelectorContext(
            running=(241,), completed=(240, 242)))
    assert (running_quest, running_node) == (241, 24101)

    random_quest, random_node = dialogos_mapa.resolver_selector_de_mision(
        tree, 1000251, _SelectorContext(completed=(240, 241)))
    assert (random_quest, random_node) == (242, 24201)

    sequential_quest, sequential_node = (
        dialogos_mapa.resolver_selector_de_mision(
            dialogos_mapa._arbol(7, con_sp=False),
            21100,
            _SelectorContext(completed=(211, 212)),
        ))
    assert (sequential_quest, sequential_node) == (213, 21301)


@pytest.mark.parametrize(
    'stage,entity,faction,opening,choice,replies',
    [
        (
            11, 121745, 'Aurora',
            (84501, [84502, 84503, 84504]), 1,
            (84506, (84507, 84508)),
        ),
        (
            12, 121750, 'Aurora',
            (83501, [83502, 83503, 85040, 5020]), 1,
            (83507, (83508, 83509)),
        ),
        (
            15, 121774, 'Aurora',
            (82501, [82502, 82503]), 0,
            (82504, (82505, 82506)),
        ),
        (
            37, 122081, 'Steel',
            (40101, [40102, 40103]), 0,
            (40104, (40105, 40106)),
        ),
    ],
)
def test_random_quest_selector_npcs_open_the_chosen_native_tree(
        cn_locale, stage, entity, faction, opening, choice, replies):
    world = _player(level=20)
    world.player.stage = stage
    world.player.faction = faction

    _click(world, entity)
    assert _message_and_options(_last_dialogue(world)) == opening

    _choose(world, choice)
    message, reply_options = _message_and_options(_last_dialogue(world))
    assert (message, tuple(reply_options)) == replies


def test_shadow_random_selector_keeps_its_intermediate_story_page(cn_locale):
    world = _player(level=20)
    world.player.stage = 14
    world.player.faction = 'Shadow'

    _click(world, 121761)
    assert _message_and_options(_last_dialogue(world)) == (
        32701, [32702, 32703])
    _choose(world, 0)
    assert _message_and_options(_last_dialogue(world)) == (32704, [])
    _next(world)
    assert _message_and_options(_last_dialogue(world)) == (32705, [])
    _next(world)
    assert _message_and_options(_last_dialogue(world)) == (
        32706, [32707, 32708])


def test_city_guard_random_selector_uses_the_native_level_band(cn_locale):
    world = _player(level=20)
    world.player.stage = 3
    world.player.faction = 'Aurora'

    _click(world, 121634)
    assert _message_and_options(_last_dialogue(world)) == (24001, [])
    _next(world)
    assert _message_and_options(_last_dialogue(world)) == (
        24202, [24003, 24004])
    _choose(world, 0)
    assert _message_and_options(_last_dialogue(world)) == (
        24605, [24606, 24607])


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
    [
        (121724, 201, 20108),
        (121725, 205, 20512),
        (121730, 211, 21107),
    ],
)
def test_sea_farm_npc_uses_chinese_level_rejection(
        cn_locale, entity, quest, rejection):
    world = _player(level=5)

    _click(world, entity)

    assert _message_and_options(_last_dialogue(world)) == (rejection, [])
    assert world.player.quests == []


@pytest.mark.parametrize(
    'quest,prior,proposal,options,success,progress,completion',
    [
        (202, [(201, 3)], 20204, [20205, 20206], 20207, 20208,
         [20209, 20210]),
        (203, [(201, 3), (202, 4)], 20305, [20306, 20307], 20308, 20309,
         [20310, 20311, 20312, 20313]),
    ],
)
def test_farmer_followup_quest_pages_and_acceptance(
        cn_locale, quest, prior, proposal, options, success, progress, completion):
    world = _player(level=29)
    world.player.quests = list(prior)
    _click(world, 121724)
    assert _message_and_options(_last_dialogue(world)) == (
        quest * 100 + 1, [quest * 100 + 2, quest * 100 + 3])

    _choose(world, 0)
    if quest == 203:
        assert _message_and_options(_last_dialogue(world)) == (20304, [])
        _next(world)
    assert _message_and_options(_last_dialogue(world)) == (proposal, options)
    assert world.player.quests == prior

    _choose(world, 0)
    assert (quest, 1) in world.player.quests
    assert _message_and_options(_last_dialogue(world)) == (success, [])
    _next(world)
    _click(world, 121724)
    assert _message_and_options(_last_dialogue(world)) == (progress, [])
    script = dialogos.guion_de_mision(
        quest, 'Spike Farmer', 'Test', completada=True)
    assert [struct.unpack_from('<I', line)[0] for line in script] == completion
    assert all(dialogos.opciones_de(line) == [] for line in script)


@pytest.mark.parametrize('quest,prior', [
    (202, [(201, 3)]), (203, [(201, 3), (202, 4)]),
])
@pytest.mark.parametrize('at_proposal', [False, True])
def test_farmer_followup_goodbye_never_accepts_quest(cn_locale, quest, prior,
                                                  at_proposal):
    world = _player(level=29)
    world.player.quests = list(prior)
    _click(world, 121724)
    if at_proposal:
        _choose(world, 0)
        if quest == 203:
            _next(world)
    _choose(world, 1)
    assert _last_dialogue(world) == b'\x12\x00' + dialogos.FIN
    assert world.player.quests == prior
    assert world.session.dlg_quest_ofrecida is None


def test_sending_parcels_advances_at_farm_mistress(cn_locale):
    world = _player(level=30)
    world.player.quests = [(769, 3), (205, 3), (240, 2), (204, 1)]

    _click(world, 121726)

    assert world.player.quests == [
        (769, 3), (205, 3), (240, 2), (204, 2)]
    assert list(world.player.inventario.values()).count(298) == 1
    assert _message_and_options(_last_dialogue(world)) == (20408, [])


def test_sending_parcels_is_not_advanced_by_spike_farmer(cn_locale):
    world = _player(level=30)
    world.player.quests = [(204, 1)]

    _click(world, 121724)

    assert world.player.quests == [(204, 1)]
    assert 20408 not in _dialogue_ids(world)


def test_sending_parcels_manor_keeper_hands_in_and_completes(cn_locale):
    world = _player(level=30)
    world.player.stage = 7
    world.player.quests = [(204, 2)]
    world.player.inventario[20] = 298
    world.player.cantidades[20] = 1

    _click(world, 121729)
    assert _message_and_options(_last_dialogue(world)) == (
        20411, [20412, 20413])

    _choose(world)
    assert world.player.quests == [(204, 4)]
    assert 298 not in world.player.inventario.values()
    assert misiones.mision_completada(world.player, 204)
    assert _dialogue_ids(world)[-1] == 20414
    _next(world)
    assert _dialogue_ids(world)[-1] == 20415


def test_sending_parcels_manor_keeper_completes_reward_step(cn_locale):
    world = _player(level=30)
    world.player.stage = 7
    world.player.quests = [(204, 3)]

    _click(world, 121729)

    assert world.player.quests == [(204, 4)]
    assert misiones.mision_completada(world.player, 204)
    assert _message_and_options(_last_dialogue(world)) == (20415, [])


def test_farm_mistress_keeps_its_native_quest_769_dialogue(cn_locale):
    world = _player(level=30)
    world.player.quests = [(769, 2)]

    _click(world, 121726)

    assert _message_and_options(_last_dialogue(world)) == (84989, [])


def test_manor_keeper_uses_the_native_quest_209_offer(cn_locale):
    world = _player(level=30)
    world.player.stage = 7
    world.player.quests = [(769, 3), (205, 3), (240, 2)]

    _click(world, 121729)
    assert _message_and_options(_last_dialogue(world)) == (
        20901, [20902, 20903])

    _choose(world)
    assert _message_and_options(_last_dialogue(world)) == (
        20904, [20905, 20906])

    _choose(world)
    assert (209, 1) in world.player.quests
    assert _message_and_options(_last_dialogue(world)) == (20908, [])


def test_manor_keeper_completes_quest_209_without_bag_full(cn_locale):
    world = _player(level=30)
    world.player.stage = 7
    world.player.quests = [(209, 2)]

    _click(world, 121729)

    assert _message_and_options(_last_dialogue(world)) == (20911, [])
    assert 318 not in _dialogue_ids(world)
    assert misiones.mision_completada(world.player, 209)
    assert world.player.exp > 0
    assert world.player.creditos > 0


@pytest.mark.parametrize(
    'stage,node,orphan,quest,step',
    [
        ('6', '1000033', '1000034', 205, 2),
        ('6', '1000041', '1000042', 206, 3),
        ('6', '1000049', '1000050', 207, 2),
        ('7', '1000009', '1000005', 208, 3),
        ('7', '1000019', '1000020', 215, 2),
        ('7', '1000027', '1000028', 211, 3),
        ('7', '1000034', '1000035', 212, 2),
        ('7', '1000055', '1000056', 209, 2),
    ],
)
def test_reward_pages_recover_the_orphaned_completion_node(
        cn_locale, stage, node, orphan, quest, step):
    tree = dialogos_mapa._arbol(int(stage), con_sp=False)

    assert orphan not in tree
    assert tree[node].get('s') is None
    assert [4, [quest, step]] in tree[node].get('a')


@pytest.mark.parametrize(
    'entity,quest,prior,opening,proposals,accepted',
    [
        (
            121732, 208, [],
            [(20801, [20802, 20803])],
            [(20804, [20805, 20806])],
            20808,
        ),
        (
            121730, 211, [],
            [(21101, [21102, 21103])],
            [(21104, [21105, 21106])],
            21108,
        ),
        (
            121730, 212, [(211, 4)],
            [(21201, [21202, 21203])],
            [(21204, [21205, 21206])],
            21207,
        ),
        (
            121730, 213, [(211, 4), (212, 3)],
            [(21301, [21302, 21303])],
            [(21304, [21305, 21306]), (21307, [21308, 21309])],
            21310,
        ),
        (
            121730, 214, [(211, 4), (212, 3), (213, 4)],
            [(21314, []), (21401, [21402, 21403])],
            [],
            21404,
        ),
    ],
)
def test_sunflower_plain_tasks_use_the_native_dialogue_pages(
        cn_locale, entity, quest, prior, opening, proposals, accepted):
    world = _player(level=100)
    world.player.stage = 7
    world.player.quests = list(prior)

    _click(world, entity)
    for index, page in enumerate(opening):
        if index:
            _next(world)
        assert _message_and_options(_last_dialogue(world)) == page

    for page in proposals:
        _choose(world)
        assert _message_and_options(_last_dialogue(world)) == page

    _choose(world)
    assert (quest, 1) in world.player.quests
    assert _message_and_options(_last_dialogue(world)) == (accepted, [])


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
    assert _message_and_options(_last_dialogue(world)) == (
        20501, [20502, 20503])

    _choose(world, 0)
    assert _message_and_options(_last_dialogue(world)) == (20504, [])
    _next(world)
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
