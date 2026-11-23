#!/usr/bin/env python3
"""
fusionar_cara_pantalla.py — Mete la cara (con su voz) del usuario en la banda negra superior de un Short ya
construido (pantalla.mp4, de editor/shorts/short_desde_toma.py) y sincroniza la pantalla con la narración.

    python editor/shorts/fusionar_cara_pantalla.py plan.json

La narración manda: el audio y la cara se cortan por tramos (para quitar tomas repetidas y silencios muertos) y,
para cada tramo, se elige qué se ve abajo:
  - "pant": un rango [p0,p1] de pantalla.mp4, re-temporizado (acelerado/ralentizado) para durar lo mismo que el tramo
            de voz. Así cada frase cae sobre el momento de pantalla del que habla.
  - "cara": la parte inferior de la propia grabación de cara (p. ej. cuando el usuario enseña su PowerShell).

plan.json:
{
  "cara": "editor/crudo/cara.mp4", "pantalla": "editor/crudo/pantalla.mp4",
  "salida": "editor/videos-editados/short_X_editado.mp4",
  "padtop": 760, "cara_alto": 814, "cara_y": 0,
  "tramos": [ {"a0":0, "a1":7, "abajo":"pant", "p0":0, "p1":22.5}, {"a0":69.15,"a1":75.13,"abajo":"cara"}, ... ]
}
Estilo del usuario aplicado por defecto (medido comparando con su re-edición, editor/shorts/METODOLOGIA-FUSION-CARA.md):
  "apretar": quita toda pausa > 0,25 s (margen 40 ms antes / 60 ms después de la voz) y los tramos sin voz;
  "lufs": -14 (normalización lineal, techo -1 dBTP); "fundido_final": 0.25 s a negro.
Todos los tiempos se redondean a fotogramas de 1/60 s, así audio y vídeo de cada tramo duran EXACTAMENTE lo mismo
(48000/60 = 800 muestras por fotograma) y no hay deriva al concatenar.
"""
import argparse
import os
import subprocess
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")))
from nucleo import archivos, audio, cortes, formato, medios  # noqa: E402
from nucleo.cortes import apretar, mascara_voz  # noqa: E402  (reexportados: los tests los usan desde aquí)
from nucleo.ffmpeg import FFMPEG, ruta_temporal, salida_atomica  # noqa: E402

FPS = formato.FPS
W, H = formato.ANCHO, formato.ALTO
q = formato.cuantizar


