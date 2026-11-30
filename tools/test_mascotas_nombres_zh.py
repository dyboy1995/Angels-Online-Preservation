"""El nombre de la mascota viaja en el paquete, no lo traduce el cliente.

El volcado que usa el servidor (mascotas.json, item.xml de content.db) esta
en ingles, asi que el panel de la mascota enseñaba "Water Elf Egg". Para un
cliente chino hay que mandar el nombre del pet.xml gb. El apodo que puso el
jugador (renombrada=True) no se toca.
"""
import os
import pathlib
import sys
import unittest
from unittest.mock import patch

RAIZ = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / 'server'))

import inventario as inv   # noqa: E402
import localizacion        # noqa: E402
import mascotas as ms      # noqa: E402


def _ficha(nombre='Water Elf Egg', sprite=3037, **extra):
    return dict({'nombre': nombre, 'sprite': sprite}, **extra)


class TestNombresMascotaZhCn(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, {'AO_LOCALE': 'zh_CN'})
        env.start()
        self.addCleanup(env.stop)
        self.addCleanup(localizacion._leer_catalogo.cache_clear)

    def test_usa_el_nombre_del_pet_xml_gb(self):
        self.assertEqual(ms.nombre_mostrado(_ficha()), '水元素蛋')

    def test_no_toca_el_apodo_del_jugador(self):
        ficha = _ficha(nombre='Nube', renombrada=True)
        self.assertEqual(ms.nombre_mostrado(ficha), 'Nube')

    def test_una_capturada_se_llama_como_su_monstruo(self):
        ficha = _ficha(nombre='Purple Cat', sprite=3200, npc_type=7001,
                       captured_name='Purple Cat')
        self.assertEqual(ms.nombre_mostrado(ficha), '紫萝妖猫')

    def test_sin_locale_chino_se_queda_el_original(self):
        with patch.dict(os.environ, {'AO_LOCALE': ''}):
            self.assertEqual(ms.nombre_mostrado(_ficha()), 'Water Elf Egg')

    def test_el_0x0065_lleva_el_nombre_en_gbk(self):
        bloque = ms.armar(_ficha())
        self.assertIn('水元素蛋'.encode('gbk'), bloque)

    def test_la_entrada_del_inventario_lleva_el_nombre_en_gbk(self):
        entrada = ms.entrada(bytes(231), _ficha())
        self.assertIn('水元素蛋'.encode('gbk'), entrada)

    def test_la_mascota_del_mundo_lleva_el_nombre_en_gbk(self):
        bloque = ms.entidad_mundo(bytes(103), _ficha())
        self.assertIn('水元素蛋'.encode('gbk'), bloque)

    def test_mover_y_entregar_un_huevo_llevan_el_nombre_en_gbk(self):
        self.assertEqual(inv.nombre_mascota_en(3396),
                         '水元素蛋'.encode('gbk'))
        self.assertIn('水元素蛋'.encode('gbk'), inv.entregar(1, 3396, 5)[0])
        self.assertIn('水元素蛋'.encode('gbk'),
                      inv.movimiento(1, 3, 1, 3396, bytes(8)))

    def test_el_mapa_cubre_las_mascotas_conocidas(self):
        nombres = ms._nombres_zh()
        self.assertGreaterEqual(len(nombres), 1800)
        self.assertEqual(nombres[3200], '战斗女仆')


if __name__ == '__main__':
    unittest.main()
