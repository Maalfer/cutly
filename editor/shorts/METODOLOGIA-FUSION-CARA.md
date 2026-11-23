# Fusionar CARA + PANTALLA en un Short final

> **Cuándo aplica:** el usuario pasa DOS vídeos verticales 1080×1920 (normalmente arrastrándolos a las ranuras
> "Cara" y "Pantalla" de la sección «Cara + pantalla» de cutly estudio, que lanza `/fusionar-cara-pantalla <cara> <pantalla>`;
> si no vienen como argumentos: `python editor/comun/material.py ruta cara|pantalla`). Abajo, `cara.mp4` y
> `pantalla.mp4` son nombres de ejemplo:
> - **pantalla** (p. ej. `crudo/pantalla.mp4`): el Short mudo ya construido (normalmente con `short_desde_toma.py`),
>   con la banda negra de 760 px arriba (las pantallas antiguas, de 648: ver `pantalla_y`);
> - **cara** (p. ej. `crudo/cara.mp4`): el usuario grabado arriba hablando, **con su voz**, y el resto en negro.
>   A veces, en algún tramo, la parte de abajo enseña su propia pantalla (p. ej. su PowerShell).
>
> **Encargo:** juntarlos para que la cara quede en el hueco negro y el Short quede "perfecto".
>
> Validado el 2026-11-19 con el Short de SSH (`short_Entrar-Por-SSH-Sin-Saber-La-Contrasena_editado.mp4`): el
> usuario lo dio por muy bueno. **Y el 2026-11-20 con el de masscan** (`short_Escanea-Toda-Tu-Red-En-Segundos_…`):
> "ha quedado perfecto, es así justo como quiero que se hagan este tipo de vídeos siempre" (banda de la cara de 760,
> subtítulos, sin palabras comidas). Detalle de cada corte en `videos-editados/_cortes.log`.
>
> **Lo que se entrega siempre:** el Short montado (`short_<Titulo>_editado.mp4`) Y subtitulado
> (`…_editado_subtitulado.mp4`, el que se publica). La fusión no acaba sin subtítulos (§6).

## La realidad de este material (no es un error, es así siempre)

1. **No cuadran las duraciones** (ejemplo: cara 202 s, pantalla 179,5 s). El usuario narra en directo mirando la
   pantalla, pero se equivoca y **repite frases**, hace pausas, y a veces se para a enseñar algo en su ordenador.
2. **Tomas repetidas**: la misma frase empezada 2-3 veces ("Pues aquí viene lo interesante…"), o solo la segunda
   mitad de una frase repetida, o una palabra en falso ("Tal… Tal y como se puede ver"). Hay que quitarlas todas.
3. **Insertos de su pantalla** debajo de la cara (ejemplo: PowerShell con `python -c "print('A'*300)"`): **el usuario
   los quiere en el vídeo**, son un añadido que lo mejora. En ese tramo se ve la parte de abajo de la grabación de
   cara en vez de la pantalla de la VM.
4. **La cara no mide lo mismo que la banda (760 px)**: en sus grabaciones ocupa 758-814 px. Se recorta (sin escalar,
   para no deformarla) para que la banda mida EXACTAMENTE 760. Si mide menos de 760, no cabe: avísale.
5. **La pantalla es muda** y la voz está en el vídeo de cara.

## Principio: la VOZ manda, la pantalla se adapta

La narración no se acelera ni se deforma: se corta por frases buenas. Cada frase se pone sobre el momento de
pantalla del que habla, acelerando o ralentizando ese tramo de pantalla para que dure lo mismo que la frase:
- tecleo largo y silencioso → acelerado (×2-×3,5 se ve natural; el autocompletado ya enseña el comando entero);
- salida estática que se comenta largo → ralentizada (×0,75-×1) o alargada;
- cada **momento clave** cae justo cuando se nombra: "puerto 22" ↔ aparece `22/tcp open`; "ejecuto este comando"
  ↔ Enter; "ya estamos dentro" ↔ la shell remota.

## Estilo de corte del usuario: lo más al grano posible (medido)

