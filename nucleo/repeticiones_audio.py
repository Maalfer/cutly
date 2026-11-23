"""Detección forense de tomas repetidas **en el audio**, sin fiarse de Whisper.

Motivación (caso real 2026-11-23): el VAD de Whisper fusionó dos tomas del gancho en una sola
frase y la transcripción normal solo mostraba una copia. La forma de descubrirlo fue correlacionar
un motivo corto de audio contra el resto: el fragmento «Hoy vas a» de 3.5 s reaparecía en 8.5 s con
correlación 0.88. Esa señal física no depende del modelo de lenguaje ni de sus errores.

Uso típico: `editor/comun/repeticiones_audio.py VIDEO --desde 0 --hasta 30`.

Esta función SOLO propone candidatos: un eco, un efecto o una música que se repite también dan
correlación alta. Confirma siempre con energía (nucleo.audio) y con la transcripción sin fusión
antes de cortar.
"""
import math

import numpy as np


def envolvente(audio, sr=16000, hop=160):
    """RMS por ventana de 10 ms (para comparar motivos sin que afecte la fase exacta)."""
    n = len(audio) // hop
    if not n:
        return np.array([], dtype=np.float64)
    fr = audio[:n * hop].reshape(n, hop).astype(np.float64)
    return np.sqrt((fr ** 2).mean(axis=1))


def correlacion(needle, hay):
    """Correlación normalizada de `needle` contra cada posición de `hay` (longitud len(hay)-len(needle)+1).

    Se normaliza por la energía local para que un tramo más fuerte no parezca mejor match.
    """
    n = len(needle)
    if n == 0 or len(hay) < n:
        return np.array([], dtype=np.float64)
    size = 1 << (len(hay) + n - 1).bit_length()
    c = np.fft.irfft(np.fft.rfft(hay, size) * np.fft.rfft(needle[::-1], size), size)[:len(hay) + n - 1]
    acum = np.concatenate(([0.0], np.cumsum(hay.astype(np.float64) ** 2)))
    den = np.sqrt((acum[n:] - acum[:-n]) * float(np.dot(needle, needle))) + 1e-12
    return c[n - 1:n - 1 + len(hay) - n + 1] / den


def buscar(audio, sr=16000, desde=0.0, hasta=None, motivo=0.5, paso=0.5, ventana=40.0,
           umbral=0.65, min_sep=1.0, min_dur=0.25):
    """Busca motivos que reaparecen en otro momento.

    Devuelve una lista de dicts ``{t0, t1, match, corr}`` en segundos, deduplicada y ordenada
    por tiempo. `min_sep` evita que el propio motivo (correlación 1.0) cuente como repetición.
    """
    e = envolvente(audio, sr)
    if not len(e):
        return []
    paso_f = max(1, round(paso * sr / 160))
    nmot = max(1, round(motivo * sr / 160))
    hz = sr / 160.0  # ventanas por segundo
    fin = len(e) / hz
    t1_lim = min(hasta if hasta is not None else fin, fin)
    out = []
    t = max(0.0, desde)
    while t + motivo <= t1_lim:
        i0 = int(t * hz)
        needle = e[i0:i0 + nmot]
        # Un motivo con silencio no dice nada (correlación de ceros).
        if len(needle) == nmot and float(np.std(needle)) > 1e-5:
            j0 = max(0, i0 - int(min_sep * hz))
            j1 = min(len(e), int((t + ventana) * hz))
            hay = e[j0:j1]
            r = correlacion(needle, hay)
            if len(r):
                # El propio motivo y sus inmediatos están a < min_sep; el resto, si pasan el umbral.
                candidatos = [(k, float(v)) for k, v in enumerate(r)
                              if v >= umbral and abs((j0 + k) - i0) / hz >= min_sep]
                # Agrupar picos cercanos (la misma repetición vista desde varias ventanas).
                agrupados = []
                for k, v in candidatos:
                    tk = (j0 + k) / hz
                    if agrupados and tk - agrupados[-1][0] < min_sep / 2:
                        if v > agrupados[-1][1]:
                            agrupados[-1] = (tk, v)
                    else:
                        agrupados.append((tk, v))
                for tk, v in agrupados:
                    out.append({"t0": round(t, 3), "t1": round(t + motivo, 3),
                                "match": round(tk, 3), "corr": round(v, 3)})
        t += paso_f / hz
    # Deduplicar agrupando motives consecutivos que apuntan al mismo match.
    out.sort(key=lambda d: (d["match"], d["t0"]))
    final = []
    for d in out:
        if final and abs(d["match"] - final[-1]["match"]) < min_sep / 2 and \
           abs(d["t0"] - final[-1]["t0"]) < paso * 1.5:
            if d["corr"] > final[-1]["corr"]:
                final[-1] = d
        else:
            final.append(d)
    return [d for d in final if d["t1"] - d["t0"] >= min_dur]
