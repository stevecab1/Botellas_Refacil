# -*- coding: utf-8 -*-
"""
MEDIR LA DISTORSION DEL LENTE   -   ReFacil A05
===============================================

Responde una pregunta concreta:

    La misma botella, ¿mide distinto segun donde caiga en el cuadro?

Los lentes angulares curvan y estiran la imagen mas en los bordes que en el
centro. Como las botellas van a caer en sitios distintos de la pala, si el
lente distorsiona, la misma botella daria medidas distintas.

COMO FUNCIONA
-------------
Se fotografia LA MISMA REGLA en tres sitios: en el extremo IZQUIERDO de la
pala, en el CENTRO, y en el extremo DERECHO. Despues se marcan sus dos
extremos en cada foto y se comparan los pixeles.

    Si en las tres mide lo mismo  ->  no hay distorsion que importe.
    Si cambia                     ->  ahi esta la magnitud, y hay que corregir.

DOS COSAS QUE HAY QUE RESPETAR
------------------------------
1. La regla tiene que quedar SIEMPRE APOYADA EN EL FONDO de la pala, nunca
   montada sobre la pared curva. Si sube, se acerca a la camara y se ve mas
   grande: medirias la altura, no la distorsion.

2. Hay que marcar SIEMPRE LAS MISMAS DOS MARCAS de la regla (por ejemplo el
   0 y el 30) en las tres fotos.

El foco queda clavado en el valor que guardo la calibracion, para que las
tres fotos salgan con el mismo aumento.
"""

import argparse
import json
import os
import platform
import sys
import time

os.environ.setdefault("OPENCV_LOG_LEVEL", "SILENT")

try:
    import cv2
except ImportError:
    print("Falta OpenCV. Instalalo con:  pip install opencv-python")
    sys.exit(1)

import numpy as np

CARPETA = os.path.dirname(os.path.abspath(__file__))
ESCALA = os.path.join(CARPETA, "escala.json")
SALIDA = os.path.join(CARPETA, "distorsion.json")

ES_WINDOWS = platform.system() == "Windows"
MAX_PANTALLA = 1280
VENTANA = "Medir distorsion - ReFacil"

POSICIONES = [
    ("izquierda", "Pon la regla en el extremo IZQUIERDO de la pala"),
    ("centro",    "Ahora pon la regla en el CENTRO de la pala"),
    ("derecha",   "Ahora pon la regla en el extremo DERECHO de la pala"),
]

estado = dict(puntos=[], raton=(0, 0))


def clic(evento, x, y, flags, par):
    e = par["escala"]
    if evento == cv2.EVENT_MOUSEMOVE:
        estado["raton"] = (int(x / e), int(y / e))
    elif evento == cv2.EVENT_LBUTTONDOWN:
        if len(estado["puntos"]) >= 2:
            estado["puntos"] = []
        estado["puntos"].append((int(x / e), int(y / e)))


def texto(img, t, x, y, tam=0.7, col=(255, 255, 255), gr=2):
    cv2.putText(img, t, (x, y), cv2.FONT_HERSHEY_SIMPLEX, tam, (0, 0, 0), gr + 3, cv2.LINE_AA)
    cv2.putText(img, t, (x, y), cv2.FONT_HERSHEY_SIMPLEX, tam, col, gr, cv2.LINE_AA)