El 2026-11-19 el usuario re-editó a mano el Short que hizo el agente (`ssh vuln.mp4`, 73,4 s, frente a los 90,5 s
del agente) "para que vaya lo más al grano posible". Se emparejó fotograma a fotograma con la versión del agente y se
midió la energía del audio en cada corte. Esto es lo que hace, y lo que hay que hacer por defecto:

| Qué | Versión del agente | Versión del usuario → **regla** |
|---|---|---|
| Pausas entre frases | 23 pausas ≥ 150 ms (mediana 380 ms) | **Solo 3, la mayor de 290 ms.** Corta toda pausa > ~0,25 s, también dentro de la misma frase ("habilitado. ✂ Pero yo no sé…", "el comando ✂ id") |
| Margen alrededor de la voz | — | **0-90 ms** (casi siempre 0-30 ms antes de arrancar, hasta ~60 ms tras acabar). Cortes pegados a la palabra |
| Silencio inicial | 0 ms tras recortar | **0 ms**: arranca en la primera sílaba ("Hoy…") |
| Pausa dramática tras "ejecuto este comando" (3,6 s) | se dejaba | **Fuera.** Del Enter se salta directamente a la conexión ("y vemos cómo de repente…") |
| Relleno de ambiente tras una frase (3,4 s) | se dejaba para respirar | **Fuera** |
| Conector titubeante ("Y… lo interesante") | se dejaba | **Fuera el "Y"** cuando va separado por un micro-hueco de la frase: "Lo interesante es que…" |
| Final | corte seco | **Corte justo tras la última palabra + fundido a negro de ~0,25 s** (imagen y audio) |
| Volumen | −19,4 LUFS | **≈ −14 LUFS** (lo subió +5 dB, ganancia uniforme, sin compresión) |
| Velocidad, encuadre, sincronía, inserto del PowerShell | — | **Intactos.** Solo cortó: cada trozo suyo coincide fotograma a fotograma con el del agente |

Consecuencia práctica: `fusionar_cara_pantalla.py` ya aplica todo esto por defecto. Aprieta pausas con la energía
del audio, quita los tramos sin voz, normaliza a −14 LUFS con techo de −1 dBTP (la versión a mano llegaba a
+1,9 dBTP, saturando un poco) y añade el fundido final. Al rehacer el Short así, salió de 73,2 s, con un 99,5 % de
texto igual al de la re-edición del usuario y la sincronía intacta. Lo único que sigue siendo decisión a mano es
quitar conectores titubeantes ("Y…") y elegir tomas.

**Pico real vs pico medido (2026-11-23):** con `loudnorm` a TP=−1 dBTP el AAC final quedó en −0,3 dBTP (el
verificador tolera hasta −0,5). El plan admite `"tp": -1.2` para dejar margen; baja el LUFS unas décimas, pero
mantiene -14 LUFS dentro de la banda y el pico final por debajo del límite. Úsalo cuando `verificar_short.py`
marque «volumen» solo por el pico.

## Helpers forenses: leer el vídeo antes de cortar (2026-11-23)

Un Rails/Short puede oírse bien y estar mal montado. Estos cuatro helpers son obligatorios antes de dar por buen
un plan; todos proponen candidatos, ninguno corta por su cuenta:

| Helper | Qué ve | Cuándo usarlo |
|---|---|---|
| `python editor/comun/transcribir.py VIDEO` | Palabras con VAD (la que se usa para subtitular). | Siempre. |
| `python editor/comun/transcribir_sin_fusion.py VIDEO` | Las MISMAS palabras sin VAD ni contexto: expone tomas repetidas que el VAD fusiona. | Siempre, en paralelo a la anterior. Sin ella no se vio el gancho duplicado. |
| `python editor/comun/repeticiones_audio.py VIDEO --desde 0 --hasta 30` | Repeticiones **físicas** de audio por correlación de envolventes, sin modelo de lenguaje. | Si dos pasadas de Whisper no coinciden o sospechas de un lapsus. En el gancho: motivo de 3,5 s repetido en 8,5 s, corr 0,88. |
| `python editor/comun/leer_pantalla.py VIDEO --cada 3 --recorte 1080:1271:0:649 --buscar chown` | OCR de lo que aparece en pantalla, con filtro por palabra. | Para que la pantalla no muestre nada de lo que no se habla (p. ej. `chown`) y para emparejar comandos con frases. |

