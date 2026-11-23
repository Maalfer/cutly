---
name: fusionar-cara-pantalla
description: Junta el Short de pantalla (mudo, banda negra arriba) con el vídeo de la cara y la voz del usuario en un Short final al estilo del usuario. Úsala cuando el usuario lo pida o lo lance desde la sección «Cara + pantalla» de cutly estudio (con los dos archivos como argumentos).
argument-hint: "[cara.mp4] [pantalla.mp4] [Titulo-Con-Gancho]"
---

# Fusionar cara + pantalla

Argumentos: $ARGUMENTS (cara, pantalla y título opcional). Si faltan, el material con papel `cara` y `pantalla`:
`python editor/comun/material.py ruta cara` / `... ruta pantalla` (el usuario los suelta en la sección «Cara + pantalla»; nadie
los coloca a mano en carpetas). Si hay varios candidatos, pregunta cuál.

Sigue **`editor/shorts/METODOLOGIA-FUSION-CARA.md` al pie de la letra** (es la fuente de verdad; aquí solo el orden):

1. `python editor/comun/transcribir.py <cara>` (en segundo plano: ~1 min por cada 1,7 min de audio) **y**
   `python editor/comun/transcribir_sin_fusion.py <cara>` (segunda opinión SIN VAD/contexto: el VAD de Whisper fusiona
   tomas repetidas y las esconde; sin él aparecen las dos.Es obligatoria antes de decidir el guion).
2. `python editor/shorts/analizar_fusion.py informe <cara> <pantalla> --trans <cara>_transcripcion.json
   --sin-fusion <cara>_transcripcion_sinfusion.json` y el mapa de la pantalla con
   `python editor/shorts/analizar_fusion.py hojas <pantalla>` (el informe dice `padtop`/`pantalla_y` y lista
   repeticiones/palabras fusionadas en «§4b Lapsus»).
3. Decide el guion de voz con esos avisos: **de dos tomas, vale la ÚLTIMA buena** (corta la primera completa), fuera
   falsos arranques, conectores titubeantes («Y bien, yo, pues...») y palabras que el usuario no dice (si la pantalla
   hace algo de lo que no se habla, ese trozo de pantalla NO se usa). Los insertos de la pantalla del usuario SE QUEDAN.
   Confirma siempre cada candidato con `energia.py` antes de cortar: una transcripción sola no basta (ver
   `editor/directos/CLAUDE.md` §7). Si dos pasadas no coinciden, lanza
   `python editor/comun/repeticiones_audio.py <cara> --desde 0 --hasta 30` (detecta tomas repetidas por correlación
   física, sin Whisper) y `python editor/comun/leer_pantalla.py <pantalla> --cada 3 --recorte 1080:1271:0:649`
   (OCR: la pantalla no debe mostrar nada de lo que no se narra, p. ej. `chown`). Los cuatro helpers y la regla de
   confirmación están en `editor/shorts/METODOLOGIA-FUSION-CARA.md` → «Helpers forenses».
4. Afina cada corte a 10 ms: `python editor/comun/energia.py <cara> T0 T1`.
5. Escribe `editor/crudo/fusion_plan.json` (plantilla: `editor/shorts/plantillas/fusion_plan.ejemplo.json`) y
   `python editor/shorts/fusionar_cara_pantalla.py editor/crudo/fusion_plan.json`.
6. Verifica: `python editor/shorts/verificar_short.py <salida> --sin-subtitulos --plan editor/crudo/fusion_plan.json`,
   `python editor/shorts/analizar_fusion.py comprobar editor/crudo/fusion_plan.json` (sin ningún [FALTA]) y
   `python editor/shorts/analizar_fusion.py fotogramas <salida> <palabras clave…>` (lo que se dice, en pantalla; los
   segundos llevan sufijo `s`). Si corriges un borde, propaga el cambio al plan y re-renderiza antes de verificar.
   Los errores ya encontrados están en METODOLOGIA-FUSION-CARA.md → «Errores del redo final que no se repiten».
7. Entrada APPEND en `editor/videos-editados/_cortes.log`.
8. **Sigue directamente con `/subtitular-short`** sobre el Short (lo que se publica lleva subtítulos; no preguntes).

Si pide además una versión sin la llamada final, o verlo en el móvil: METODOLOGIA-FUSION-CARA.md §8 y §9.
El objetivo de todo: `editor/shorts/SHORT-IDEAL.md`.
