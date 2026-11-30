"""Quest 103 must stay completed after choosing and reaching a faction city."""
import struct
from types import SimpleNamespace

from test_competiciones import world, stored  # noqa: F401
import app
import misiones


def test_cerrar_viaje_completa_y_persiste_la_mision_103(world):
    ses = world.player()
    p = ses.personaje
    p.faction = 'Heaven'
    p.quests = [(103, 0)]
    ses.misiones_al_llegar = 'Aurora'
    ses.faccion_al_llegar = 'Aurora'

    app._cerrar_viaje(ses, ('127.0.0.1', 9999), 3, (191, 182), 'Aurora')

    assert misiones.mision_completada(p, 103)
    assert (127, 1) in p.quests
    guardado = stored(world, ses)
    assert guardado['faction'] == 'Aurora'
    assert [103, misiones.total_pasos_mision(103) + 1] in guardado['quests']
    assert [127, 1] in guardado['quests']
    assert any(
        pkt[:2] == struct.pack('<H', 0x0022)
        and struct.unpack_from('<H', pkt, 10)[0] == 103
        and pkt[12] == misiones.total_pasos_mision(103)
        and struct.unpack_from('<I', pkt, 13)[0] > 0
        for pkt in ses.packets
    )


def test_reparar_eleccion_arregla_guardados_antiguos_una_sola_vez():
    p = SimpleNamespace(faction='Aurora', quests=[(103, 0), (127, 2)])

    assert misiones.reparar_eleccion_de_pais(p)
    assert (103, misiones.total_pasos_mision(103) + 1) in p.quests
    assert (127, 2) in p.quests
    assert not misiones.reparar_eleccion_de_pais(p)


def test_reparar_eleccion_no_toca_quien_no_eligio_pais():
    p = SimpleNamespace(faction='Heaven', quests=[(103, 0)])

    assert not misiones.reparar_eleccion_de_pais(p)
    assert p.quests == [(103, 0)]
