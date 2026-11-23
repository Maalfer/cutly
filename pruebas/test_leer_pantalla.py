"""Tests de la lógica pura de editor/comun/leer_pantalla.py (sin OCR ni ffmpeg)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                "editor", "comun"))
import leer_pantalla  # noqa: E402


class Instantes(unittest.TestCase):
    def test_se_acota_a_la_duracion_del_video(self):
        """Regresión 2026-11-23: sin --hasta el bucle llegó a 8280 s en un Short de 114 s."""
        self.assertEqual(leer_pantalla.instantes(5, dur=11), [0, 5, 10])

    def test_hasta_no_puede_pasar_de_la_duracion(self):
        self.assertEqual(leer_pantalla.instantes(5, hasta=40, dur=11), [0, 5, 10])

    def test_desde_y_hasta(self):
        self.assertEqual(leer_pantalla.instantes(2, desde=1, hasta=6, dur=100), [1, 3, 5])

    def test_cada_cero_no_cuelga(self):
        with self.assertRaises(ValueError):
            leer_pantalla.instantes(0, dur=10)


class LeerPantalla(unittest.TestCase):
    def test_limpio(self):
        self.assertEqual(leer_pantalla.limpio("  hola\n  mundo\t "), "hola mundo")

    def test_momentos_sin_termino_devuelve_todos(self):
        datos = [{"t": 0, "texto": "chmod"}, {"t": 5, "texto": "chown"}]
        self.assertEqual(leer_pantalla.momentos(datos), datos)

    def test_buscar_chown_no_casa_con_chmod(self):
        datos = [{"t": 0, "texto": "$ chmod u+w fichero"},
                 {"t": 5, "texto": "$ chown root fichero"},
                 {"t": 10, "texto": "permisos"}]
        res = leer_pantalla.momentos(datos, "chown")
        self.assertEqual([d["t"] for d in res], [5])

    def test_buscar_sin_resultados(self):
        datos = [{"t": 0, "texto": "$ chmod 644 notas.txt"}]
        self.assertEqual(leer_pantalla.momentos(datos, "chown"), [])


if __name__ == "__main__":
    unittest.main()