def main():
    ap = argparse.ArgumentParser(description="Funde cara+voz con el Short de pantalla según un plan JSON "
                                             "(plantilla: editor/shorts/plantillas/fusion_plan.ejemplo.json).")
    ap.add_argument("plan")
    plan = archivos.leer_json(ap.parse_args().plan)
    padtop, cara_alto, cara_y = plan["padtop"], plan["cara_alto"], plan.get("cara_y", 0)
    # primera fila con imagen en el vídeo de PANTALLA. Si es menor que padtop (pantalla hecha con una banda más
    # baja, p. ej. la antigua de 648), la pantalla baja y se recorta lo que sobre por abajo.
    pantalla_y = plan.get("pantalla_y", padtop)
    bajo = H - padtop
    ap = plan.get("apretar", {"pausa_max": 0.25, "margen_antes": 0.04, "margen_despues": 0.06})
    # "micro_fundido": false deja el audio intacto en los bordes (para el vídeo crudo fusionado, sin ningún corte).
    micro = plan.get("micro_fundido", True)
    tramos = plan["tramos"]
    if ap:
        tramos = apretar(tramos, mascara_voz(plan["cara"]), ap["pausa_max"], ap["margen_antes"], ap["margen_despues"])
    fil = []
    for i, t in enumerate(tramos):
        a0, a1 = q(t["a0"]), q(t["a1"])
        d = a1 - a0
        t["_d"] = d
        nfr = round(d * FPS)
        fil.append(f"[0:v]trim=start={a0:.6f}:end={a1:.6f},setpts=PTS-STARTPTS,crop={W}:{padtop}:0:{cara_y}[f{i}]")
        if t["abajo"] == "pant":
            p0, p1 = q(t["p0"]), q(t["p1"])
            if p1 <= p0:  # trozo de pantalla de menos de un fotograma: congela ese fotograma
                p1 = p0 + 1 / FPS
            k = d / (p1 - p0)
            t["_vel"] = 1 / k
            fil.append(f"[1:v]trim=start={p0:.6f}:end={p1:.6f},setpts=PTS-STARTPTS,setpts=PTS*{k:.6f},fps={FPS},"
                       f"crop={W}:{bajo}:0:{pantalla_y},tpad=stop_mode=clone:stop_duration=1,trim=end_frame={nfr},"
                       f"setpts=PTS-STARTPTS[b{i}]")
        else:
            alto = min(H - cara_alto, bajo)
            fil.append(f"[0:v]trim=start={a0:.6f}:end={a1:.6f},setpts=PTS-STARTPTS,crop={W}:{alto}:0:{cara_alto},"
                       f"pad={W}:{bajo}:0:0:black[b{i}]")
        fil.append(f"[f{i}][b{i}]vstack=2,fps={FPS},trim=end_frame={nfr},setpts=PTS-STARTPTS,format=yuv420p[v{i}]")
        # micro-fade de 15 ms solo donde el audio se interrumpe (evita chasquidos en los empalmes)
        cont_prev = i > 0 and abs(q(tramos[i - 1]["a1"]) - a0) < 1e-6
        cont_next = i + 1 < len(tramos) and abs(q(tramos[i + 1]["a0"]) - a1) < 1e-6
        af = f"[0:a]atrim=start={a0:.6f}:end={a1:.6f},asetpts=PTS-STARTPTS"
        if micro:
            if not cont_prev:
                af += ",afade=t=in:d=0.015"
            if not cont_next:
                af += f",afade=t=out:st={d - 0.015:.6f}:d=0.015"
        fil.append(af + f",apad,atrim=end_sample={round(d * 48000)}[a{i}]")
    n = len(tramos)
    total = sum(t["_d"] for t in tramos)
    fundido = plan.get("fundido_final", 0.25)
    fil.append("".join(f"[v{i}][a{i}]" for i in range(n)) + f"concat=n={n}:v=1:a=1[cv][ca]")
    if fundido:
        fil.append(f"[cv]fade=t=out:st={total - fundido:.6f}:d={fundido}[outv]")
        fil.append(f"[ca]afade=t=out:st={total - fundido:.6f}:d={fundido}[outa]")
    else:
        fil.append("[cv]null[outv]")
        fil.append("[ca]anull[outa]")
    os.makedirs(os.path.dirname(plan["salida"]), exist_ok=True)
    lufs = plan.get("lufs", -14)
    # con normalización: primero un intermedio con audio PCM (sin pérdida) y luego el AAC final ya normalizado.
    # El intermedio NO es el entregable (ya lleva ".tmp." y se borra al final); el entregable final, en los
    # dos casos, se escribe con salida_atomica: un corte a medias (memoria, Ctrl+C...) nunca deja el .mp4
    # final roto con el nombre bueno.
    intermedio = ruta_temporal(plan["salida"], ".mov")
    cmd = [FFMPEG, "-v", "error", "-y", "-i", plan["cara"], "-i", plan["pantalla"],
           "-filter_complex", ";".join(fil), "-map", "[outv]", "-map", "[outa]",
           "-c:v", "libx264", "-preset", "slow", "-crf", "17", "-c:a", "pcm_s16le" if lufs else "aac", "-ar", "48000"]
    if not lufs:
        cmd += ["-b:a", "192k", "-movflags", "+faststart"]
        salida_atomica(cmd, plan["salida"], check=True)
    else:
        try:
            subprocess.run(cmd + [intermedio], check=True)
            # volumen del usuario: ~-14 LUFS (lo subió +5 dB a mano). Normalización LINEAL en dos pasadas (misma
            # ganancia en todo el vídeo, sin compresión) con techo de -1 dBTP para no saturar como el ajuste a mano.
            m = audio.medir_sonoridad(intermedio, f"loudnorm=I={lufs}:TP=-1:LRA=11:print_format=json")
            # `tp` configurable: el pico REAL tras codificar AAC suele quedar ~0,7 dB por encima del
            # objetivo de loudnorm (medido: TP=-1 -> -0,3 dBTP). Bajarlo a -1.2 deja el pico final
            # por debajo de -0,5 dBTP sin sacar el LUFS de la banda -15..-13.
            an = audio.filtro_normalizar(m, lufs, tp=plan.get("tp", -1))
            salida_atomica([FFMPEG, "-v", "error", "-y", "-i", intermedio, "-c:v", "copy", "-af", an, "-ar",
                            "48000", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart"], plan["salida"],
                           check=True)
        finally:                                    # falle lo que falle, el intermedio no se queda suelto
            if os.path.exists(intermedio):
                os.remove(intermedio)
        print(f"volumen: {m['input_i']} LUFS -> {lufs} LUFS (techo {plan.get('tp', -1)} dBTP)")
    tot = 0
    for i, t in enumerate(tramos):
        abajo = (f"pantalla {t['p0']:.2f}-{t['p1']:.2f}s x{t['_vel']:.2f}" if t["abajo"] == "pant"
                 else "parte inferior de cara.mp4")
        print(f"trozo {i+1:2d}: final {tot:6.2f}-{tot + t['_d']:6.2f}s | voz/cara {t['a0']:.2f}-{t['a1']:.2f}s | {abajo}"
              f" | {t.get('nota', '')}")
        tot += t["_d"]
    print(f"duración esperada: {tot:.3f}s")


if __name__ == "__main__":
    main()