`nucleo/lapsos.py` (integrado en `analizar_fusion.py informe --sin-fusion`, sección §4b) reúne las tres primeras
señales: frases repetidas, palabras que Whisper fusionó, duraciones anómalas, palabras repetidas de golpe
(«chmod, chmod»), autocorrecciones («digo, vale») y ristras de conectores («Y bien, yo, pues»).
**Regla de oro:** cada candidato se confirma con `editor/comun/energia.py` (o con dos pasadas que coincidan) antes
de tocar el plan. Los [FALTA] del comparador en términos técnicos (`u más w` → «», `11hmod` → «cdx mod») son
errores conocidos de Whisper: contrasta con la transcripción sin fusión antes de culpar a un corte.

## Flujo (en este orden)

### 1. Transcribir la voz (turbo + VAD) **y sin VAD**
```bash
python editor/comun/transcribir.py editor/crudo/cara.mp4        # -> crudo/cara_transcripcion.json/.srt/.txt
python editor/comun/transcribir_sin_fusion.py editor/crudo/cara.mp4  # -> crudo/cara_transcripcion_sinfusion.json
```
En CPU tarda ~1 min por cada 1,7 min de audio; lánzalo en segundo plano. Modelo y por qué: `editor/comun/BENCHMARK-WHISPER.md`.

**La segunda transcripción es obligatoria.** Whisper con VAD y contexto previo *fusiona* tomas repetidas: si el usuario
dice dos veces «Hoy vas a aprender por fin cómo funcionan los comandos...», la transcripción normal solo muestra una
copia y la segunda queda translucida («de permisos...»). Sin VAD/contexto aparecen las dos y se puede cortar la primera.
Lección real de 2026-11-23: el gancho salía dos veces en el Short y la transcripción normal no lo veía. `nucleo/lapsos.py`
compara ambas y genera los avisos de la §4b. Un candidato NUNCA se corta solo por la transcripción: confirma con energía
(`energia.py`) y, si dos pasadas no coinciden, no lo toques (ver `editor/directos/CLAUDE.md` §7).

### 2. Medirlo todo antes de cortar nada
```bash
python editor/shorts/analizar_fusion.py informe editor/crudo/cara.mp4 editor/crudo/pantalla.mp4 \
       --trans editor/crudo/cara_transcripcion.json \
       --sin-fusion editor/crudo/cara_transcripcion_sinfusion.json   # -> crudo/cara.fusion.md
```
El informe da:
- alto real de la banda de la cara y **tramos con su pantalla debajo** (insertos que se conservan);
- banda de la pantalla (y si es antigua, de 648, el `pantalla_y` para el plan) y sus **eventos**: cambios grandes (Enter, salida, cambio de plano) y tramos quietos;
- **bloques de voz por energía** con su texto. La energía es la verdad: Whisper inventa "Gracias" en los silencios
  y a veces se traga un falso arranque;
- **avisos**: tomas repetidas (vale la última), segunda mitad repetida (empalmar), ruidos cortos (chasquidos).

Completa el mapa de pantalla con hojas de contacto (qué comando hay en pantalla en cada momento):
```bash
python editor/shorts/analizar_fusion.py hojas editor/crudo/pantalla.mp4 [--desde 40 --hasta 75] [--cada 1]
#   -> editor/crudo/hojas/hoja_<T>.png, 6x5 fotogramas; casilla fila r, columna c = T + (6r + c) * cada
```
Primero una pasada entera con `--cada 3` para ver la estructura y después `--cada 1` en las zonas clave (Enter,
resultados). Así se llegó a esta tabla en el caso real:

