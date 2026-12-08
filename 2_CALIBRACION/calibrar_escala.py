# -*- coding: utf-8 -*-
"""
CALIBRAR LA ESCALA   -   ReFacil A05
====================================

Le ensenia a la camara cuanto mide un pixel en centimetros.

La camara solo ve pixeles: no sabe que es un centimetro. Si le mostramos algo
cuyo tamanio real conocemos -- una regla apoyada en la pala -- podemos calcular
cuantos centimetros vale cada pixel, y de ahi en adelante traducir cualquier
medida.

Como la camara va FIJA en el cajon, esto se hace UNA sola vez. Mientras nadie
mueva la camara ni la pala, el numero sigue valiendo.

COMO SE USA
-----------
  1. Apoya una regla a lo largo de la pala, dentro del cajon, bien plana y
     lo mas centrada posible.
  2. Corre este programa.
  3. Cuando la veas bien en pantalla, aprieta ESPACIO para congelar la imagen.
  4. Haz clic en dos marcas de la regla que esten LEJOS entre si (por ejemplo
     el 0 y el 15). Mientras mas separadas, mas exacta sale la medida.
  5. Escribe cuantos centimetros hay entre esos dos puntos.
  6. Aprieta S para guardar.

Deja dos archivos en esta carpeta:
     foto_calibracion.jpg    la foto, por si hay que revisarla
     escala.json             el resultado, que usaran los demas programas

IMPORTANTE: la regla tiene que estar APOYADA EN LA PALA, a la misma altura a
la que van a quedar las botellas. Si la pones mas arriba o mas abajo, la
escala sale distinta, porque lo que esta mas cerca de la camara se ve mas
grande.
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
FOTO = os.path.join(CARPETA, "foto_calibracion.jpg")
ESCALA = os.path.join(CARPETA, "escala.json")

ES_WINDOWS = platform.system() == "Windows"
ANCHO, ALTO = 1920, 1080          # lo que decidimos en el diagnostico
VENTANA = "Calibrar escala - ReFacil"
MAX_PANTALLA = 1280               # ancho al que se muestra, para que quepa


# ============================================================ camara
def abrir(idx, intentos=5):
    backend = cv2.CAP_DSHOW if ES_WINDOWS else 0
    cap = cv2.VideoCapture(idx, backend)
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


def buscar_camaras(maximo=6):
    """Indices de camara que responden, con la resolucion con que arrancan."""
    encontradas = []
    print("  Buscando camaras", end="", flush=True)
    for i in range(maximo):
        print(".", end="", flush=True)
        cap = abrir(i)
        if cap is not None:
            w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
            encontradas.append((i, w, h))
            cap.release()
    print()
    return encontradas


def elegir_camara():
    """Muestra cada camara EN VIVO para que elijas cual es la correcta.

    Siempre pregunta, aunque encuentre una sola: la webcam USB puede tardar
    en responder y no salir en la busqueda, y desde aqui se puede escribir
    su numero igual.
    """
    camaras = buscar_camaras()
    if camaras:
        print("\n  Encontradas: %s" % ", ".join(str(i) for i, _, _ in camaras))
    else:
        print("\n  No encontre ninguna en la busqueda automatica.")
        print("  Igual puedes escribir el numero a mano mas abajo.")

    print("\n  Te voy a mostrar cada una EN VIVO para que elijas.")
    print("  En cada ventana:   S = es esta    N = siguiente    Q = escribir el numero")
    print("  (si la ventana no aparece, buscala en la barra de tareas)")
    print("\n  OJO: no se calibra nada hasta que aprietes S en la correcta.")

    for i, w, h in camaras:
        cap = abrir(i)
        if cap is None:
            continue
        v = "Camara %d" % i
        cv2.namedWindow(v, cv2.WINDOW_NORMAL)
        cv2.resizeWindow(v, 900, 620)
        elegida, t0 = None, time.time()
        while True:
            ok, img = cap.read()
            if ok and img is not None:
                z = img.copy()
                cv2.rectangle(z, (0, 0), (660, 52), (0, 0, 0), -1)
                cv2.putText(z, "Camara %d    S = es esta    N = siguiente" % i,
                            (12, 36), cv2.FONT_HERSHEY_SIMPLEX, 0.8,
                            (0, 255, 255), 2, cv2.LINE_AA)
                cv2.imshow(v, z)
            k = cv2.waitKey(30) & 0xFF
            if k in (ord("s"), ord("S")):
                elegida = i; break
            if k in (ord("n"), ord("N")):
                break
            if k in (ord("q"), ord("Q"), 27):
                elegida = -1; break
            if time.time() - t0 > 180:
                break
        cap.release(); cv2.destroyWindow(v); cv2.waitKey(1)
        if elegida == -1:
            break
        if elegida is not None:
            return elegida

    # ninguna elegida, o apreto Q: escribirla a mano, comprobando que responda
    print("\n  Elige escribiendo el numero:")
    for i, w, h in camaras:
        print("     %d  (arranca en %dx%d)" % (i, w, h))
    print("     x  cancelar")
    while True:
        try:
            t = input("\n  Numero de camara: ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            return None
        if t in ("x", "q", ""):
            return None
        try:
            n = int(t)
        except ValueError:
            print("  Eso no es un numero.")
            continue
        cap = abrir(n)
        if cap is None:
            print("  La camara %d no responde. Prueba otro numero." % n)
            continue
        cap.release()
        return n


def preparar(cap):
    """Deja la camara en 1920x1080 MJPG y con el foco CLAVADO.

    El foco se fija asi: primero se deja que el autofoco haga su trabajo y
    enfoque la pala, y recien entonces se lee a que valor llego y se clava
    ahi. Asi queda enfocado Y quieto. El valor se guarda, porque el programa
    de captura tiene que usar exactamente el mismo o la escala cambia.
    """
    cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, ANCHO)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, ALTO)

    print("  Dejando que el autofoco enfoque la pala...", flush=True)
    cap.set(cv2.CAP_PROP_AUTOFOCUS, 1)
    for _ in range(90):
        cap.read()
    foco = cap.get(cv2.CAP_PROP_FOCUS)
    cap.set(cv2.CAP_PROP_AUTOFOCUS, 0)
    if foco is not None and foco >= 0:
        cap.set(cv2.CAP_PROP_FOCUS, foco)
        print("  Foco clavado en %.0f" % foco)
    else:
        print("  La camara no informa el foco; queda como este.")
    for _ in range(10):
        cap.read()

    ok, img = cap.read()
    real = (img.shape[1], img.shape[0]) if ok and img is not None else (0, 0)
    print("  Resolucion: %dx%d" % real)
    return dict(foco=float(foco) if foco is not None else None,
                ancho=real[0], alto=real[1])


# ============================================================ interfaz
estado = dict(puntos=[], raton=(0, 0))


def al_hacer_clic(evento, x, y, flags, parametros):
    esc = parametros["escala"]
    if evento == cv2.EVENT_MOUSEMOVE:
        estado["raton"] = (int(x / esc), int(y / esc))
    elif evento == cv2.EVENT_LBUTTONDOWN:
        if len(estado["puntos"]) >= 2:
            estado["puntos"] = []
        estado["puntos"].append((int(x / esc), int(y / esc)))


def lupa(img, centro, lado=90, aumento=4):
    """Recorte ampliado alrededor del cursor, para poder clicar con precision."""
    H, W = img.shape[:2]
    cx, cy = centro
    m = lado // 2
    x1, y1 = max(0, cx - m), max(0, cy - m)
    x2, y2 = min(W, cx + m), min(H, cy + m)
    if x2 - x1 < 10 or y2 - y1 < 10:
        return None
    z = cv2.resize(img[y1:y2, x1:x2], None, fx=aumento, fy=aumento,
                   interpolation=cv2.INTER_NEAREST)
    h, w = z.shape[:2]
    cv2.line(z, (w // 2, 0), (w // 2, h), (0, 255, 255), 1)
    cv2.line(z, (0, h // 2), (w, h // 2), (0, 255, 255), 1)
    cv2.rectangle(z, (0, 0), (w - 1, h - 1), (255, 255, 255), 2)
    return z


def texto(img, t, x, y, tam=0.7, col=(255, 255, 255), grosor=2):
    cv2.putText(img, t, (x, y), cv2.FONT_HERSHEY_SIMPLEX, tam, (0, 0, 0),
                grosor + 3, cv2.LINE_AA)
    cv2.putText(img, t, (x, y), cv2.FONT_HERSHEY_SIMPLEX, tam, col,
                grosor, cv2.LINE_AA)


def pintar(base, congelada):
    """Dibuja los puntos, la linea y las instrucciones sobre la imagen."""
    v = base.copy()
    H, W = v.shape[:2]
    pts = estado["puntos"]

    for i, p in enumerate(pts):
        cv2.drawMarker(v, p, (0, 0, 0), cv2.MARKER_CROSS, 40, 6)
        cv2.drawMarker(v, p, (0, 255, 255), cv2.MARKER_CROSS, 40, 2)
        cv2.circle(v, p, 9, (0, 255, 255), 2)
        texto(v, "%d" % (i + 1), p[0] + 14, p[1] - 14, 0.9, (0, 255, 255))

    dist = None
    if len(pts) == 2:
        cv2.line(v, pts[0], pts[1], (0, 0, 0), 6)
        cv2.line(v, pts[0], pts[1], (0, 255, 255), 2)
        dist = float(np.hypot(pts[1][0] - pts[0][0], pts[1][1] - pts[0][1]))
        mx = (pts[0][0] + pts[1][0]) // 2
        my = (pts[0][1] + pts[1][1]) // 2
        texto(v, "%.1f px" % dist, mx + 16, my - 16, 0.9, (0, 255, 255))

    # franja de instrucciones
    cv2.rectangle(v, (0, 0), (W, 112), (0, 0, 0), -1)
    if not congelada:
        texto(v, "Pon la regla sobre la pala, a lo largo", 16, 40, 0.9, (0, 255, 255))
        texto(v, "ESPACIO = congelar la imagen        Q = salir", 16, 82, 0.75)
    else:
        if len(pts) < 2:
            texto(v, "Clic en DOS marcas de la regla, bien separadas "
                     "(ej: el 0 y el 15)", 16, 40, 0.85, (0, 255, 255))
        else:
            texto(v, "Listo: ahora aprieta M para escribir cuantos cm hay",
                  16, 40, 0.85, (0, 255, 0))
        texto(v, "M = medir    R = repetir la foto    C = borrar puntos    Q = salir",
              16, 82, 0.7)

    if congelada:
        z = lupa(base, estado["raton"])
        if z is not None:
            zh, zw = z.shape[:2]
            v[H - zh - 12:H - 12, W - zw - 12:W - 12] = z
    return v, dist


# ============================================================ principal
def main():
    ap = argparse.ArgumentParser(description="Calibrar la escala - ReFacil A05")
    ap.add_argument("--camara", type=int, default=None)
    a = ap.parse_args()

    print("\n" + "=" * 66)
    print("  CALIBRAR LA ESCALA  -  ReFacil A05")
    print("=" * 66)
    print("""
  Antes de empezar:
     - Apoya una REGLA a lo largo de la pala, DENTRO del cajon.
     - Tiene que quedar plana y apoyada en la pala, a la misma altura
       a la que van a quedar las botellas.
     - Cierra Teams, Zoom y el navegador si pueden estar usando la camara.
