"""Tests del detector forense de repeticiones en audio (nucleo.repeticiones_audio).

Se comparan ENVOLVENTES, así que los tonos puros no sirven: su RMS es plana y todo encaja con
todo. Se usan ruidos con envolvente modulada, que se parecen a la sílabas de la voz.
"""
import unittest

import numpy as np

from nucleo import repeticiones_audio as ra

SR = 16000


def motivo(seed, dur=0.6):
    """Ruido con envolvente modulada: frecuencia distinta por semilla para que no se parezcan."""
    rng = np.random.default_rng(seed)
    t = np.arange(int(dur * SR)) / SR
    hz = 2 + 3 * seed
    env = 0.5 + 0.5 * np.sin(2 * np.pi * hz * t + seed)
    return (rng.standard_normal(len(t)) * env).astype(np.float32)


def sil(dur=0.5):
    return np.zeros(int(dur * SR), dtype=np.float32)


class Correlacion(unittest.TestCase):
    def test_igualdad(self):
        x = motivo(1)
        self.assertGreater(float(ra.correlacion(x, x).max()), 0.99)

    def test_motivos_distintos(self):
        self.assertLess(float(ra.correlacion(motivo(1), motivo(2)).max()), 0.9)

    def test_vacio(self):
        self.assertEqual(len(ra.correlacion(np.array([], dtype=np.float32), np.ones(100))), 0)


class Buscar(unittest.TestCase):
    def test_encuentra_motivo_repetido(self):
        a = np.concatenate([motivo(1), sil(), motivo(2), sil(), motivo(3), sil(), motivo(1)])
        res = ra.buscar(a, motivo=0.5, paso=0.25, umbral=0.8, min_sep=1.0)
        self.assertTrue(res, res)
        self.assertTrue(any(abs(d["match"] - 3.3) < 0.4 for d in res), res)

    def test_sin_repeticion(self):
        a = np.concatenate([motivo(1), sil(), motivo(2), sil(), motivo(3), sil(), motivo(4)])
        self.assertEqual(ra.buscar(a, motivo=0.5, paso=0.5, umbral=0.95, min_sep=1.0), [])

    def test_silencio_no_genera_candidatos(self):
        self.assertEqual(ra.buscar(np.zeros(10 * SR, dtype=np.float32), motivo=0.5), [])


if __name__ == "__main__":
    unittest.main()
