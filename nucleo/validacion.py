"""Validación forense de cortes: ninguna palabra puede quedar partida ni huérfana.

Los timestamps de Whisper fallan 50-500 ms, así que esto NO sustituye a `energia.py`: señala
sospechas con una tolerancia y el editor confirma el valle de energía antes de mover el corte.
Pero sí evita el error repetido de cortar «chmod, digo vale» por la mitad o dejar una palabra
suelta entre dos tramos.

Funciones puras sobre `palabras = [(ini, fin, texto)]` y `tramos = [{"a0", "a1", ...}]`.
"""
import re
import unicodedata

TOL = 0.08  # margen de las palabras de Whisper


def normalizar(texto):
    t = unicodedata.normalize("NFD", (texto or "").lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]", "", t)


def _partida(palabra, corte, tolerancia):
    """True si el corte atraviesa la palabra (con tolerancia en los bordes)."""
    ini, fin, _ = palabra
    return ini + tolerancia < corte < fin - tolerancia


def _en_valle(rms, hf, corte):
    """True si el corte cae en un hueco acústico real (aunque Whisper diga que es una palabra)."""
    if rms is None or hf is None:
        return False
    i = int(round(corte * 100))
    return (rms[i] < -45 and hf[i] < -50) if 0 <= i < len(rms) else False


def revisar(palabras, tramos, tolerancia=TOL, rms=None, hf=None):
    """Devuelve {"errores": [...], "avisos": [...], "palabras_usadas": int}.

    - error: el corte atraviesa una palabra SIN estar en un valle de energía.
    - aviso: corte en valle (Whisper alarga la palabra sobre el silencio), palabra rozando el
      corte, o voz que no cae en ningún tramo.
    """
    errores, avisos = [], []
    usadas = set()
    for i, t in enumerate(tramos):
        a0, a1 = t["a0"], t["a1"]
        if a1 <= a0:
            errores.append(f"tramo {i+1}: a1 {a1:.2f} <= a0 {a0:.2f}")
        for lado, corte in (("inicio", a0), ("final", a1)):
            for ini, fin, texto in palabras:
                if _partida((ini, fin, texto), corte, tolerancia):
                    msg = (f"tramo {i+1} {lado} {corte:.2f}s atraviesa «{texto.strip()}» "
                           f"({ini:.2f}-{fin:.2f})")
                    if _en_valle(rms, hf, corte):
                        avisos.append(msg + ": corte en valle de energía (Whisper alarga la palabra)")
                    else:
                        errores.append(msg)
                elif ini - tolerancia <= corte <= fin + tolerancia:
                    avisos.append(f"tramo {i+1} {lado} {corte:.2f}s roza «{texto.strip()}» "
                                  f"({ini:.2f}-{fin:.2f}): afina con energia.py")
        for k, (ini, fin, texto) in enumerate(palabras):
            if ini < a1 - tolerancia and fin > a0 + tolerancia:
                usadas.add(k)
    # Voz que no cae en ningún tramo: es un lapsus que se quedó fuera... o una frase perdida.
    for k, (ini, fin, texto) in enumerate(palabras):
        if k in usadas:
            continue
        centro = (ini + fin) / 2
        if any(t["a0"] - tolerancia <= centro <= t["a1"] + tolerancia for t in tramos):
            usadas.add(k)
        else:
            avisos.append(f"palabra fuera de los tramos: {centro:.2f}s «{texto.strip()}» "
                          "(¿lapsu deliberado o frase olvidada?)")
    return {"errores": errores, "avisos": avisos, "palabras_usadas": len(usadas)}


def resumen(tramos):
    """Texto corto de los tramos, para el log de cortes."""
    return "; ".join(f"{t['a0']:.2f}-{t['a1']:.2f}" for t in tramos)
