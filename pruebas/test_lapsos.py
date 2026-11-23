"""Tests de nucleo.lapsos: detección de tomas repetidas que Whisper fusiona.

Caso real que motivó el módulo (2026-11-23): el gancho del usuario aparecía dos veces;
la transcripción normal mostraba una sola copia y la sin VAD mostraba las dos.
"""
import unittest

from nucleo import lapsos


def W(ini, fin, texto):
    return [ini, fin, texto]


class Normalizar(unittest.TestCase):
    def test_tildes_y_puntuacion(self):
        self.assertEqual(lapsos.norm("¿Cómo estás, tal?"), ["como", "estas", "tal"])

    def test_minusculas(self):
        self.assertEqual(lapsos.norm("Hoy Vas"), ["hoy", "vas"])


class DuracionesAnomalas(unittest.TestCase):
    def test_detecta_palabra_inflada(self):
        words = [W(0, .2, "hoy"), W(.2, .4, "vas"), W(.4, 3.3, "de"), W(3.3, 3.5, "permisos")]
        bad = lapsos.duraciones_anomalas(words)
        self.assertEqual(len(bad), 1)
        self.assertEqual(bad[0][2], "de")

    def test_vacio(self):
        self.assertEqual(lapsos.duraciones_anomalas([]), [])


class NgramsRepetidos(unittest.TestCase):
    def test_gancho_repetido(self):
        words = [W(3.6, 4.0, "Hoy"), W(4.0, 4.2, "vas"), W(4.2, 4.3, "a"),
                 W(8.9, 9.3, "Hoy"), W(9.3, 9.5, "vas"), W(9.5, 9.6, "a")]
        reps = lapsos.ngrams_repetidos(words, min_n=3, max_n=3)
        self.assertTrue(any(r["texto"] == "hoy vas a" for r in reps))

    def test_ignorar_terminos_del_tutorial(self):
        words = [W(1, 1.2, "el"), W(1.2, 1.4, "permiso"), W(3, 3.2, "el"), W(3.2, 3.4, "permiso")]
        # Sin ignorar, «el permiso» se marca como repetida (esperable).
        self.assertTrue(any(r["texto"] == "el permiso" for r in lapsos.ngrams_repetidos(words, min_n=2, max_n=2)))
        # Al ignorar el término del tutorial, la frase que lo contiene deja de avisar.
        self.assertEqual(lapsos.ngrams_repetidos(words, min_n=2, max_n=2, ignorar={"permiso"}), [])


class Comparar(unittest.TestCase):
    def test_palabras_fusionadas_por_el_vad(self):
        # Normal: Whisper translució la segunda toma y solo dejó «de permisos».
        normal = [W(3.6, 4.0, "Hoy"), W(4.0, 4.2, "vas"), W(6.2, 6.4, "de"), W(6.4, 6.8, "permisos")]
        sin_fusion = [W(3.6, 4.0, "Hoy"), W(4.0, 4.2, "vas"),
                      W(8.9, 9.3, "Hoy"), W(9.3, 9.5, "vas"), W(9.5, 9.7, "a"),
                      W(11, 11.4, "permisos")]
        out = lapsos.comparar(normal, sin_fusion)
        # La segunda «Hoy vas a» no tiene equivalente normal en su tiempo
        self.assertTrue(any(f["inicio"] >= 8.5 for f in out), out)

    def test_sin_diferencias(self):
        words = [W(0, .2, "hoy"), W(.2, .4, "vas")]
        self.assertEqual(lapsos.comparar(words, words), [])


class Titubeos(unittest.TestCase):
    def test_chmod_chmod_digo_vale(self):
        # Caso real 2026-11-23: "con el comando chmod, chmod, digo vale, para mi usuario...".
        words = [W(67.19, 67.45, "el"), W(67.45, 68.07, "comando"),
                 W(67.45, 68.07, "chmod"), W(68.30, 68.62, "chmod"),
                 W(68.80, 68.82, "digo"), W(68.82, 69.00, "vale"),
                 W(69.16, 69.44, "para")]
        found = lapsos.titubeos(words)
        self.assertTrue(any(t["tipo"] == "palabra_repetida" for t in found), found)
        self.assertTrue(any(t["tipo"] == "autocorreccion" for t in found), found)

    def test_conectores_titubeantes(self):
        words = [W(17.30, 18.00, "Y"), W(18.00, 18.14, "bien,"),
                 W(18.30, 18.34, "yo"), W(18.34, 18.58, "pues"),
                 W(18.68, 18.84, "dentro")]
        found = lapsos.titubeos(words)
        self.assertTrue(any(t["tipo"] == "conectores_titubeantes" and "pues" in t["texto"]
                            for t in found), found)

    def test_no_marcar_contenido_normal(self):
        words = [W(0, .2, "permisos"), W(1, 1.2, "lectura"), W(2, 2.2, "escritura")]
        self.assertEqual(lapsos.titubeos(words), [])


class Candidatos(unittest.TestCase):
    def test_informe_completo(self):
        normal = [W(.0, .2, "hoy"), W(.2, .4, "vas"), W(1, 1.2, "de")]
        sf = [W(.0, .2, "hoy"), W(.2, .4, "vas"), W(2, 2.2, "hoy"), W(2.2, 2.4, "vas")]
        c = lapsos.candidatos(normal, sf)
        self.assertIn("repeticiones", c)
        self.assertIn("fusionadas", c)
        self.assertIn("duraciones_anomalas", c)


if __name__ == "__main__":
    unittest.main()