""")

    idx = a.camara
    if idx is None:
        idx = elegir_camara()
        if idx is None:
            print("\n  Cancelado. Si ya sabes cual es, corre:")
            print("     CALIBRAR.bat --camara N")
            return
    print("\n  >>> Usando la camara %d <<<" % idx)

    cap = abrir(idx)
    if cap is None:
        print("  No pude abrir la camara %d." % idx)
        return
    ajustes = preparar(cap)

    esc = min(1.0, MAX_PANTALLA / float(max(1, ajustes["ancho"])))
    cv2.namedWindow(VENTANA, cv2.WINDOW_AUTOSIZE)
    cv2.setMouseCallback(VENTANA, al_hacer_clic, {"escala": esc})

    congelada = None
    distancia_px = None
    cm_por_px = None
    cm_reales = None

    print("\n  ESPACIO = congelar    Q = salir\n")
    while True:
        if congelada is None:
            ok, img = cap.read()
            if not ok or img is None:
                continue
            base = img
        else:
            base = congelada

        vista, dist = pintar(base, congelada is not None)
        if esc < 1.0:
            vista = cv2.resize(vista, None, fx=esc, fy=esc,
                               interpolation=cv2.INTER_AREA)
        cv2.imshow(VENTANA, vista)
        k = cv2.waitKey(20) & 0xFF

        if k in (ord("q"), ord("Q"), 27):
            break

        if k == ord(" ") and congelada is None:
            congelada = base.copy()
            estado["puntos"] = []
            print("  Imagen congelada. Marca dos puntos de la regla.")

        if k in (ord("r"), ord("R")):
            congelada = None
            estado["puntos"] = []
            cm_por_px = None
            print("  Volviendo al video en vivo.")

        if k in (ord("c"), ord("C")):
            estado["puntos"] = []

        if k in (ord("m"), ord("M")) and dist:
            print("\n  Entre los dos puntos hay %.1f pixeles." % dist)
            try:
                t = input("  Cuantos CENTIMETROS hay entre ellos? ").strip().replace(",", ".")
                cm = float(t)
            except (ValueError, EOFError, KeyboardInterrupt):
                print("  Valor no valido.")
                continue
            if cm <= 0:
                print("  Tiene que ser mayor que cero.")
                continue
            distancia_px = dist
            cm_reales = cm
            cm_por_px = cm / dist
            print("\n  --------------------------------------------------")
            print("   1 pixel = %.5f cm" % cm_por_px)
            print("   El ancho completo de la foto (%d px) son %.1f cm"
                  % (ajustes["ancho"], ajustes["ancho"] * cm_por_px))
            print("  --------------------------------------------------")
            print("\n   Aprieta S para guardar, o R para repetir.\n")

        if k in (ord("s"), ord("S")) and cm_por_px:
            cv2.imwrite(FOTO, congelada, [int(cv2.IMWRITE_JPEG_QUALITY), 95])
            datos = dict(
                cm_por_px=round(cm_por_px, 6),
                px_por_cm=round(1.0 / cm_por_px, 3),
                medido=dict(distancia_px=round(distancia_px, 2),
                            centimetros=cm_reales,
                            punto_1=estado["puntos"][0],
                            punto_2=estado["puntos"][1]),
                camara=dict(indice=idx, ancho=ajustes["ancho"],
                            alto=ajustes["alto"], foco=ajustes["foco"],
                            formato="MJPG"),
                ancho_visible_cm=round(ajustes["ancho"] * cm_por_px, 2),
                alto_visible_cm=round(ajustes["alto"] * cm_por_px, 2),
                nota=("Valido mientras no se muevan la camara ni la pala, y "
                      "mientras se capture a esta misma resolucion y con este "
                      "mismo foco."))
            with open(ESCALA, "w", encoding="utf-8") as f:
                json.dump(datos, f, ensure_ascii=False, indent=1)
            print("  Guardado:")
            print("     %s" % FOTO)
            print("     %s" % ESCALA)
            break

    cap.release()
    cv2.destroyAllWindows()
    if cm_por_px is None:
        print("\n  No se guardo nada.")


if __name__ == "__main__":
    main()
