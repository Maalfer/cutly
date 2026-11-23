"""Cortes: registro histórico (`anotar`) y regla de montaje compartida (`apretar`).

`anotar` es el APPEND de editor/videos-editados/_cortes.log que usan directos y shorts; `apretar` quita
las pausas muertas dentro de un tramo y ajusta el mapeo de pantalla en consecuencia;
es la regla de estilo del usuario medida en su re-edición (editor/shorts/METODOLOGIA-FUSION-CARA.md).
Vive aquí para que `fusionar_cara_pantalla.py` y `verificar_cortes.py` apliquen EXACTAMENTE la misma
lógica: antes el verificador la copiaba importando un script, y un cambio en uno no llegaba al otro.
"""
import os

from nucleo import audio, formato, medios, rutas

FPS = formato.FPS
LOG = os.path.join(rutas.SALIDA, "_cortes.log")


def anotar(texto):
    """Añade `texto` al final del registro de cortes (APPEND). Es lo único que permite auditar o rehacer un
    vídeo después: SOLO se añade al final, nunca se recrea ni se reescribe."""
    os.makedirs(rutas.SALIDA, exist_ok=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(texto)


def mascara_voz(cara):
    """Voz cada 10 ms en el audio de la cara (ver nucleo.audio.mascara_voz)."""
    return audio.mascara_voz(*audio.energia(medios.audio_mono(cara)))


def apretar(tramos, voz, pausa_max, m_antes, m_despues):
    """Fuera TODA pausa entre frases de más de `pausa_max`; se deja `m_antes` antes de cada arranque y
    `m_despues` tras cada final. Un tramo sin voz (p. ej. una espera dramática) desaparece. La pantalla
    de cada trozo sale del mismo mapeo lineal del tramo, así que la sincronía se mantiene."""
    out = []
    for t in tramos:
        a0, a1 = t["a0"], t["a1"]
        if t.get("apretar") is False:
            # Bordes afinados a mano (p. ej. una sílaba final floja que la máscara toma por chasquido): tal cual.
            out.append(dict(t))
            continue
        idx = [k for k in range(int(a0 * 100), int(a1 * 100)) if k < len(voz) and voz[k]]
        if not idx:
            print(f"  (tramo sin voz eliminado: {a0:.2f}-{a1:.2f}s {t.get('nota', '')})")
            continue
        grupos, ini, prev = [], idx[0], idx[0]
        for k in idx[1:]:
            if (k - prev) / 100 > pausa_max:
                grupos.append((ini, prev))
                ini = k
            prev = k
        grupos.append((ini, prev))
        for g0, g1 in grupos:
            s = max(a0, g0 / 100 - m_antes)
            e = min(a1, (g1 + 1) / 100 + m_despues)
            if e - s < 2 / FPS:
                continue
            piece = dict(t, a0=s, a1=e)
            if t["abajo"] == "pant":
                vel = (t["p1"] - t["p0"]) / (a1 - a0)
                piece["p0"] = t["p0"] + (s - a0) * vel
                piece["p1"] = t["p0"] + (e - a0) * vel
            out.append(piece)
    return out
