"""Tests de la decisión de retranscribir antes de preparar subtítulos."""
import json
import os
import sys
import tempfile
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "editor", "shorts"))
import subtitular  # noqa: E402


class Retranscribir(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.video = os.path.join(self.tmp.name, "short_editado.mp4")
        self.trans = self.video.replace(".mp4", "_transcripcion.json")
        open(self.video, "wb").close()

    def tearDown(self):
        self.tmp.cleanup()

    def escribir_trans(self, subtitulos=True, delta=60):
        with open(self.trans, "w", encoding="utf-8") as f:
            json.dump({"subtitulos": subtitulos, "segmentos": []}, f)
        # `delta` positivo: transcripción MÁS ANTIGUA que el vídeo.
        antigua = os.path.getmtime(self.video) - delta
        os.utime(self.trans, (antigua, antigua))

    def test_no_existe(self):
        self.assertEqual(subtitular.hay_que_retranscribir(self.trans, self.video)[0], True)

    def test_modo_normal_no_vale(self):
        self.escribir_trans(subtitulos=False, delta=-60)
        sí, motivo = subtitular.hay_que_retranscribir(self.trans, self.video)
        self.assertTrue(sí)
        self.assertIn("modo subtítulos", motivo)

    def test_transcripcion_antigua_no_vale(self):
        """El bug de 2026-11-23: vídeo reeditado + transcripción vieja = lapsus en los subtítulos."""
        self.escribir_trans(subtitulos=True, delta=60)
        sí, motivo = subtitular.hay_que_retranscribir(self.trans, self.video)
        self.assertTrue(sí)
        self.assertIn("anterior al vídeo", motivo)

    def test_transcripcion_reciente_se_reutiliza(self):
        self.escribir_trans(subtitulos=True, delta=-60)
        self.assertEqual(subtitular.hay_que_retranscribir(self.trans, self.video), (False, ""))


if __name__ == "__main__":
    unittest.main()