| Pantalla (s) | Qué pasa |
|---|---|
| 0-20,5 | tecleo de `nmap` |
| 25,0 | resultado (22/tcp) |
| 31,3-46 | `PASS=$(python3 …)` |
| 46-87,4 | tecleo `sshpass … id` |
| 87,5 | salida `uid=1000(alice)` |
| 92,8-102,7 | listener `nc -lvnp 4444` |
| 102,7-157 | tecleo del comando final, Enter ~156,6 |
| 163,6 | conexión en el listener |

### 3. Decidir el guion de voz
Por cada bloque: ✅ se queda, ❌ toma fallida, ✂️ parte. Reglas:
- De varias tomas de la misma frase, **la última buena**, salvo que una anterior diga algo que la última no repite.
- Si repitió solo la **segunda mitad**: primera toma hasta justo antes de esa mitad + la repetición.
- Fuera: falsos arranques ("Tal."), chasquidos y **conectores titubeantes** separados por un micro-hueco
  ("Y… lo interesante" → "Lo interesante"). Localiza el hueco con `editor/comun/energia.py` y empieza el tramo justo antes de la
  palabra buena.
- **Sin pausas dramáticas ni de respiro:** el usuario las quita todas (ver tabla de arriba). No hace falta
  recortarlas a mano en el plan: los tramos pueden ir holgados, porque el script aprieta las pausas solo.
- El gancho empieza en la primera sílaba.

### 4. Afinar cada corte a 10 ms
Los timestamps de Whisper fallan entre 50 y 500 ms. Por cada corte:
```bash
python editor/comun/energia.py editor/crudo/cara.mp4 85.0 86.2
```
Corta en el valle entre palabras. **Las sibilantes ("pass") tienen rms bajo pero `hf` alto**: la palabra acaba
donde cae el `hf`, no el rms. Error real: cortar en 85,233 s se comió "pass" (acababa en 85,60 s).
Evita cortar dentro de un chasquido o una respiración.

### 4b. Rehacer desde 0 (caso real: permisos, 2026-11-23)
Cuando el vídeo tiene lapsus o la voz y la pantalla no encajan, **no partes del plan anterior**: reconstruye los
tramos desde la transcripción sin VAD + la energía, y valida cada corte ANTES de renderizar (el render tarda minutos
y un error se paga dos veces):

```bash
python editor/comun/transcribir.py editor/crudo/cara.mp4 --salida editor/crudo/cara_rehacer_normal
python editor/comun/transcribir_sin_fusion.py editor/crudo/cara.mp4 --salida editor/crudo/cara_rehacer_sinfusion
python editor/comun/leer_pantalla.py editor/crudo/pantalla.mp4 --cada 1 --escala 2 \
       --recorte 1080:1271:0:649 --hasta 240 --salida editor/crudo/cara_ocr_1s_2x.json
# crudo/cortes.json: solo voz_inicio/voz_fin + p0/p1 + nota (y anclas si el OCR miente)
python editor/comun/plan_desde_cortes.py editor/crudo/cortes.json --plantilla editor/crudo/fusion_plan.json \
       --trans editor/crudo/cara_rehacer_sinfusion.json --video-salida editor/videos-editados/short_X_rehecho_editado.mp4 \
       --salida editor/crudo/fusion_plan_rehecho.json
python editor/comun/verificar_cortes.py editor/crudo/fusion_plan_rehecho.json \
       --trans editor/crudo/cara_rehacer_sinfusion.json --apretar
python editor/comun/alinear_voz_pantalla.py editor/crudo/fusion_plan_rehecho.json \
       --trans editor/crudo/cara_rehacer_normal.json --ocr editor/crudo/cara_ocr_1s_2x.json \
       --salida editor/crudo/cara_alineacion_rehecho.md
python editor/comun/energia.py editor/crudo/cara.mp4 205.0 207.3   # confirma cada aviso
```

Lecciones implementadas en el código (no son solo de este vídeo):
- **La voz manda.** `voz_inicio/voz_fin` son la primera y última sílaba real medidas con energía a 10 ms, NO los
  tiempos de Whisper (alarga palabras sobre silencios: «También» decía 206,76 y empezaba en 207,10; «Si quieres…»
  decía 253,02 y empezaba en 253,32). `plan_desde_cortes.py` busca el valle y permite fijar `a0`/`a1` a mano cuando
  el valle se va lejos del silencio; `verificar_cortes.py` valida antes de escribir y también tras `apretar`.
