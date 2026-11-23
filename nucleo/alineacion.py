"""Alineación VOZ ↔ PANTALLA para planes de fusión de cara y pantalla.

El montaje usa un mapeo lineal por tramo: la voz [a0,a1] se reparte sobre la pantalla [p0,p1],
de modo que una palabra dicha en `v` debería verse en pantalla en
    p0 + (v - a0) * (p1 - p0) / (a1 - a0).
Ese mapeo supone que el usuario narra exactamente mientras ejecuta, y en la práctica se desvía
unos segundos (teclea antes de hablar, comenta una salida que ya estaba, etc.).

Este módulo NO recorta nada: compara las palabras de la transcripción con el OCR de la pantalla,
mide el desfase de cada "ancla" (una palabra dicha que además aparece en pantalla) y propone
mover p0/p1. Las reglas son puras (sin ffmpeg ni modelos) para poder testearlas y para que el
mismo código sirva en cualquier vídeo:

  - `palabras_clave()`: descarta conectores y palabras de narración que nunca se ven en una
    terminal; conserva comandos, números, rutas y salidas.
  - `anclar()`: para cada ancla, busca en el OCR la aparición más cercana al instante predicho
    por el plan y devuelve el desfase (positivo = la pantalla va POR DELANTE de la voz).
  - `proponer()`: con una sola ancla desplaza la ventana; con varias ajusta también la velocidad
    (regresión lineal) si eso reduce el error. Nunca propone una ventana vacía ni invertida.
  - El plan puede traer `anclas` explícitas `[{"voz": t, "pantalla": t, "nota": "..."}]` para
    fijar eventos que el OCR lee mal (p. ej. `chmod u-r` leído como `chmo`). Son las de mayor
    confianza y se usan antes que las automáticas.
"""
import difflib
import re
import statistics
import unicodedata

# Palabras que se oyen mucho pero no son anchas: son narración, no texto de pantalla.
VACIAS = {
    "ahora", "aqui", "asi", "bien", "cambiar", "carpeta", "como", "configurar", "cual", "cuando",
    "darle", "dejar", "dentro", "dice", "dicho", "ejemplo", "ejecutar", "entrar", "esa", "ese",
    "esta", "este", "fichero", "forma", "hacer", "hemos", "hoy", "intentar", "luego", "mismo",
    "mirar", "miramos", "mucho", "nada", "nuevo", "otra", "otro", "para", "paso", "poder",
    "porque", "primero", "probamos", "puede", "puedo", "pues", "quedar", "quiere", "sabes",
    "seguir", "siempre", "sido", "sobre", "solo", "tambien", "tanto", "tiene", "todo", "trabajo",
    "vamos", "veces", "verdad", "voy", "aprender", "comandos", "permisos", "usuario", "usuarios",
    "lectura", "escritura", "ejecucion", "permiso", "premiso", "funcionan", "instante", "apunte",
    "mirando", "acabo", "rapido", "perfecto", "funciona", "probar", "poner", "quitar", "dando",
    "dadas", "damos", "comentar", "palabra", "guia", "privado", "empiezas", "ciberseguridad",
    "pero", "ver", "vemos", "vale", "bueno", "claro", "obviamente", "sabe", "sabes", "menos",
    "mas", "misma", "mismos", "sus", "nuestro", "tengo", "tenemos", "recuperado", "permisos",
}


