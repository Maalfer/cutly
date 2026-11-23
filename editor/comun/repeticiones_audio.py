#!/usr/bin/env python3
"""CLI: tomas repetidas detectadas en el AUDIO (sin Whisper).

    python editor/comun/repeticiones_audio.py VIDEO [--desde 0 --hasta 30] [--motivo 0.5]
                                                   [--umbral 0.65] [--salida informe.json]

Complementa a `transcribir_sin_fusion.py`: si Whisper se come una toma repetida, la correlación
de audio sigue viéndola. Contrasta cada resultado con `energia.py` antes de cortar.
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")))
from nucleo import medios, repeticiones_audio  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("entrada")
    ap.add_argument("--desde", type=float, default=0.0)
    ap.add_argument("--hasta", type=float)
    ap.add_argument("--motivo", type=float, default=0.5, help="duración del fragmento a buscar (s)")
    ap.add_argument("--paso", type=float, default=0.5, help="espacio entre fragmentos (s)")
    ap.add_argument("--ventana", type=float, default=40.0, help="cuánto audio buscar hacia delante (s)")
    ap.add_argument("--umbral", type=float, default=0.65)
    ap.add_argument("--min-sep", type=float, default=1.0, help="separación mínima entre repeticiones (s)")
    ap.add_argument("--salida", help="JSON opcional con los candidatos")
    a = ap.parse_args()

    audio = medios.audio_mono(a.entrada)
    res = repeticiones_audio.buscar(audio, desde=a.desde, hasta=a.hasta, motivo=a.motivo,
                                    paso=a.paso, ventana=a.ventana, umbral=a.umbral, min_sep=a.min_sep)
    if not res:
        print("Sin repeticiones por encima del umbral en el rango pedido.")
    for d in res:
        print(f"motivo {d['t0']:7.2f}-{d['t1']:7.2f}s  reaparece en {d['match']:7.2f}s  corr={d['corr']:.2f}")
    if a.salida:
        with open(a.salida, "w", encoding="utf-8") as f:
            json.dump(res, f, indent=2, ensure_ascii=False)
        print(f"escrito: {a.salida}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