- **Ruido de sala ≠ voz.** La histéresis se pegaba 1,8 s de ruido a −46 dB a la primera palabra y `apretar` lo
  convertía en pausa de respiro. Ahora la extensión de voz débil tiene tope de 200 ms por lado. Pausas medidas en
  el resultado: 1860/1790/710/500 ms → 0 (máx 350 ms).
- **Anclas manuales: verifícalas contra el OCR, no al revés.** `{"anclas":[{"voz":t,"pantalla":t,"nota":"..."}]}`
  por tramo, para eventos que el OCR lee mal. Error real de este redo: un ancla decía que `chmod 600` se tecleaba
  en 182 y que su salida `-rw-------` estaba en 190; el OCR 1x/3x demostró que en 178-196 seguía `chmod 644`
  (`-rw-r--r--`) y que el `600` se teclea en **197-199,5** (y no hay salida `-rw-------` en la grabación). Dos anclas
  equivocadas hicieron que la alineación dijera «0 propuestas» y el Short mostrara el comando wrong durante la frase.
  Si hay ancla manual, `nucleo/alineacion.py` ignora el desfase de las OCR: con historial acumulado en la terminal,
  el OCR "confirma" justo el tiempo que el plan ya decía (bucle de retroalimentación). Por eso el ancla se valida
  primero con `leer_pantalla.py --escala 3` sobre el vídeo de pantalla en ese instante.
- **OCR de terminal siempre `--escala 2`**: a 1x leía `chmo` en vez de `chmod`.
- **`apretar` vive en `nucleo/cortes.py`**: el montador y el verificador aplican exactamente la misma función; antes
  el verificador importaba un script y se rompía la regla de que un script no importa a otro.

**Errores del redo final que no se repiten (permisos, 2026-11-23):**
- **Toda edición del JSON de cortes se propaga al plan y se re-renderiza.** Fijé un `a1` en el índice equivocado
  (23/24 en vez de 19/24): `plan_desde_cortes.py` abortó con «a1 <= a0» y el render usó el plan anterior, así que el
  vídeo parecía correcto pero no llevaba el cambio. Identifica el tramo por su `nota`/`voz_inicio`, no solo por su
  posición, y confirma el `escrito: ... (25 tramos)` antes de renderizar.
- **Extender un borde con energía no basta si `apretar` lo recorta de nuevo.** La cola de «empieces» llegaba hasta
  259,45 s pero `apretar` la dejaba en 259,26 s. Desactivar `apretar` solo en ese tramo arregló la cola e introdujo
  una pausa de 470 ms y un final de 270 ms (voz débil dentro del propio tramo). Se descarta: se mantiene `apretar`
  activo y se valida con `verificar_short`; las palabras que parecen faltar son variantes de Whisper.
- **`plan_desde_cortes.py` necesita `--trans` y `abajo: "pant"` en todos los tramos.** Sin `--trans` no existe la
  transcripción por defecto; sin `abajo`, `apretar` revienta con `KeyError: 'abajo'` en el verificador.
- **Los [FALTA] técnicos se confirman con OCR antes de culpar al corte.** Whisper escribió `11d` y `11hmod` donde
  el usuario dice `cd` y `chmod` (el OCR lo confirma). Se corrigen en una copia de la transcripción y se pasa con
  `--trans` a `comprobar`. La energía de la cola de «600» (hasta 186,66 s) y de «empieces» (hasta 259,45 s) también
  mostró que los bordes de Whisper se quedaban cortos.
- **`fotogramas` necesita el sufijo `s`** (`5s`, no `5`): un número suelto se interpreta como palabra dicha y no
  encuentra ningún momento.
- **Si el usuario rechazó un resultado subtitulado, no se reutiliza su plan ni se aplica `subtitular.py`.** Se
  reconstruye desde los dos originales y se entrega el `_editado.mp4` sin subtítulos.

