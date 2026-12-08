# -*- coding: utf-8 -*-
"""
PASO 3 - propagar.py
====================
El detector puente dibuja la caja de las fotos que no etiquetaste.

Reglas:
  - Se queda con la caja MAS SEGURA de cada foto (en cada foto hay una sola
    botella).
  - La CLASE (con/sin tapa) no la decide el modelo: se saca del nombre del
    archivo, que lo puso el programa de captura y es la verdad. Del modelo
    solo se usa DONDE esta la botella.
  - GUARDIA DE TAMANO: las fotos de un mismo grupo (formato + tapa) son la
    misma botella, asi que su caja deberia medir casi lo mismo. Si una caja
    sale mas de un 20% mas ancha o mas alta que la mediana de su grupo (las
    hechas a mano), NO se acepta y queda para revisar.
  - Si no encuentra botella, tambien queda para revisar.

Deja:
  trabajo/propagadas/            las aceptadas (van al entrenamiento final)
  trabajo/revisar/               las dudosas, con la caja dibujada
  trabajo/3_hoja_propagadas.jpg  mosaico de TODAS las aceptadas: miralo
                                 entero, toma 2 minutos y es la mejor prueba.
"""
import collections
import glob
import json
import os
import statistics

import config
import datos
import nombres


def main():
    import cv2
    from ultralytics import YOLO

    datos.titulo("PASO 3 - PROPAGAR CAJAS")
    pt = os.path.join(config.PUENTE, "puente.pt")
    if not os.path.exists(pt):
        print("  No existe %s. Corre primero entrenar_puente.py" % pt)
        return
    fotos = sorted(glob.glob(os.path.join(config.D_FALTAN, "images", "*.jpg")))
    print("  %d fotos por etiquetar" % len(fotos))

    # tamano de referencia de cada grupo, sacado de las cajas a mano
    ref = collections.defaultdict(list)
    for _, _, info, cajas in datos.leer_carpeta_yolo(config.D_HAND):
        ref[datos.grupo(info)].append((cajas[0][3], cajas[0][4]))
    mediana = {g: (statistics.median(w for w, _ in v), statistics.median(h for _, h in v))
               for g, v in ref.items()}

    modelo = YOLO(pt)
    candidatas, aceptadas, revisar, conf_lista = [], [], [], []
    clase_distinta = 0
    for i, f in enumerate(fotos, 1):
        base = os.path.basename(f)
        info = nombres.parse(base)
        clase = 0 if info["tapa"] == 1 else 1
        r = modelo.predict(f, imgsz=config.IMGSZ, conf=config.CONF_PROPAGAR,
                           device=config.DEVICE, verbose=False)[0]
        motivo, caja = None, None
        if len(r.boxes) == 0:
            motivo = "no encontro botella"
        else:
            k = int(r.boxes.conf.argmax())
            cx, cy, w, h = [float(v) for v in r.boxes.xywhn[k]]
            conf = float(r.boxes.conf[k])
            conf_lista.append(conf)
            if int(r.boxes.cls[k]) != clase:
                clase_distinta += 1
            caja = (clase, cx, cy, w, h, conf)
        candidatas.append((f, base, info, caja, motivo))
        if i % 20 == 0 or i == len(fotos):
            print("    %d / %d" % (i, len(fotos)))

    # --- guardia de tamano ---------------------------------------------
    # Si un grupo no tiene ninguna a mano, se compara contra la mediana de
    # sus propias propagadas (necesita al menos 3 para que sirva).
    propias = collections.defaultdict(list)
    for _, _, info, caja, motivo in candidatas:
        if caja and not motivo:
            propias[datos.grupo(info)].append((caja[3], caja[4]))
    for g, v in propias.items():
        if g not in mediana and len(v) >= 3:
            mediana[g] = (statistics.median(w for w, _ in v), statistics.median(h for _, h in v))
    for f, base, info, caja, motivo in candidatas:
        if not motivo:
            m = mediana.get(datos.grupo(info))
            if m is None:
                motivo = "no hay con que comparar su tamano"
            else:
                dw, dh = caja[3] / m[0] - 1, caja[4] / m[1] - 1
                if abs(dw) > config.TOLERANCIA_TAMANO or abs(dh) > config.TOLERANCIA_TAMANO:
                    motivo = "tamano raro (ancho %+.0f%%, alto %+.0f%%)" % (dw * 100, dh * 100)
        if motivo:
            revisar.append((f, base, info, caja, motivo))
        else:
            aceptadas.append((f, base, info, [caja[:5]], caja[5]))

    # --- guardar ---------------------------------------------------------
    datos.limpiar_carpeta(config.D_PROP)
    datos.guardar_items([(f, b, inf, c) for f, b, inf, c, _ in aceptadas], config.D_PROP)

    d_rev = os.path.join(config.TRABAJO, "revisar")
    datos.limpiar_carpeta(d_rev)
    for f, base, info, caja, motivo in revisar:
        img = cv2.imread(f)
        if caja:
            datos.dibujar(img, [caja])
        cv2.putText(img, motivo, (30, 60), cv2.FONT_HERSHEY_SIMPLEX, 1.4, (0, 0, 255), 4)
        cv2.imwrite(os.path.join(d_rev, base), img)

    fichas = []
    for f, base, info, cajas, conf in aceptadas:
        img = datos.dibujar(cv2.imread(f), [cajas[0] + (conf,)], grosor=8)
        fichas.append((img, base.replace("botella_", "")[:-4]))
    datos.hoja_contactos(fichas, os.path.join(config.TRABAJO, "3_hoja_propagadas.jpg"))

    rep = dict(total=len(fotos), aceptadas=len(aceptadas), revisar=len(revisar),
               confianza_min=min(conf_lista) if conf_lista else None,
               confianza_media=statistics.mean(conf_lista) if conf_lista else None,
               modelo_opinaba_otra_tapa=clase_distinta,
               dudosas=[dict(foto=b, motivo=m) for _, b, _, _, m in revisar])
    json.dump(rep, open(os.path.join(config.TRABAJO, "3_propagar.json"), "w"), indent=2)

    datos.titulo("PROPAGACION LISTA")
    print("  Aceptadas : %d" % len(aceptadas))
    print("  A revisar : %d   (quedan fuera del entrenamiento)" % len(revisar))
    for _, b, _, _, m in revisar:
        print("     %-46s %s" % (b, m))
    if conf_lista:
        print("  Confianza : media %.2f   minima %.2f" % (rep["confianza_media"], rep["confianza_min"]))
    print("  El puente opinaba otra tapa en %d fotos (no importa: manda el nombre)" % clase_distinta)
    print("\n  MIRA: trabajo/3_hoja_propagadas.jpg   y la carpeta  trabajo/revisar")
    print("  Si las cajas se ven justas, sigue con:  python split.py")


if __name__ == "__main__":
    main()
