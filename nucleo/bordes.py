"""Afinado de cortes con energía: el valle entre dos palabras manda, no el timestamp de Whisper.

Los timestamps por palabra tienen error de 50-500 ms y a menudo se estiran sobre silencios
(«vas» de 6.48 a 9.12 en el gancho, cuando la voz real empieza en 8.93). Cortar en esos tiempos
deja sílabas a medias. Aquí buscamos, alrededor del tiempo aproximado, la ventana de 30 ms con
menos energía (rms y alta frecuencia), que es el hueco acústico real entre palabras.
"""
import numpy as np

PASO = 0.01          # 10 ms por trama, como nucleo.audio.energia
VENTANA = 0.18       # búsqueda por defecto alrededor del tiempo dado
ANCHO = 3            # media de 3 tramas para no elegir un hueco de un solo sample


def _nivel(rms, hf, i):
    """Nivel combinado en dB, con la alta frecuencia al mismo peso (sibilantes finales)."""
    return float(max(rms[i], hf[i] + 4))


def valle(rms, hf, t, ventana=VENTANA, antes=None, despues=None, ancho=ANCHO):
    """Instante (s) del valle de energía más cercano a `t` dentro de [t-ventana, t+ventana].

    `antes`/`despues` acotan la búsqueda para no pasar por encima de la palabra que queremos
    conservar (p. ej. `despues=ini+0.02` al afinar un inicio).
    """
    lo = max(0.0, t - ventana, antes if antes is not None else 0.0)
    hi = min(len(rms) * PASO - ancho * PASO, t + ventana,
             despues if despues is not None else len(rms) * PASO)
    i0, i1 = int(round(lo / PASO)), int(round(hi / PASO))
    if i1 <= i0:
        return round(t, 2)
    scores = [np.mean([_nivel(rms, hf, i + k) for k in range(ancho)]) for i in range(i0, i1)]
    k = int(np.argmin(scores))
    return round((i0 + k) * PASO, 2)


def inicio(rms, hf, ini_palabra, ventana=VENTANA):
    """Corte de entrada: valle justo ANTES de la primera palabra (nunca dentro de ella)."""
    return valle(rms, hf, ini_palabra - 0.04, ventana,
                 despues=ini_palabra - 0.01)


def fin(rms, hf, fin_palabra, ventana=VENTANA):
    """Corte de salida: valle justo DESPUÉS de la última palabra (nunca dentro de ella)."""
    return valle(rms, hf, fin_palabra + 0.04, ventana,
                 antes=fin_palabra + 0.01)
