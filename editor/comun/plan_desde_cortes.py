#!/usr/bin/env python3
"""CLI: construir un plan de fusión a partir de ESPANOS DE VOZ, con cortes afinados por energía.

    python editor/comun/plan_desde_cortes.py editor/crudo/permisos_cortes.json \
        --plantilla editor/crudo/fusion_plan.json \
        --salida editor/crudo/fusion_plan_rehecho.json

`permisos_cortes.json` es una lista de tramos con:
  - `voz_inicio`, `voz_fin`: primeros/últimos instantes de voz que se quieren conservar
    (tomados de la energía, NO de los timestamps de Whisper);
  - `a0`, `a1` (opcionales): borde exacto confirmado con `energia.py` cuando el valle automático se va lejos;
   - `p0`, `p1`: rango de pantalla y `nota`, `anclas`, etc. igual que en un plan normal.

El script busca el valle de energía inmediatamente antes/después de esos instantes y escriben
`a0`/`a1` ahí, para que ninguna sílaba quede partida. Antes de escribir el plan ejecuta
`nucleo.validacion.revisar()`: si algún corte atraviesa una palabra, aborta.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")))
from nucleo import archivos, audio, bordes, medios, transcripcion, validacion  # noqa: E402


def construir(cortes, plantilla, palabras, rms, hf, tolerancia=validacion.TOL):
    tramos = []
    for c in cortes:
        t = dict(c)
        ini, fin = c["voz_inicio"], c["voz_fin"]
        # La energía manda, pero cuando el valle se va demasiado lejos (silencio largo antes/después del tramo)
        # el editor puede fijar el borde exacto con `a0`/`a1`; se sigue validando igual.
        t["a0"] = c.get("a0", bordes.inicio(rms, hf, ini))
        t["a1"] = c.get("a1", bordes.fin(rms, hf, fin))
        t.pop("voz_inicio", None)
        t.pop("voz_fin", None)
        tramos.append(t)
    r = validacion.revisar(palabras, tramos, tolerancia, rms, hf)
    return tramos, r


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("cortes", help="JSON con la lista de tramos (voz_inicio/voz_fin, p0, p1...)")
    ap.add_argument("--plantilla", required=True, help="plan del que se conservan cara/pantalla/salida/opciones")
    ap.add_argument("--trans", help="transcripción para validar (defecto: <cara>_transcripcion.json)")
    ap.add_argument("--salida", required=True, help="JSON del plan generado")
    ap.add_argument("--video-salida", help="ruta del vídeo final (defecto: la de la plantilla)")
    a = ap.parse_args()

    plantilla = archivos.leer_json(a.plantilla)
    cortes = archivos.leer_json(a.cortes)
    trans = a.trans or os.path.splitext(plantilla["cara"])[0] + "_transcripcion.json"
    palabras = transcripcion.palabras(transcripcion.cargar_segmentos(trans))
    rms, hf = audio.energia(medios.audio_mono(plantilla["cara"]))
    tramos, r = construir(cortes, plantilla, palabras, rms, hf)
    for i, t in enumerate(tramos):
        print(f"{i+1:2d}: {t['a0']:7.2f}-{t['a1']:7.2f} (pedido {cortes[i]['voz_inicio']:.2f}"
              f"-{cortes[i]['voz_fin']:.2f}) {t.get('nota', '')}")
    for x in r["errores"]:
        print(f"  [ERROR] {x}")
    for x in r["avisos"]:
        if not x.startswith("palabra fuera de los tramos"):
            print(f"  [aviso] {x}")
    if r["errores"]:
        sys.exit("No se escribe el plan: revisa los cortes marcados")
    plan = dict(plantilla, tramos=tramos)
    if a.video_salida:
        plan["salida"] = a.video_salida
    archivos.escribir_json(a.salida, plan)
    print(f"escrito: {a.salida} ({len(tramos)} tramos)")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