def lupa(img, centro, lado=90, aum=4):
    H, W = img.shape[:2]
    cx, cy = centro
    m = lado // 2
    x1, y1 = max(0, cx - m), max(0, cy - m)
    x2, y2 = min(W, cx + m), min(H, cy + m)
    if x2 - x1 < 10 or y2 - y1 < 10:
        return None
    z = cv2.resize(img[y1:y2, x1:x2], None, fx=aum, fy=aum, interpolation=cv2.INTER_NEAREST)
    h, w = z.shape[:2]
    cv2.line(z, (w // 2, 0), (w // 2, h), (0, 255, 255), 1)
    cv2.line(z, (0, h // 2), (w, h // 2), (0, 255, 255), 1)
    cv2.rectangle(z, (0, 0), (w - 1, h - 1), (255, 255, 255), 2)
    return z


def abrir(idx, intentos=5):
    cap = cv2.VideoCapture(idx, cv2.CAP_DSHOW if ES_WINDOWS else 0)
    if not cap.isOpened():
        cap.release()
        return None
    for _ in range(intentos):
        ok, img = cap.read()
        if ok and img is not None:
            return cap
        time.sleep(0.2)
    cap.release()
    return None


def pintar(base, congelada, instruccion, n):
    v = base.copy()
    H, W = v.shape[:2]
    pts = estado["puntos"]
    for i, p in enumerate(pts):
        cv2.drawMarker(v, p, (0, 0, 0), cv2.MARKER_CROSS, 40, 6)
        cv2.drawMarker(v, p, (0, 255, 255), cv2.MARKER_CROSS, 40, 2)
        texto(v, "%d" % (i + 1), p[0] + 14, p[1] - 14, 0.9, (0, 255, 255))
    dist = None
    if len(pts) == 2:
        cv2.line(v, pts[0], pts[1], (0, 0, 0), 6)
        cv2.line(v, pts[0], pts[1], (0, 255, 255), 2)
        dist = float(np.hypot(pts[1][0] - pts[0][0], pts[1][1] - pts[0][1]))
        texto(v, "%.1f px" % dist, (pts[0][0] + pts[1][0]) // 2 + 16,
              (pts[0][1] + pts[1][1]) // 2 - 16, 0.9, (0, 255, 255))

    cv2.rectangle(v, (0, 0), (W, 118), (0, 0, 0), -1)
    texto(v, "FOTO %d de 3   -   %s" % (n, instruccion), 16, 42, 0.85, (0, 255, 255))
    if not congelada:
        texto(v, "La regla APOYADA EN EL FONDO de la pala   |   ESPACIO = congelar   Q = salir",
              16, 88, 0.62)
    else:
        if len(pts) < 2:
            texto(v, "Clic en las MISMAS DOS MARCAS de siempre (el 0 y el 30)",
                  16, 88, 0.68, (0, 255, 0))
        else:
            texto(v, "ENTER = aceptar    C = borrar puntos    R = repetir la foto",
                  16, 88, 0.66, (0, 255, 0))
        z = lupa(base, estado["raton"])
        if z is not None:
            zh, zw = z.shape[:2]
            v[H - zh - 12:H - 12, W - zw - 12:W - 12] = z
    return v, dist


def main():
    ap = argparse.ArgumentParser(description="Medir la distorsion - ReFacil A05")
    ap.add_argument("--camara", type=int, default=None,
                    help="usar esta camara en vez de la que guardo la calibracion")
    a = ap.parse_args()

    print("\n" + "=" * 68)
    print("  MEDIR LA DISTORSION DEL LENTE  -  ReFacil A05")
    print("=" * 68)

    if not os.path.exists(ESCALA):
        print("\n  Falta escala.json. Corre primero CALIBRAR.bat.")
        return
    cfg = json.load(open(ESCALA, encoding="utf-8"))
    cam = cfg.get("camara", {})
    idx = a.camara if a.camara is not None else int(cam.get("indice", 1))
    ancho = int(cam.get("ancho", 1920))
    alto = int(cam.get("alto", 1080))
    foco = cam.get("foco")
    cmpx = float(cfg.get("cm_por_px", 0))

    print("\n  Usando la configuracion de la calibracion:")
    print("     camara %d   %dx%d   foco %s" % (idx, ancho, alto, foco))
    print("""
  QUE VAS A HACER:
     Tres fotos de la MISMA regla, en tres sitios de la pala.

     IMPORTANTE:
       - La regla SIEMPRE apoyada en el FONDO de la pala, nunca montada
         sobre la pared curva.
       - Marca SIEMPRE las mismas dos marcas (el 0 y el 30).
""")
    try:
        input("  Enter para empezar...")
    except (EOFError, KeyboardInterrupt):
        return

    cap = abrir(idx)
    if cap is None:
        print("  No pude abrir la camara %d." % idx)
        return
    cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, ancho)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, alto)
    cap.set(cv2.CAP_PROP_AUTOFOCUS, 0)
    if foco is not None:
        cap.set(cv2.CAP_PROP_FOCUS, float(foco))
    for _ in range(15):
        cap.read()

    esc = min(1.0, MAX_PANTALLA / float(ancho))
    cv2.namedWindow(VENTANA, cv2.WINDOW_AUTOSIZE)
    cv2.setMouseCallback(VENTANA, clic, {"escala": esc})

    medidas = []
    for n, (nombre, instruccion) in enumerate(POSICIONES, 1):
        print("\n  --- FOTO %d de 3: %s ---" % (n, instruccion))
        congelada = None
        estado["puntos"] = []
        aceptada = False
        while not aceptada:
            if congelada is None:
                ok, img = cap.read()
                if not ok or img is None:
                    continue
                base = img
            else:
                base = congelada
            vista, dist = pintar(base, congelada is not None, instruccion, n)
            if esc < 1.0:
                vista = cv2.resize(vista, None, fx=esc, fy=esc, interpolation=cv2.INTER_AREA)
            cv2.imshow(VENTANA, vista)
            k = cv2.waitKey(20) & 0xFF

            if k in (ord("q"), ord("Q"), 27):
                cap.release(); cv2.destroyAllWindows()
                print("\n  Cancelado.")
                return
            if k == ord(" ") and congelada is None:
                congelada = base.copy()
                estado["puntos"] = []
            if k in (ord("r"), ord("R")):
                congelada = None
                estado["puntos"] = []
            if k in (ord("c"), ord("C")):
                estado["puntos"] = []
            if k in (13, 10) and dist:
                ruta = os.path.join(CARPETA, "distorsion_%s.jpg" % nombre)
                cv2.imwrite(ruta, congelada, [int(cv2.IMWRITE_JPEG_QUALITY), 95])
                medidas.append(dict(posicion=nombre, px=round(dist, 2),
                                    punto_1=estado["puntos"][0],
                                    punto_2=estado["puntos"][1],
                                    centro_x=(estado["puntos"][0][0] + estado["puntos"][1][0]) // 2,
                                    foto=os.path.basename(ruta)))
                print("     %.1f px   ->  %s" % (dist, os.path.basename(ruta)))
                aceptada = True

    cap.release()
    cv2.destroyAllWindows()

    # ------------------------------------------------------ conclusiones
    px = np.array([m["px"] for m in medidas], float)
    print("\n" + "=" * 68)
    print("  RESULTADO")
    print("=" * 68)
    print("\n  %-14s %-12s %-14s %s" % ("posicion", "pixeles", "centro en x", "respecto al centro"))
    print("  " + "-" * 62)
    ref = next((m["px"] for m in medidas if m["posicion"] == "centro"), px.mean())
    for m in medidas:
        print("  %-14s %-12.1f %-14d %+.2f%%"
              % (m["posicion"], m["px"], m["centro_x"], (m["px"] / ref - 1) * 100))

    variacion = (px.max() - px.min()) / px.mean() * 100
    print("\n  Variacion total: %.2f%%  (min %.1f  max %.1f px)" % (variacion, px.min(), px.max()))

    print("\n  QUE SIGNIFICA:")
    if variacion < 1.5:
        print("     Menos del 1,5%%. El lente NO distorsiona de forma")
        print("     apreciable en la zona donde caen las botellas.")
        print("     No hay nada que corregir: una escala unica sirve.")
    elif variacion < 4.0:
        print("     Entre 1,5%% y 4%%. Hay algo de distorsion, pero es chica")
        print("     frente al margen de +-15%% del programa.")
        print("     Se puede vivir con ella, o corregirla si sobra tiempo.")
    else:
        print("     Mas del 4%%. La distorsion SI importa: la misma botella")
        print("     medira distinto segun donde caiga.")
        print("     Hay que corregir el lente antes de armar el catalogo.")
    print("\n     Recuerda: si la regla no quedo siempre apoyada en el FONDO")
    print("     de la pala, parte de esta variacion es altura, no lente.")

    datos = dict(medidas=medidas,
                 variacion_pct=round(variacion, 3),
                 referencia_centro_px=round(float(ref), 2),
                 cm_por_px_calibrado=cmpx,
                 camara=cam)
    with open(SALIDA, "w", encoding="utf-8") as f:
        json.dump(datos, f, ensure_ascii=False, indent=1)
    print("\n  Guardado en: %s" % SALIDA)
    print("  Fotos: distorsion_izquierda.jpg, distorsion_centro.jpg, distorsion_derecha.jpg\n")


if __name__ == "__main__":
    main()
