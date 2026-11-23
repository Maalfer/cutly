"""Regresiones del rehacer de permisos (2026-11-23): cortes en valles, sin palabras partidas y
voz ↔ pantalla alineada por anclas. Todo lógica pura: sin ffmpeg ni modelos.
"""
import os
import sys
import unittest

import numpy as np

import util  # noqa: F401  (rutas)
from nucleo import alineacion, audio, bordes, validacion


def energia_sintetica(palabras, silencio=-70.0, voz=-20.0):
    """rms/hf de 10 ms con voz en los intervalos dados y silencio entre ellos."""
    n = int(max(fin for _, fin, _ in palabras) * 100) + 20
    rms = np.full(n, silencio, dtype=np.float32)
    hf = np.full(n, silencio - 10, dtype=np.float32)
    for ini, fin, _ in palabras:
        rms[int(ini * 100):int(fin * 100)] = voz
        hf[int(ini * 100):int(fin * 100)] = voz + 8
    return rms, hf


class Bordes(unittest.TestCase):
    def setUp(self):
        self.palabras = [(1.00, 1.40, "hoy"), (1.60, 2.00, "vas")]
        self.rms, self.hf = energia_sintetica(self.palabras)

    def test_inicio_cae_antes_de_la_primera_palabra(self):
        c = bordes.inicio(self.rms, self.hf, 1.00, ventana=0.3)
        self.assertLess(c, 1.00)
        self.assertGreater(c, 0.6)

    def test_fin_cae_despues_de_la_ultima_palabra(self):
        c = bordes.fin(self.rms, self.hf, 2.00, ventana=0.3)
        self.assertGreater(c, 2.00)
        self.assertLess(c, 2.4)

    def test_valle_no_salta_sobre_la_palabra(self):
        """Al afinar un inicio, `despues` impide elegir el hueco detrás de la palabra."""
        c = bordes.valle(self.rms, self.hf, 1.5, ventana=0.5, despues=1.01)
        self.assertLess(c, 1.01)

    def test_sibilante_cuenta_para_el_fin(self):
        """rms bajo pero hf alto: la 's' no se puede comer (error real del proyecto)."""
        rms, hf = energia_sintetica([(1.0, 1.5, "pa"), (1.5, 1.65, "s")])
        c = bordes.fin(rms, hf, 1.65, ventana=0.25)
        self.assertGreaterEqual(c, 1.65)


class Validacion(unittest.TestCase):
    PALABRAS = [(1.0, 1.4, "hoy"), (1.6, 2.0, "vas"), (3.0, 3.5, "bien")]

    def test_corte_dentro_de_palabra_es_error(self):
        r = validacion.revisar(self.PALABRAS, [{"a0": 1.2, "a1": 2.2}])
        self.assertTrue(any("atraviesa" in e for e in r["errores"]))

    def test_corte_en_valle_es_aviso_no_error(self):
        """Whisper alarga 'vas' hasta 1.9 sobre el silencio; el corte real está en 1.5."""
        # Whisper alarga «vas» de 1.6 a 1.9, pero el hueco acústico real está en 1.70.
        rms, hf = energia_sintetica([(1.0, 1.4, "hoy"), (1.82, 1.9, "vas")])
        r = validacion.revisar(self.PALABRAS, [{"a0": 1.70, "a1": 2.2}], rms=rms, hf=hf)
        self.assertEqual(r["errores"], [])
        self.assertTrue(any("valle" in a for a in r["avisos"]))

    def test_palabra_huerfana_entre_tramos_se_avisa(self):
        r = validacion.revisar(self.PALABRAS, [{"a0": 0.9, "a1": 2.1}, {"a0": 2.3, "a1": 2.8}])
        self.assertTrue(any("fuera de los tramos" in a for a in r["avisos"]))

    def test_tramo_invertido_es_error(self):
        r = validacion.revisar(self.PALABRAS, [{"a0": 2.5, "a1": 2.0}])
        self.assertTrue(any("a1" in e for e in r["errores"]))


class Alineacion(unittest.TestCase):
    TRAMO = {"a0": 10.0, "a1": 20.0, "p0": 30.0, "p1": 50.0}

    def test_instante_predicho(self):
        self.assertAlmostEqual(alineacion.instante_predicho(self.TRAMO, 15.0), 40.0)

    def test_palabras_clave_ignora_narracion_y_repite_comandos(self):
        palabras = [(10.0, 10.3, "vamos"), (10.4, 10.8, "chmod"),
                    (11.0, 11.4, "permisos"), (12.0, 12.3, "chmod"),
                    (13.0, 13.4, "644")]
        claves = alineacion.palabras_clave(palabras)
        self.assertEqual([c[2] for c in claves], ["chmod", "644"])

    def test_ancla_del_plan_manda_sobre_el_ocr(self):
        t = dict(self.TRAMO, anclas=[{"voz": 15.0, "pantalla": 44.0, "nota": "chmod 600"}])
        anclas = alineacion.anclar(t, [], [], 10.0)
        self.assertEqual(len(anclas), 1)
        self.assertEqual(anclas[0]["origen"], "plan")
        self.assertAlmostEqual(anclas[0]["delta"], 4.0)

    def test_proponer_desplaza_la_ventana_entera(self):
        anclas = [{"voz": 12.0, "pantalla": 36.0, "delta": 2.0, "origen": "ocr"},
                  {"voz": 18.0, "pantalla": 46.0, "delta": 1.0, "origen": "ocr"}]
        p = alineacion.proponer(self.TRAMO, anclas, umbral=0.5)
        self.assertIsNotNone(p)
        self.assertAlmostEqual(p["p0"], 31.5)
        self.assertAlmostEqual(p["p1"], 51.5)

    def test_proponer_no_devuelve_ventana_invertida(self):
        anclas = [{"voz": 15.0, "pantalla": -100.0, "delta": -130.0, "origen": "plan"}]
        self.assertIsNone(alineacion.proponer(self.TRAMO, anclas, umbral=0.5))

    def test_numeros_no_se_confunden_en_el_ocr(self):
        self.assertTrue(alineacion._parece("chmod", "chmo"))
        self.assertFalse(alineacion._parece("644", "600"))


if __name__ == "__main__":
    unittest.main()