### 5. Escribir el plan y construir
`crudo/fusion_plan.json` (local, no se versiona; parte de la plantilla `editor/shorts/plantillas/fusion_plan.ejemplo.json`):
un tramo por trozo de voz, con lo que se ve debajo.
```json
{"cara": "editor/crudo/cara.mp4", "pantalla": "editor/crudo/pantalla.mp4",
 "salida": "editor/videos-editados/short_<Titulo-Con-Gancho>_editado.mp4",
 "padtop": 760, "cara_alto": 814, "cara_y": 0,
 "tramos": [
  {"a0": 0.75,  "a1": 5.6,   "abajo": "pant", "p0": 0.0,  "p1": 22.5, "nota": "gancho; tecleo acelerado"},
  {"a0": 69.15, "a1": 75.133,"abajo": "cara", "nota": "su PowerShell"},
  {"a0": 75.133,"a1": 77.3,  "abajo": "pant", "p0": 31.6, "p1": 35.85}
 ]}
```
- `a0/a1`: trozo de la grabación de cara (voz + cara). `abajo: "pant"` + `p0/p1`: tramo de pantalla que se
  re-temporiza a la duración del trozo. `abajo: "cara"`: se ve la parte de abajo de la grabación de cara (inserto).
- `cara_alto`: alto medido de la cara; `cara_y`: desde qué fila se recortan los 760 px. Elígelo mirando fotogramas
  de varios instantes: el pelo no debe tocar el borde; sobra quitar sudadera abajo antes que cabeza arriba (en el
  caso real de masscan, `cara_alto=814`, `cara_y=0`: el pelo nunca toca el borde).
- `pantalla_y` (opcional): primera fila con imagen del vídeo de PANTALLA si se hizo con la banda antigua de 648.
  La pantalla baja hasta la banda y pierde sus filas de abajo; `analizar_fusion.py` dice el valor y si hay algo en
  esas filas (en masscan solo dos transiciones de zoom que el Short no usa).
- Dos tramos seguidos con `a1 == a0` del siguiente = audio continuo (solo cambia lo de abajo, sin fundido).
- Opciones con su valor por defecto (el estilo del usuario; solo hace falta escribirlas para cambiarlas):
  `"apretar": {"pausa_max": 0.25, "margen_antes": 0.04, "margen_despues": 0.06}` (o `false` para no apretar),
  `"lufs": -14` (o `null` para no tocar el volumen) y `"fundido_final": 0.25`.
  Apretar divide cada tramo por sus pausas medidas en el audio de la cara (rms > −38 dB o alta frecuencia > −42 dB,
  para no comerse una "s" final) y elimina los tramos sin voz. La pantalla de cada trozo sale del mismo mapeo del
  tramo, así que lo que se nombra sigue cayendo sobre su momento.
- **Palabras flojas (histéresis):** la máscara de voz (`mascara_voz` en `nucleo/audio.py`) extiende cada racha de voz fuerte
  mientras siga habiendo voz débil (rms > −50 dB o hf > −55 dB), **hasta 200 ms por lado** (tope medido para que el
  ruido de sala no se cuele), y quita los chasquidos después. Sin eso se comía
  palabras dichas flojas y el usuario lo notó: "todos los equipos ~~que estén~~ conectados" (−34 a −48 dB), la "s"
  de "Si quieres seguir…", la "-ta" de "ochenta". **Verifica comparando palabra a palabra** el texto original de
  cada tramo con la transcripción del resultado (no a ojo: así se escapó "que estén"); toda palabra del plan que
  falte es un corte malo.
- `"apretar": false` **en un tramo**: último recurso, deja sus bordes `a0/a1` tal cual (sin apretar) si aun así la
  máscara se come algo.

