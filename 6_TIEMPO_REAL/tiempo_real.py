# -*- coding: utf-8 -*-
"""
PASO 7 - tiempo_real.py
=======================
Detecta botellas EN VIVO con la camara, dibuja la caja sobre el video y
entrega UN veredicto por botella (con tapa / sin tapa, confianza y largo).

Esto es la DEMO en tu PC. La parte que mira y decide esta en deteccion.py,
tal cual la va a usar la ROS despues.

Como se usa:
  - Pon una botella en el cajon. Cuando se vea estable, arriba aparece el
    VEREDICTO y se guarda una linea en veredictos.csv.
  - Saca la botella y pon otra: da un veredicto nuevo.
  - Tecla Q para salir.

Opciones (normalmente no hacen falta):
  python tiempo_real.py --conf 0.5     exige mas confianza para marcar
  python tiempo_real.py --camara 1     usa otra camara
"""
import argparse
import csv
import json
import os
import time

import camara
import deteccion

AQUI = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.dirname(AQUI)
ESCALA = os.path.join(BASE, "2_CALIBRACION", "escala.json")
MODELO = os.path.join(BASE, "5_PROGRAMA", "trabajo", "final", "detector_final.pt")
CSV = os.path.join(AQUI, "veredictos.csv")

VERDE = (60, 200, 60)      # con tapa
NARANJO = (40, 140, 255)   # sin tapa


def dibujar(frame, dets, banner):
    """Dibuja las cajas del frame y, si hay, el cartel del veredicto."""
    import cv2
    for d in dets:
        x1, y1, x2, y2 = d["caja"]
        col = VERDE if d["clase"] == 0 else NARANJO
        cv2.rectangle(frame, (x1, y1), (x2, y2), col, 4)
        cv2.putText(frame, "%s %.2f" % (d["etiqueta"], d["conf"]),
                    (x1 + 6, max(y1 - 12, 34)), cv2.FONT_HERSHEY_SIMPLEX,
                    1.1, col, 3)
    if banner:
        texto, col = banner
        cv2.rectangle(frame, (0, 0), (frame.shape[1], 70), (30, 30, 30), -1)
        cv2.putText(frame, texto, (20, 48), cv2.FONT_HERSHEY_SIMPLEX, 1.3, col, 3)
    return frame


def guardar_csv(v):
    nuevo = not os.path.exists(CSV)
    with open(CSV, "a", newline="") as f:
        w = csv.writer(f)
        if nuevo:
            w.writerow(["fecha", "hora", "veredicto", "confianza",
                         "largo_cm", "ancho_cm", "peso_g"])
        t = time.strftime("%Y-%m-%d,%H:%M:%S").split(",")
        w.writerow([t[0], t[1], v["etiqueta"], v["confianza"],
                     v["largo_cm"], v.get("ancho_cm", ""),
                     v.get("peso_g", "")])


def main():
    import cv2
    ap = argparse.ArgumentParser()
    ap.add_argument("--conf", type=float, default=0.4)
    ap.add_argument("--camara", type=int, default=None)
    ap.add_argument("--modelo", default=MODELO)
    a = ap.parse_args()

    if not os.path.exists(a.modelo):
        print("No encuentro el modelo:\n   %s\nCorre primero el paso 5." % a.modelo)
        return
    cfg = json.load(open(ESCALA)) if os.path.exists(ESCALA) else {}
    cam = cfg.get("camara", {})
    idx = a.camara if a.camara is not None else int(cam.get("indice", 0))
    cm_px = cfg.get("cm_por_px")
    factor = cfg.get("factor_correccion", 1.0)

    print("Abriendo camara %d..." % idx)
    cap = camara.abrir(idx)
    if cap is None:
        print("No pude abrir la camara %d. Revisa que este conectada o prueba --camara 1." % idx)
        return
    camara.preparar(cap, cam)

    print("Cargando el modelo...")
    det = deteccion.Detector(a.modelo, conf=a.conf)
    seg = deteccion.SeguidorBotella(cm_por_px=cm_px, factor_correccion=factor)
    if abs(factor - 1.0) > 0.001:
        print("  Factor de correccion de altura: %.2f (desde escala.json)" % factor)

    print("Listo. Pon una botella en el cajon. Q para salir.\n")
    cv2.namedWindow("ReFacil - tiempo real", cv2.WINDOW_NORMAL)
    banner, hasta, t_prev, fps = None, 0, time.time(), 0.0
    while True:
        ok, frame = cap.read()
        if not ok:
            continue
        dets = det.detectar(frame)
        v = seg.feed(dets[0] if dets else None)
        if v:
            txt = "VEREDICTO: %s  (%.2f)" % (v["etiqueta"], v["confianza"])
            if v["largo_cm"]:
                txt += "  ~%s cm" % v["largo_cm"]
            if v.get("peso_g"):
                txt += "  ~%sg" % v["peso_g"]
            print("  " + txt)
            guardar_csv(v)
            banner = (txt, VERDE if v["clase"] == 0 else NARANJO)
            hasta = time.time() + 2.5

        ahora = time.time()
        fps = 0.9 * fps + 0.1 * (1.0 / max(ahora - t_prev, 1e-3))
        t_prev = ahora
        vista = dibujar(frame.copy(), dets[:1], banner if ahora < hasta else None)
        cv2.putText(vista, "%.1f img/s   Q = salir" % fps,
                    (20, vista.shape[0] - 20), cv2.FONT_HERSHEY_SIMPLEX,
                    0.8, (255, 255, 255), 2)
        cv2.imshow("ReFacil - tiempo real", vista)
        if cv2.waitKey(1) & 0xFF in (ord("q"), ord("Q")):
            break

    cap.release()
    cv2.destroyAllWindows()
    print("\nListo. Los veredictos quedaron en: %s" % CSV)


if __name__ == "__main__":
    main()