def normalizar(texto):
    """minúsculas, sin tildes, solo letras/dígitos separados por espacios."""
    t = unicodedata.normalize("NFD", (texto or "").lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return " ".join(re.findall(r"[a-z0-9]+", t))


def palabras_clave(palabras):
    """`palabras`: [(ini, fin, texto)] -> [(ini, fin, token)] con tokens susceptibles de verse.

    Se conservan dígitos sueltos (`644`, `600`) y palabras de 3+ letras que no sean narración.
    Un token repetido en la misma frase (dos `chmod` seguidos) se queda con la última aparición.
    """
    out, vistos = [], {}
    for ini, fin, texto in palabras:
        tok = normalizar(texto)
        if not tok or (len(tok) < 3 and not tok.isdigit()):
            continue
        if tok in VACIAS:
            continue
        vistos[tok] = (ini, fin, tok)
    for tok, triple in vistos.items():
        out.append(triple)
    return sorted(out)


def _parece(token, palabra):
    """Tolerancia para OCR de terminal: `chmod` se lee `chmo`, `notas.txt` se lee `notas . tx`.

    Los números y las palabras cortas tienen que coincidir exactamente (un `600` por un `644`
    sería un error caro). En palabras de 4+ letras basta un prefijo común o una similitud alta.
    """
    if token == palabra:
        return True
    if len(token) < 4 or len(palabra) < 3:
        return False
    if token.startswith(palabra) or palabra.startswith(token):
        return True
    return difflib.SequenceMatcher(None, token, palabra).ratio() >= 0.8


def _en_ocr(ocr, token):
    """Instantes del OCR donde aparece `token` (con tolerancia a recortes del OCR)."""
    salida = []
    for d in ocr:
        palabras = normalizar(d.get("texto", "")).split()
        if any(_parece(token, p) for p in palabras):
            salida.append(d["t"])
    return salida


def instante_predicho(tramo, voz):
    """Instante de pantalla donde el plan dice que debe estar esa palabra de la voz."""
    p0, p1, a0, a1 = tramo["p0"], tramo["p1"], tramo["a0"], tramo["a1"]
    return p0 + (voz - a0) * (p1 - p0) / (a1 - a0)


def anclar(tramo, palabras, ocr, max_desfase=10.0):
    """Anclas del tramo: `{"voz", "token", "predicho", "pantalla", "delta", "origen"}`.

    `delta > 0` significa que la pantalla muestra eso DESPUÉS de que se dice (va retrasada);
    `delta < 0`, que ya se veía antes (va adelantada). Las anclas explícitas del plan mandan.
    """
    res = []
    for a in tramo.get("anclas", []):
        voz, pant = float(a["voz"]), float(a["pantalla"])
        predicho = instante_predicho(tramo, voz)
        res.append({"voz": voz, "token": a.get("nota", "ancla"), "predicho": predicho,
                    "pantalla": pant, "delta": pant - predicho, "origen": "plan"})
    # La deduplicación de palabras_clave se aplica DENTRO del tramo: un mismo `chmod` dicha en
    # tres momentos distintos del vídeo es tres anclas, no una sola (la última).
    en_tramo = [w for w in palabras if tramo["a0"] <= (w[0] + w[1]) / 2 < tramo["a1"]]
    for ini, fin, token in palabras_clave(en_tramo):
        voz = (ini + fin) / 2
        predicho = instante_predicho(tramo, voz)
        candidatos = [t for t in _en_ocr(ocr, token)
                      if predicho - max_desfase <= t <= predicho + max_desfase]
        if not candidatos:
            continue
        pantalla = min(candidatos, key=lambda t: abs(t - predicho))
        res.append({"voz": voz, "token": token, "predicho": predicho,
                    "pantalla": pantalla, "delta": pantalla - predicho, "origen": "ocr"})
    return sorted(res, key=lambda a: a["voz"])


def _ajuste_lineal(anclas):
    """Regresión de pantalla = m*voz + b sobre las anclas. Devuelve (m, b, error_max)."""
    xs = [a["voz"] for a in anclas]
    ys = [a["pantalla"] for a in anclas]
    mx, my = statistics.mean(xs), statistics.mean(ys)
    var = sum((x - mx) ** 2 for x in xs)
    if var < 1e-6:
        return None
    m = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / var
    b = my - m * mx
    err = max(abs(y - (m * x + b)) for x, y in zip(xs, ys))
    return m, b, err


def proponer(tramo, anclas, umbral=1.0, duracion=None):
    """Propón nuevos (p0, p1) o `None` si el tramo ya está alineado.

    Con >=3 anclas y un ajuste lineal mejor que un simple desplazamiento, corrige también la
    velocidad del tramo (el usuario tecleó más despacio de lo que suponía el plan). Si no, solo
    desplaza la ventana la mediana de los desfases, que es robusta a una ancla mal leída por OCR.
    """
    if not anclas:
        return None
    p0, p1 = tramo["p0"], tramo["p1"]
    vel = (p1 - p0) / (tramo["a1"] - tramo["a0"])
    # Las anclas escritas a mano en el plan son eventos que el editor vio y confirmó; las OCR son
    # una segunda opinión que, con historial acumulado en una terminal, tiende a "confirmar"
    # justo el tiempo que el plan ya decía (bucle de retroalimentación, medido en permisos
    # 2026-11-23: `chmod 600` se tecleó en 178-184 y el OCR lo buscaba en 197). Si hay una
    # ancla manual, manda: se ignora el desfase de las OCR para calcular el movimiento.
    manuales = [a for a in anclas if a.get("origen") == "plan"]
    usadas = manuales or anclas
    deltas = [a["delta"] for a in usadas]
    desplazar = statistics.median(deltas)
    tipo = "desplazamiento"
    nuevo0, nuevo1 = p0 + desplazar, p1 + desplazar
    if len(usadas) >= 3:
        fit = _ajuste_lineal(usadas)
        if fit:
            m, b, err = fit
            if 0.4 * vel <= m <= 2.5 * vel and err < max(umbral * 1.5, 1.5):
                op0 = m * tramo["a0"] + b
                op1 = m * tramo["a1"] + b
                if max(abs(d - statistics.mean(deltas)) for d in deltas) > 1.5 * abs(err):
                    tipo, nuevo0, nuevo1 = "velocidad", op0, op1
    if max(abs(nuevo0 - p0), abs(nuevo1 - p1)) <= umbral:
        return None
    # La ventana debe seguir siendo válida y caber en el vídeo de pantalla.
    if nuevo1 - nuevo0 < 0.2 or nuevo0 < 0:
        return None
    if duracion is not None and nuevo1 > duracion:
        exceso = nuevo1 - duracion
        nuevo0, nuevo1 = nuevo0 - exceso, duracion
        if nuevo0 < 0 or nuevo1 - nuevo0 < 0.2:
            return None
    return {"p0": round(nuevo0, 2), "p1": round(nuevo1, 2), "tipo": tipo,
            "anclas": len(anclas), "delta_medio": round(statistics.mean(deltas), 2)}
