#!/usr/bin/env python3
"""CLI: audiar y corregir la sincronía VOZ ↔ PANTALLA de un plan de fusión.

    python editor/comun/alinear_voz_pantalla.py plan.json \
        --trans editor/crudo/cara_transcripcion_sinfusion.json \
        --ocr editor/crudo/pantalla_ocr_1s.json \
        --salida editor/crudo/alineacion.md [--plan-salida plan_corregido.json]

Compara, tramo a tramo del plan, las palabras dichas (con timestamps) con lo que aparece en el
OCR de la pantalla. Cuando una palabra dicha aparece en pantalla en otro instante del previsto
por el mapeo lineal, mide el desfase y propone mover `p0`/`p1`.

Es una HERRAMIENTA DE PROPUESTA: no reescribe el plan salvo con `--plan-salida`, y aun así solo
con anclas suficientes (2 OCR o 1 ancla explícita). El OCR es una segunda opinión: antes de
aceptar un cambio, confírmalo con una hoja de contacto o con `energia.py` en ese punto.

El plan puede llevar anclas manuales por tramo para eventos que el OCR lee mal:

    {"a0": 8.75, "a1": 14.65, "p0": 5, "p1": 15,
     "anclas": [{"voz": 13.9, "pantalla": 4.0, "nota": "mkdir carpeta-permisos"}]}
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")))
from nucleo import alineacion, archivos, medios, transcripcion  # noqa: E402


def informe(plan, palabras, ocr, max_desfase, umbral, duracion=None):
    """Devuelve (texto, correcciones). `correcciones` mapea índice de tramo -> nuevos p0/p1."""
    lineas = [
        "# Alineación voz ↔ pantalla",
        "",
        "`delta > 0` = la pantalla va POR DELANTE de la voz (se ve antes de que se nombre); "
        "`delta < 0` = va POR DETRÁS.",
        "",
        "| # | Voz | Pantalla plan | Anclas (voz → pantalla, delta) | Propuesta |",
        "|---|---|---|---|---|",
    ]
    correcciones = {}
    for i, t in enumerate(plan["tramos"]):
        anclas = alineacion.anclar(t, palabras, ocr, max_desfase)
        prop = alineacion.proponer(t, anclas, umbral, duracion)
        # Solo se aplica con suficiente evidencia: una ancla escrita a mano en el plan, o dos OCR.
        fiable = any(a["origen"] == "plan" for a in anclas) or sum(
            a["origen"] == "ocr" for a in anclas) >= 2
        if prop and fiable:
            correcciones[i] = prop
        detalles = []
        for a in anclas:
            origen = "plan" if a["origen"] == "plan" else "ocr"
            flag = " **" if abs(a["delta"]) > umbral else ""
            detalles.append(f"{a['token']} {a['voz']:.2f}→{a['pantalla']:.2f} "
                            f"({a['delta']:+.2f}{flag}, {origen})")
        if prop:
            accion = (f"**{prop['tipo']} p0 {t['p0']:.2f}→{prop['p0']:.2f}, "
                      f"p1 {t['p1']:.2f}→{prop['p1']:.2f}**"
                      + ("" if fiable else " (solo OCR: no aplicar sin confirmar)"))
        else:
            accion = "—"
        lineas.append(f"| {i + 1} | {t['a0']:.2f}-{t['a1']:.2f} | {t['p0']:.2f}-{t['p1']:.2f} | "
                      f"{'<br>'.join(detalles) or '—'} | {accion} |")
    lineas += [
        "",
        f"**{len(correcciones)} de {len(plan['tramos'])} tramos proponen cambio.**",
        "Revisa cada propuesta con una hoja de contacto antes de escribir `--plan-salida`.",
        "",
    ]
    return "\n".join(lineas), correcciones


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("plan")
    ap.add_argument("--trans", required=True, help="JSON de transcripción con timestamps por palabra")
    ap.add_argument("--ocr", required=True, help="JSON de editor/comun/leer_pantalla.py")
    ap.add_argument("--desfase", type=float, default=10.0, help="máxima búsqueda de una ancla, en s")
    ap.add_argument("--umbral", type=float, default=1.0, help="desfase a partir del cual avisar, en s")
    ap.add_argument("--salida", help="informe Markdown")
    ap.add_argument("--plan-salida", help="escribe el plan con las correcciones fiables aplicadas")
    a = ap.parse_args()

    plan = archivos.leer_json(a.plan)
    segmentos = transcripcion.cargar_segmentos(a.trans)
    palabras = transcripcion.palabras(segmentos)
    ocr = archivos.leer_json(a.ocr)
    duracion = medios.duracion(plan["pantalla"])
    texto, correcciones = informe(plan, palabras, ocr, a.desfase, a.umbral, duracion)
    print(texto)
    if a.salida:
        archivos.escribir_texto(a.salida, texto)
        print(f"escrito: {a.salida}")
    if a.plan_salida:
        nuevo = archivos.leer_json(a.plan)
        for i, prop in correcciones.items():
            nuevo["tramos"][i]["p0"] = prop["p0"]
            nuevo["tramos"][i]["p1"] = prop["p1"]
        archivos.escribir_json(a.plan_salida, nuevo)
        print(f"escrito: {a.plan_salida} ({len(correcciones)} tramos ajustados)")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
