# -*- coding: utf-8 -*-
"""
PASO 6 - validar.py
===================
La NOTA DE VERDAD del detector. Se mide en dos grupos que nunca vio:

  PRUEBA  (test)  formatos del catalogo que quedaron fuera del entrenamiento
  CONTROL         las 3 botellas nuevas (bilz 250, sanluis 1000, benedictino)

Para cada foto se toma la caja mas segura y se compara con la hecha a mano:
  - DETECTO     la caja se superpone al menos un 50% con la real (IoU >= 0.5)
  - IoU         cuanto se superponen (1 = identicas)
  - TAPA        si acerto con tapa / sin tapa
  - ms / foto   cuanto tarda en este PC (referencia para la Raspberry)

Ademas entrega las metricas estandar de YOLO (mAP) para el informe.

Deja:
  trabajo/6_resultados.json
  trabajo/6_hoja_test.jpg  y  trabajo/6_hoja_control.jpg
        blanco = caja real    color = la del modelo (verde con, naranjo sin)
        titulo en ROJO si fallo

Uso:
    python validar.py
    python validar.py --modelo trabajo/puente/puente.pt   (medir otro modelo)
"""
import argparse
import collections
import json
import os
import statistics
import time

import config
import datos


def medir(modelo, items, nombre):
    import cv2
    filas, fichas = [], []
    for ruta, base, info, cajas in items:
        real = cajas[0]
        t0 = time.time()
        r = modelo.predict(ruta, imgsz=config.IMGSZ, conf=0.25,
                           device=config.DEVICE, verbose=False)[0]
        ms = (time.time() - t0) * 1000
        pred, v_iou = None, 0.0
        if len(r.boxes):
            k = int(r.boxes.conf.argmax())
            cx, cy, w, h = [float(v) for v in r.boxes.xywhn[k]]
            pred = (int(r.boxes.cls[k]), cx, cy, w, h, float(r.boxes.conf[k]))
            v_iou = datos.iou(real[1:5], pred[1:5])
        detecto = v_iou >= 0.5
        tapa_ok = detecto and pred[0] == real[0]
        filas.append(dict(foto=base, formato=info["formato"], real=real[0],
                          pred=pred[0] if pred else None, iou=round(v_iou, 3),
                          detecto=detecto, tapa_ok=tapa_ok, ms=round(ms, 1)))
        img = cv2.imread(ruta)
        datos.dibujar(img, [real], grosor=3, color=(255, 255, 255), texto=False)
        if pred:
            datos.dibujar(img, [pred], grosor=7)
        t = ("OK " if tapa_ok else "FALLA ") + base.replace("botella_", "")[:-4]
        if not tapa_ok:
            cv2.rectangle(img, (0, 0), (img.shape[1] - 1, img.shape[0] - 1), (0, 0, 255), 30)
        fichas.append((img, t))
    datos.hoja_contactos(fichas, os.path.join(config.TRABAJO, "6_hoja_%s.jpg" % nombre))
    return filas


def resumir(filas):
    n = len(filas)
    if not n:
        return {}
    det = [f for f in filas if f["detecto"]]
    return dict(
        fotos=n,
        deteccion=round(len(det) / n, 3),
        tapa=round(sum(f["tapa_ok"] for f in filas) / n, 3),
        iou_medio=round(statistics.mean(f["iou"] for f in filas), 3),
        ms_por_foto=round(statistics.median(f["ms"] for f in filas[1:] or filas), 1))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--modelo", default=os.path.join(config.FINAL, "detector_final.pt"))
    a = ap.parse_args()
    from ultralytics import YOLO

    datos.titulo("PASO 6 - NOTA FINAL")
    if not os.path.exists(a.modelo):
        print("  No existe %s. Corre entrenar_final.py" % a.modelo)
        return
    modelo = YOLO(a.modelo)
    print("  Modelo: %s" % a.modelo)

    conjuntos = dict(
        test=(datos.leer_carpeta_yolo(os.path.join(config.D_FINAL, "test")),
              os.path.join(config.D_FINAL, "data.yaml"), "test"),
        control=(datos.leer_carpeta_yolo(config.D_CONTROL),
                 os.path.join(config.D_FINAL, "data_control.yaml"), "val"))

    salida = {}
    for nombre, (items, yaml, split) in conjuntos.items():
        if not items:
            print("  (%s vacio, se salta)" % nombre)
            continue
        m = modelo.val(data=yaml, split=split, imgsz=config.IMGSZ, device=config.DEVICE,
                       batch=config.BATCH, workers=config.WORKERS, plots=False,
                       verbose=False, project=config.TRABAJO, name="val_" + nombre,
                       exist_ok=True)
        filas = medir(modelo, items, nombre)
        por_fmt = collections.defaultdict(list)
        for f in filas:
            por_fmt[f["formato"]].append(f)
        salida[nombre] = dict(
            resumen=resumir(filas),
            yolo=dict(mAP50=round(float(m.box.map50), 3), mAP50_95=round(float(m.box.map), 3),
                      precision=round(float(m.box.mp), 3), recall=round(float(m.box.mr), 3)),
            por_formato={k: resumir(v) for k, v in sorted(por_fmt.items())},
            fallas=[f for f in filas if not f["tapa_ok"]])

    json.dump(salida, open(os.path.join(config.TRABAJO, "6_resultados.json"), "w"), indent=2)

    datos.titulo("RESULTADOS")
    print("  %-8s %6s %10s %8s %8s %8s %9s" % ("", "fotos", "detecta", "tapa", "IoU", "mAP50", "ms/foto"))
    print("  " + "-" * 64)
    for nombre, s in salida.items():
        r, y = s["resumen"], s["yolo"]
        print("  %-8s %6d %9.1f%% %7.1f%% %8.2f %8.3f %9.0f"
              % (nombre, r["fotos"], r["deteccion"] * 100, r["tapa"] * 100,
                 r["iou_medio"], y["mAP50"], r["ms_por_foto"]))
    for nombre, s in salida.items():
        print("\n  %s por formato:" % nombre.upper())
        for fmt, r in s["por_formato"].items():
            print("     %-20s %3d fotos   detecta %5.1f%%   tapa %5.1f%%   IoU %.2f"
                  % (fmt, r["fotos"], r["deteccion"] * 100, r["tapa"] * 100, r["iou_medio"]))
        if s["fallas"]:
            print("     Fallas:")
            for f in s["fallas"]:
                print("        %-44s IoU %.2f  real %s  modelo %s"
                      % (f["foto"], f["iou"], "con" if f["real"] == 0 else "sin",
                         "-" if f["pred"] is None else ("con" if f["pred"] == 0 else "sin")))
    print("\n  Mira las hojas: trabajo/6_hoja_test.jpg  y  trabajo/6_hoja_control.jpg")


if __name__ == "__main__":
    main()