```bash
python editor/shorts/fusionar_cara_pantalla.py editor/crudo/fusion_plan.json &&
  python editor/shorts/verificar_short.py editor/videos-editados/short_<Titulo>_editado.mp4 --sin-subtitulos
```
Encadena con `&&` y **sin filtrar el montaje con `| grep`/`| tail`** (o con `set -o pipefail`): si el montaje
falla, el verificador mediría el Short ANTERIOR y diría "cumple" (pasó). El verificador además falla si al lado
del vídeo queda un `<Titulo>_editado.tmp.*` (montaje en curso o fallido). Reconstruir sobre un Short que cutly
estudio tiene abierto es seguro: la app lo suelta al ver aparecer el temporal y lo vuelve a abrir al terminar;
si otro programa lo tiene abierto, el montaje espera 15 s y falla diciendo qué cerrar. **No cambies el nombre de
salida para esquivarlo** (dejaría dos Shorts del mismo vídeo en Resultados).

Un único render desde los originales (sin recodificar dos veces). Tiempos redondeados a fotogramas de 1/60 s para
que audio y vídeo de cada tramo duren exactamente lo mismo (sin deriva). Micro-fundido de 15 ms solo donde el audio
salta. Imprime la tabla final (tramo → instante en el Short) para la verificación.

### 6. Subtítulos (siempre: es lo que se publica)
Sigue con `/subtitular-short` sin preguntar si se quieren:
```bash
python editor/shorts/subtitular.py preparar editor/videos-editados/short_<Titulo>_editado.mp4   # revisa el JSON
python editor/shorts/subtitular.py quemar   editor/videos-editados/short_<Titulo>_editado.mp4
```
Estilo y reglas: `editor/shorts/SHORT-IDEAL.md` §6. El entregable es `short_<Titulo>_editado_subtitulado.mp4`.
`preparar` necesita una transcripción en modo `--subtitulos` (puntuada); si junto al vídeo hay una normal, la rehace
(error real: reutilizó la de verificar y salieron frases pegadas, "una página web Lo hago"). Por eso la verificación
del paso 7 transcribe a `<video>_verificacion.json`, nunca a `_transcripcion.json`.

### 7. Verificar (obligatorio, con algo que pueda fallar)
Primero, la especificación medible del Short ideal (formato, banda de la cara, subtítulos, fundido, arranque,
pausas > 0,4 s, final y volumen); todo eso lo mide el verificador, no hace falta repetirlo a mano:
```bash
python editor/shorts/verificar_short.py editor/videos-editados/short_<Titulo>_editado.mp4 --sin-subtitulos \
       --plan editor/crudo/fusion_plan.json                                                                  # tras el paso 5
python editor/shorts/verificar_short.py editor/videos-editados/short_<Titulo>_editado_subtitulado.mp4 \
       --plan editor/crudo/fusion_plan.json                                                                  # entregable
```
Con `--plan`, la duración se compara con la voz conservada en el plan (tras apretar), no con una cifra fija de 90 s:
un vídeo con mucha narración y sin pausas es válido aunque dure más; **nunca recortes palabras dichas** para contentar
al verificador.

Después, lo que el verificador no puede saber por sí solo:
```bash
python editor/shorts/analizar_fusion.py comprobar editor/crudo/fusion_plan.json
#   palabra a palabra: el texto de la cara dentro de los tramos del plan frente al Short montado. Sale con error y
#   [FALTA] si un corte se come una palabra; "variante de Whisper" (ReLimit/read limit) y "de más" no son errores.
python editor/shorts/analizar_fusion.py fotogramas editor/videos-editados/short_<Titulo>_editado.mp4        IP masscan completo 80 cuatro cat contenido 61s
#   un fotograma cuando se DICE cada palabra (en orden; "61s" = segundo 61) -> <video>_sincronia.png
```
- [ ] **Duración** del resultado = la que imprime el script (vídeo y audio iguales).
- [ ] **`comprobar` sin [FALTA]** (ni palabras cortadas ni comidas por apretar). Además, lee el texto entero del
      Short: ni palabras repetidas ni tomas fallidas.
- [ ] **Cada punto de sincronía** en `_sincronia.png`: lo que se dice debe estar en pantalla.
- [ ] Entrada APPEND en `videos-editados/_cortes.log` con todos los tramos (voz, pantalla, velocidad, qué se descartó).

