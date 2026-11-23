#!/usr/bin/env python3
"""CLI: LEER lo que se ve en la pantalla de un vídeo (OCR cuadro a cuadro).

    python editor/comun/leer_pantalla.py VIDEO --cada 5 --desde 0 --hasta 120 \
        --recorte 1080:1271:0:649 --buscar chown --salida editor/crudo/pantalla_ocr.json

Sirve para comprobar que la pantalla muestra SOLO lo que se narra (p. ej. que no aparece
`chown` en ningún momento) y para emparejar cada frase con el instante de pantalla correcto.
Un candidato de edición NUNCA se decide solo por OCR: el OCR falla con fuentes finas y con
terminales; úsalo como una segunda opinión junto a la transcripción y la energía.

Sin dependencias nuevas: usa el OCR de Windows (`winsdk`, ya instalado en este equipo); si no
está, usa el Tesseract que ya trae cutly para la VM (`crear-shots/herramientas/vm/anfitrion.py`).
"""
import argparse
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")))
from nucleo import medios  # noqa: E402
from nucleo.ffmpeg import FFMPEG  # noqa: E402


def instantes(cada, desde=0.0, hasta=None, dur=None):
    """Instantes a muestrear, NUNCA más allá del final del vídeo.

    Error real del 2026-11-23: sin `--hasta`, el bucle original (`while hasta is None or t < hasta`)
    no terminaba y siguió pidiendo fotogramas hasta 8280 s en un Short de 114 s. Siempre hay que
    acotar por la duración del archivo, aunque el usuario no pase `--hasta`.
    """
    if cada <= 0:
        raise ValueError("`cada` debe ser > 0")
    tope = hasta if hasta is not None else dur
    if tope is None:
        raise ValueError("hay que conocer la duración del vídeo o pasar `--hasta`")
    if dur is not None:
        tope = min(tope, dur)
    salida = []
    t = desde
    while t < tope:
        salida.append(round(t, 2))
        t += cada
    return salida


def limpio(texto):
    """Una sola línea, sin espacios raros."""
    return " ".join((texto or "").split())


def momentos(textos, termino=None):
    """Filtra los instantes donde aparece `termino` (o devuelve todos si no hay término).

    `textos`: lista de ``{"t": float, "texto": str}``. La búsqueda es por palabras sueltas
    (para que `chown` no case con `chmod`).
    """
    import re
    if not termino:
        return list(textos)
    patron = re.compile(r"\b" + re.escape(termino.lower()) + r"\b")
    return [d for d in textos if patron.search(d["texto"].lower())]


def ocr_windows(ruta):
    """OCR con Windows.Media.Ocr. Devuelve None si el módulo o el motor no está disponible."""
    try:
        from winsdk.windows.media.ocr import OcrEngine
        from winsdk.windows.graphics.imaging import BitmapDecoder
        from winsdk.windows.storage import StorageFile, FileAccessMode
    except Exception:
        return None
    import asyncio

    ruta = os.path.abspath(ruta)  # WinRT no acepta rutas relativas

    async def _leer():
        f = await StorageFile.get_file_from_path_async(ruta)
        s = await f.open_async(FileAccessMode.READ)
        bmp = await (await BitmapDecoder.create_async(s)).get_software_bitmap_async()
        motor = OcrEngine.try_create_from_user_profile_languages()
        if motor is None:
            return None
        return (await motor.recognize_async(bmp)).text

    return asyncio.run(_leer())


def ocr_tesseract(ruta):
    """OCR con el Tesseract de la VM de cutly (o el del PATH). Devuelve None si no hay."""
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "crear-shorts", "herramientas"))
    try:
        from vm.anfitrion import find_tesseract
        exe = find_tesseract()
    except Exception:
        import shutil
        exe = shutil.which("tesseract")
    if not exe:
        return None
    r = subprocess.run([exe, ruta, "stdout", "-l", "eng"], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    return r.stdout if r.returncode == 0 else None


def leer(video, cada=5.0, desde=0.0, hasta=None, recorte=None, trabajo=None, escala=1):
    """Extrae un fotograma cada `cada` segundos y devuelve [{"t", "texto", "metodo"}].

    `escala=2` duplica el fotograma antes del OCR: en terminals con fuente fina Windows OCR
    lee «chmo» en vez de «chmod»; con escala 2 lee el comando completo (medido 2026-11-23).
    """
    video = os.path.abspath(video)
    trabajo = os.path.abspath(trabajo or os.path.join(os.path.dirname(video), "_ocr_frames"))
    os.makedirs(trabajo, exist_ok=True)
    vf = f"crop={recorte}" if recorte else "scale=1080:-1"
    if escala != 1:
        vf += f",scale=iw*{escala}:ih*{escala}"
    out = []
    for t in instantes(cada, desde, hasta, medios.duracion(video)):
        png = os.path.join(trabajo, f"f_{t:07.2f}.png")
        r = subprocess.run([FFMPEG, "-v", "error", "-y", "-ss", f"{t:.3f}", "-i", video,
                            "-frames:v", "1", "-vf", vf, png], capture_output=True, text=True)
        if r.returncode or not os.path.exists(png):
            # El último instante puede caer justo tras el final del vídeo: no es un error del OCR.
            out.append({"t": round(t, 2), "texto": "", "metodo": "sin fotograma"})
            print(f"{t:7.2f}s [sin fotograma]", flush=True)
            continue
        texto = ocr_windows(png)
        metodo = "windows"
        if texto is None:
            texto = ocr_tesseract(png)
            metodo = "tesseract"
        if texto is None:
            texto, metodo = "", "no disponible"
        out.append({"t": round(t, 2), "texto": limpio(texto), "metodo": metodo})
        print(f"{t:7.2f}s [{metodo}]: {out[-1]['texto'][:100]}", flush=True)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("entrada")
    ap.add_argument("--cada", type=float, default=5.0)
    ap.add_argument("--desde", type=float, default=0.0)
    ap.add_argument("--hasta", type=float)
    ap.add_argument("--recorte", help="w:h:x:y para ffmpeg (p. ej. 1080:1271:0:649)")
    ap.add_argument("--escala", type=int, default=1, help="escalado antes del OCR (2 recomienda en terminales)")
    ap.add_argument("--buscar", help="listar solo los instantes donde aparece esta palabra")
    ap.add_argument("--salida", help="JSON con la línea de tiempo del OCR")
    ap.add_argument("--trabajo", help="carpeta de fotogramas temporales")
    ap.add_argument("--conservar", action="store_true", help="no borrar los fotogramas temporales")
    a = ap.parse_args()
    datos = leer(a.entrada, a.cada, a.desde, a.hasta, a.recorte, a.trabajo, a.escala)
    if a.buscar:
        datos = momentos(datos, a.buscar)
        print(f"\n--- instantes con «{a.buscar}»: {len(datos)} ---")
        for d in datos:
            print(f"{d['t']:7.2f}s: {d['texto'][:200]}")
    if a.salida:
        with open(a.salida, "w", encoding="utf-8") as f:
            json.dump(datos, f, indent=2, ensure_ascii=False)
        print(f"escrito: {a.salida}")
    if a.conservar:
        print("fotogramas temporales conservados")
    else:
        import shutil
        trabajo = a.trabajo or os.path.join(os.path.dirname(os.path.abspath(a.entrada)), "_ocr_frames")
        shutil.rmtree(trabajo, ignore_errors=True)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
