#!/usr/bin/env python3
"""Transcripción «sin fusión»: expone tomas repetidas que el VAD + contexto de Whisper se come.

    python editor/comun/transcribir_sin_fusion.py VIDEO [--salida RUTA] [--desde S --hasta S]

Usa vad_filter=False y condition_on_previous_text=False. Es contraria a la transcripción
normal (nucleo.transcripcion.transcribir): NO es para subtitular ni para medir, es una
SEGUNDA OPINIÓN para detectar repeticiones/lapsus. Whisper con VAD tiende a fusionar una
toma repetida con la siguiente y a translucir solo la parte final (p. ej. «de permisos...»
en vez de «Hoy vas a aprender... de permisos...»); aquí aparecen las dos.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")))
from nucleo import medios  # noqa: E402
from nucleo import transcripcion  # noqa: E402


def transcribir_sin_fusion(audio, modelo="large-v3-turbo", idioma="es", dispositivo="cpu", al_segmento=None):
    """Transcribe sin VAD ni contexto previo. Devuelve (segmentos, dispositivo), mismo formato que transcribir()."""
    from faster_whisper import WhisperModel
    dev = transcripcion.dispositivo_auto() if dispositivo == "auto" else dispositivo
    m = WhisperModel(modelo, device=dev, compute_type="int8" if dev == "cpu" else "float16")
    segs, _ = m.transcribe(audio, language=idioma, word_timestamps=True,
                           vad_filter=False, condition_on_previous_text=False, beam_size=5)
    out = []
    for s in segs:
        seg = {"start": round(s.start, 3), "end": round(s.end, 3), "text": s.text.strip(),
               "words": [[round(w.start, 3), round(w.end, 3), w.word.strip()] for w in (s.words or [])]}
        out.append(seg)
        if al_segmento:
            al_segmento(seg)
    return out, dev


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("entrada")
    ap.add_argument("--salida", help="ruta sin extensión (defecto: <entrada>_transcripcion_sinfusion)")
    ap.add_argument("--modelo", default=transcripcion.MODELO_DEFECTO)
    ap.add_argument("--desde", type=float, default=0.0)
    ap.add_argument("--hasta", type=float)
    ap.add_argument("--dispositivo", default="auto")
    a = ap.parse_args()

    audio = medios.audio_mono(a.entrada)
    if a.hasta or a.desde:
        hz = 16000
        audio = audio[int(a.desde * hz):int(a.hasta * hz) if a.hasta else None]
        offset = a.desde
    else:
        offset = 0.0
    segs, dev = transcribir_sin_fusion(audio, a.modelo, "es", a.dispositivo,
                                       al_segmento=lambda s: print(f"[{s['start'] + offset:8.2f}-{s['end'] + offset:8.2f}] {s['text']}", flush=True))
    if offset:
        for s in segs:
            s["start"] += offset
            s["end"] += offset
            for w in s["words"]:
                w[0] += offset
                w[1] += offset
    base = a.salida or (transcripcion.ruta_por_defecto(a.entrada) + "_sinfusion")
    transcripcion.escribir(base, segs, a.modelo, dev, False)
    print(f"escrito: {base}.json / .srt / .txt  (modelo {a.modelo}, {dev}, SIN VAD/contexto)")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