### 8. Variante sin la llamada final (si la pide)
A veces el usuario quiere, además, una copia SIN la llamada final ("Si quieres seguir aprendiendo… comenta la
palabra…"). Las dos versiones conviven; no sustituyas la completa:
1. Copia el plan a `editor/crudo/fusion_plan_sin_llamada.json` sin el tramo de la llamada y con salida
   `short_<Titulo>-Sin-Llamada_editado.mp4`. Monta y verifica (`--sin-subtitulos`): los trozos salen idénticos a
   los de la completa y acaba en la última palabra de antes de la llamada, con su fundido.
2. Subtítulos: copia `short_<Titulo>_editado.subtitulos.json` (ya revisado) como
   `short_<Titulo>-Sin-Llamada_editado.subtitulos.json` quedándote con los bloques cuyo `fin` ≤ la duración
   nueva, y `subtitular.py quemar`. No hace falta transcribir ni revisar otra vez.
3. Verifica el subtitulado y re-transcribe los últimos segundos: ningún resto de la llamada.

### 9. Enseñárselo en el móvil
Si el usuario está fuera (Remote Control) y pide el vídeo por el chat: el límite es de 30 MiB y **no quiere copias
comprimidas**. Pártelo sin recodificar y manda los trozos con SendUserFile:
```bash
python editor/comun/partir_para_movil.py editor/videos-editados/short_<Titulo>_editado_subtitulado.mp4
```

## Resultado de los casos reales (referencia)

**masscan (2026-11-20, "perfecto")**: cara 167,4 s + pantalla 134,3 s (hecha con la banda antigua de 648 →
`pantalla_y: 648`) → 63,1 s con llamada / 56,6 s sin ella; 17 tramos → 23 trozos. Fuera: dos tomas del gancho, un
ruido, 20 s de mover el cursor por un comando y los silencios. Primera entrega con dos fallos que vio el usuario:
se comía "que estén" y la "s" de "Si quieres…" (→ histéresis en la máscara + `comprobar`) y los subtítulos le
quedaban casi en la boca (→ banda de 760).

**permisos (2026-11-23, rehecho desde 0 — entrega final aprobada)**: cara 260,63 s + pantalla 288,20 s → 115,9 s,
25 tramos → 30 trozos, geometría `padtop: 760`, `cara_alto: 814`, `cara_y: 0`, `pantalla_y: 649`, `tp: -1.2`.
Se descartaron el gancho malo (3,60-6,16), «Y bien yo pues», «chmod, digo vale», un falso arranque, un «Y» suelto y
todo `chown`/`masscan` de pantalla 245-279 (que nunca se narró). Cada frase se emparejó con su acción por OCR a 1 s y
picos de fotograma a 60 fps: `mkdir` 3-4, `cat notas.txt` 48-52, `chmod u-r` 63 / `denied` 71, `chmod u+r` 77-86,
`chmod u-w` 96-98 / `denied` 115, `chmod u+w` 121-127, `chmod 644` 155-161,5, `chmod 600` 184-191,
`chmod u-x` 197-214 / `denied` 212-221, `cd` + `ls -l` 238-245 y contenido final 279-284. Bordes afinados con
energía: «600» hasta 186,66 s y «empieces» hasta 259,45 s. Entregable sin subtítulos (el resultado subtitulado anterior
fue rechazado). Verificado: `verificar_short` 10/10 (0 pausas > 400 ms, final 110 ms, −14,1 LUFS / −0,9 dBTP),
`verificar_cortes` VÁLIDOS, `comprobar` sin `[FALTA]` con la transcripción corregida por OCR (`11d`→`cd`,
`11hmod`→`chmod`), 8 tests OK y `ffprobe` 1080x1920@60.

**SSH (2026-11-19)**:
- Cara 202,3 s + pantalla 179,5 s → primera versión del agente de 90,5 s (13 tramos). El usuario la re-editó a
  73,4 s solo con cortes; con el estilo medido el script da 73,2 s y el mismo texto.
- Quitadas: 2 tomas fallidas, una segunda mitad repetida, un "Tal." en falso, un chasquido y ~70 s de silencios
  y tecleo sin narración.
- PowerShell del usuario conservado.
- Verificado: banda medida en todos los fotogramas, cada empalme re-transcrito y cada sincronía con fotograma.
