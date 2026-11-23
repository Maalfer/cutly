#!/usr/bin/env python3
"""CLI: comprueba que ningún corte del plan parte una palabra y que no quede voz huérfana.

    python editor/comun/verificar_cortes.py plan.json --trans transcripcion.json [--apretar]

Con `--apretar` valida ALSO los trozos que `nucleo.cortes.apretar()` va a renderizar
(quita pausas dentro de un tramo: otro sitio donde una sílaba floja puede caer fuera).
Como los tiempos de Whisper tienen error, un «aviso» se confirma siempre con:

    python editor/comun/energia.py CARA.mp4 T0 T1
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")))
from nucleo import archivos, audio, cortes, medios, transcripcion, validacion  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("plan")
    ap.add_argument("--trans", required=True, help="JSON de transcripción con timestamps por palabra")
    ap.add_argument("--tolerancia", type=float, default=validacion.TOL)
    ap.add_argument("--apretar", action="store_true", help="validar también los trozos tras quitar pausas")
    a = ap.parse_args()

    plan = archivos.leer_json(a.plan)
    palabras = transcripcion.palabras(transcripcion.cargar_segmentos(a.trans))
    tramos = plan["tramos"]
    if a.apretar:
        ajuste = plan.get("apretar") or {"pausa_max": 0.25, "margen_antes": 0.04, "margen_despues": 0.06}
        tramos = cortes.apretar(tramos, cortes.mascara_voz(plan["cara"]), ajuste["pausa_max"],
                                ajuste["margen_antes"], ajuste["margen_despues"])
    rms, hf = audio.energia(medios.audio_mono(plan["cara"]))
    r = validacion.revisar(palabras, tramos, a.tolerancia, rms, hf)
    print(f"{len(tramos)} tramos, {len(palabras)} palabras, {r['palabras_usadas']} dentro de los tramos")
    for x in r["errores"]:
        print(f"  [ERROR] {x}")
    for x in r["avisos"]:
        print(f"  [aviso] {x}")
    if r["errores"]:
        sys.exit("CORTES NO VÁLIDOS: una palabra queda partida")
    print("CORTES VÁLIDOS (confirma los avisos con energia.py)")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
