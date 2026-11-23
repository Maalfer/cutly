"""Detección de lapsus, tomas repetidas y tartamudeos para edición.

Motivación (lección real, 2026-11-23): Whisper con VAD y contexto previo fusiona tomas
repetidas en una sola frase. En un Short el usuario oyó dos veces el gancho
(«Hoy vas a aprender por fin cómo funcionan los comandos...» + la toma buena), pero la
transcripción normal solo mostraba una copia: la segunda toma quedó translucida como
«de permisos...». La transcripción sin VAD/contexto (`editor/comun/transcribir_sin_fusion.py`)
sí expuso las dos. Por eso este módulo trabaja con **dos transcripciones** y compara.

Entrada: listas de palabras ``[[ini, fin, texto], ...]`` (formato de `transcripcion.palabras`).
Salida: candidatos con ``inicio/fin/tipo/confianza``. NINGÚN candidato se aplica solo:
todos se confirman con energía (nucleo.audio) o escuchando la zona antes de cortar.
"""
import re
import unicodedata
from collections import defaultdict
from difflib import SequenceMatcher


def norm(t):
    """Normaliza para comparar: quita tildes, puntuación y espacios -> tokens en minúsculas."""
    t = unicodedata.normalize("NFD", t.lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    t = re.sub(r"[^a-z0-9ñ ]", " ", t)
    return t.split()


def _tokens(words):
    """Tokens normalizados con su palabra original asociada."""
    out = []
    for w in words:
        for tok in norm(w[2]):
            out.append((tok, w))
    return out


# Marcadores de autocorrección: "chmod, digo vale, para mi usuario...". El usuario se corrige
# a sí mismo y el VAD lo deja como una sola frase; no es contenido, es ruido de edición.
REPARACION = {"digo", "vale", "eh", "em", "o", "sea"}
# Conectores que, encadenados al arrancar, delatan un falso arranque ("Y bien, yo, pues, dentro...").
CONECTORES = {"y", "bien", "yo", "pues", "bueno", "vale", "o", "sea"}


def titubeos(words, pausa=0.12, gap=0.8):
    """Autocorrecciones, palabras repetidas de golpe y conectores titubeantes.

    Completa a `ngrams_repetidos`: este solo ve frases de >= 3 palabras, y los lapsus reales
    suelen ser más cortos («chmod, chmod, digo vale...») o una ristra de conectores al arrancar
    («Y bien, yo, pues...»). Ningún resultado se aplica sin confirmar con energía.
    """
    toks = _tokens(words)
    out = []

    def add(i, j, tipo, texto):
        w0, w1 = toks[i][1], toks[j][1]
        out.append({"inicio": round(w0[0], 3), "fin": round(w1[1], 3),
                    "texto": texto, "tipo": tipo, "confianza": "media"})

    for i in range(1, len(toks)):
        t0, w0 = toks[i - 1]
        t1, w1 = toks[i]
        # "chmod, chmod" con pausa corta: repetición inmediata.
        if t0 == t1 and len(t0) > 2 and 0 <= w1[0] - w0[1] < gap:
            add(i - 1, i, "palabra_repetida", f"{t0} {t1}")
        # "digo vale," seguido de pausa antes de seguir: el usuario se autocorrige.
        if t1 in REPARACION and i + 1 < len(toks):
            sig = toks[i + 1][1]
            if sig[0] - w1[1] >= pausa:
                add(i - 1 if t0 in REPARACION else i, i, "autocorreccion",
                    " ".join(t for t, _ in toks[i - 1:i + 1] if t in REPARACION))

    # Ristra de >= 3 conectores al arrancar una frase (los que van antes del contenido).
    i = 0
    while i < len(toks):
        if toks[i][0] not in CONECTORES:
            i += 1
            continue
        j = i
        while j < len(toks) and toks[j][0] in CONECTORES and toks[j][1][0] - toks[j - 1][1][1] < gap:
            j += 1
        if j - i >= 3:
            add(i, j - 1, "conectores_titubeantes", " ".join(t for t, _ in toks[i:j]))
        i = j if j > i else i + 1
    return out


def duraciones_anomalas(words, factor=3.0, min_dur=0.6):
    """Palabras con duración desproporcionada: firma de Whisper fusionando silencio + otra toma.

    Un «de» de 2,94 s no es una palabra: es un hueco o una repetición que el modelo no
    transcribió. Devuelve la lista de palabras (con duración añadida como 4º campo).
    """
    durs = sorted(w[1] - w[0] for w in words)
    if not durs:
        return []
    med = durs[len(durs) // 2] or 0.2
    return [[w[0], w[1], w[2], round(w[1] - w[0], 3)]
            for w in words if (w[1] - w[0]) > max(min_dur, med * factor)]


def ngrams_repetidos(words, min_n=3, max_n=8, gap_max=15.0, ignorar=None):
    """Frases repetidas en la MISMA transcripción (toma dicha dos veces).

    `ignorar`: conjunto de tokens que no cuentan como repetición (p. ej. términos del
    tutorial que se repiten por diseño: «permiso de lectura»). Se pasa desde el plan.
    Devuelve dicts con ``texto, veces, tiempos`` ordenados por longitud de frase.
    """
    ignorar = ignorar or set()
    toks = _tokens(words)
    seq = [t for t, _ in toks]
    out = []
    for n in range(max_n, min_n - 1, -1):
        pos = defaultdict(list)
        for i in range(len(seq) - n + 1):
            ng = tuple(seq[i:i + n])
            if any(t in ignorar for t in ng):
                continue
            pos[ng].append(i)
        for ng, idxs in pos.items():
            if len(idxs) < 2:
                continue
            # solo si hay dos aparicionesSeparadas por < gap_max y no se solapan
            tiempos = [round(toks[i][1][0], 3) for i in idxs]
            pares = [(tiempos[j], tiempos[j + 1]) for j in range(len(tiempos) - 1)
                     if 0 < tiempos[j + 1] - tiempos[j] <= gap_max]
            if pares:
                out.append({"texto": " ".join(ng), "veces": len(idxs),
                            "tiempos": tiempos, "n": n, "pares": pares})
    # quitar sub-frases de otras más largas en el mismo sitio
    out.sort(key=lambda d: -d["n"])
    filtrado = []
    for d in out:
        if any(d["texto"] in o["texto"] and
               any(abs(t - u) < 0.5 for t in d["tiempos"] for u in o["tiempos"]) for o in filtrado):
            continue
        filtrado.append(d)
    return filtrado


def comparar(normal, sin_fusion, tolerancia=0.35):
    """Palabras que aparecen en `sin_fusion` y que la transcripción normal se comió.

    Alinea por tiempo (tolerancia en s) y por texto; devuelve los huecos de `sin_fusion`
    sin equivalente en `normal`, con ``inicio/fin/texto``. Estos son los candidatos
    más fiables de toma repetida / falso arranque fusionado.
    """
    a, b = _tokens(normal), _tokens(sin_fusion)
    sa = [t for t, _ in a]
    sb = [t for t, _ in b]
    sm = SequenceMatcher(None, sa, sb, autojunk=False)
    fuera = []
    for tag, i0, i1, j0, j1 in sm.get_opcodes():
        if tag in ("insert", "replace") and j1 > j0:
            w0, w1 = b[j0][1], b[j1 - 1][1]
            # descartar si hay una palabra normal en el mismo intervalo de tiempo
            solapadas = [x for x in normal if x[0] <= w1[1] + tolerancia and x[1] >= w0[0] - tolerancia]
            if solapadas:
                continue
            fuera.append({"inicio": round(w0[0], 3), "fin": round(w1[1], 3),
                          "texto": " ".join(sb[j0:j1]), "tipo": "fusionada_por_whisper",
                          "confianza": "media"})
    return fuera


def candidatos(normal, sin_fusion, ignorar=None, gap_max=15.0, factor=3.0):
    """Informe completo: repeticiones, palabras fusionadas y duraciones anómalas.

    Devuelve un dict con tres listas. Es responsabilidad del llamado confirmar cada
    candidato con energía antes de tocar el audio.
    """
    return {
        "repeticiones": ngrams_repetidos(sin_fusion, ignorar=ignorar, gap_max=gap_max),
        "titubeos": titubeos(sin_fusion),
        "fusionadas": comparar(normal, sin_fusion),
        "duraciones_anomalas": duraciones_anomalas(normal, factor=factor),
    }
