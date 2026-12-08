# -*- coding: utf-8 -*-
"""
captura_peso.py  -  Recolecta datos para el regresor de peso
=============================================================
Lee el catalogo de botellas desde 'Datos Botellas.xlsx' y muestra un menu
numerado en la consola.  YOLO detecta la botella y si tiene tapa.

Flujo:
  1. Pon la botella en la pala
  2. Escribe el NUMERO del catalogo y presiona ENTER
  3. Se guarda la imagen recortada + todos los datos del Excel
  4. Siguiente botella.  Q para salir.  'menu' para ver el catalogo.
"""
import argparse
import csv
import json
import os
import sys
import threading

import cv2
import camara
import deteccion

AQUI = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.dirname(AQUI)
ESCALA = os.path.join(BASE, "2_CALIBRACION", "escala.json")
MODELO = os.path.join(BASE, "5_PROGRAMA", "trabajo", "final", "detector_final.pt")

# Posibles ubicaciones del Excel
EXCEL_OPCIONES = [
    os.path.join(BASE, "Datos Botellas.xlsx"),
    os.path.join(BASE, "Datos_Botellas.xlsx"),
    os.path.join(AQUI, "Datos Botellas.xlsx"),
    os.path.join(AQUI, "Datos_Botellas.xlsx"),
]

# Carpeta de salida
SALIDA = os.path.join(BASE, "7_DATOS_PESO")
RECORTES = os.path.join(SALIDA, "recortes")
CSV_PATH = os.path.join(SALIDA, "datos_peso.csv")

VERDE = (60, 200, 60)
NARANJO = (40, 140, 255)
CYAN = (255, 220, 50)


# ---- Catalogo desde Excel ------------------------------------------------

def cargar_catalogo():
    """Lee el Excel y agrupa por marca + litros (un item del menu
    cubre con y sin tapa, porque YOLO detecta la tapa solo)."""
    import openpyxl

    ruta = None
    for op in EXCEL_OPCIONES:
        if os.path.exists(op):
            ruta = op
            break
    if ruta is None:
        print("ERROR: No encuentro 'Datos Botellas.xlsx'")
        print("Buscado en:")
        for op in EXCEL_OPCIONES:
            print("  ", op)
        sys.exit(1)

    wb = openpyxl.load_workbook(ruta, data_only=True)
    ws = wb.active

    filas = []
    for r in range(2, ws.max_row + 1):
        marca = (ws.cell(r, 3).value or "").strip()
        litros = ws.cell(r, 4).value
        gramos = ws.cell(r, 5).value
        tapa = (ws.cell(r, 6).value or "").strip().lower()
        if marca and litros is not None and gramos is not None:
            filas.append(dict(marca=marca, litros=float(litros),
                              gramos=float(gramos), tapa=tapa))

    # Agrupar por marca + litros
    grupos = {}
    for f in filas:
        clave = (f["marca"].lower(), f["litros"])
        if clave not in grupos:
            grupos[clave] = {"marca": f["marca"], "litros": f["litros"],
                             "con": None, "sin": None}
        if f["tapa"] == "con":
            grupos[clave]["con"] = f["gramos"]
        else:
            grupos[clave]["sin"] = f["gramos"]

    catalogo = sorted(grupos.values(),
                      key=lambda g: (g["marca"].lower(), g["litros"]))
    print("Catalogo cargado: %d items desde %s" % (len(catalogo), ruta))
    return catalogo


def mostrar_catalogo(catalogo):
    """Imprime el menu numerado en la consola."""
    print()
    print("=" * 62)
    print("  #  | Marca              | Litros | Con tapa | Sin tapa")
    print("-" * 62)
    for i, item in enumerate(catalogo):
        con = "%5.1fg" % item["con"] if item["con"] is not None else "  -  "
        sin = "%5.1fg" % item["sin"] if item["sin"] is not None else "  -  "
        print(" %2d  | %-18s | %5.2fL | %7s  | %7s" %
              (i + 1, item["marca"], item["litros"], con, sin))
    print("=" * 62)
    print()


# ---- Guardar datos -------------------------------------------------------

def contar_existentes():
    if not os.path.exists(CSV_PATH):
        return 0
    with open(CSV_PATH, "r") as f:
        return max(0, sum(1 for _ in f) - 1)


def guardar_muestra(frame, det, item, idx, cm_por_px, factor):
    """Guarda imagen recortada + linea en CSV. Retorna (nombre, peso, tapa)."""
    x1, y1, x2, y2 = det["caja"]
    h, w = frame.shape[:2]
    margen = 10
    recorte = frame[max(0, y1 - margen):min(h, y2 + margen),
                     max(0, x1 - margen):min(w, x2 + margen)]

    nombre_img = "botella_%03d.png" % idx
    cv2.imwrite(os.path.join(RECORTES, nombre_img), recorte)

    alto_px = det["alto_px"]
    ancho_px = det["ancho_px"]
    tapa = "con" if det["clase"] == 0 else "sin"

    # Peso segun tapa detectada
    peso_g = item[tapa]
    if peso_g is None:
        peso_g = item["con"] if item["con"] is not None else item["sin"]

    if cm_por_px:
        alto_cm = round(max(alto_px, ancho_px) * cm_por_px * factor, 1)
        ancho_cm = round(min(alto_px, ancho_px) * cm_por_px * factor, 1)
        area_cm2 = round(alto_cm * ancho_cm, 1)
    else:
        alto_cm = ancho_cm = area_cm2 = ""

    nuevo = not os.path.exists(CSV_PATH)
    with open(CSV_PATH, "a", newline="") as f:
        escritor = csv.writer(f)
        if nuevo:
            escritor.writerow(["id", "imagen", "marca", "litros", "tapa",
                                "peso_real_g", "alto_cm", "ancho_cm",
                                "area_cm2", "alto_px", "ancho_px",
                                "confianza"])
        escritor.writerow([idx, nombre_img, item["marca"], item["litros"],
                            tapa, peso_g, alto_cm, ancho_cm, area_cm2,
                            alto_px, ancho_px, round(det["conf"], 3)])

    return nombre_img, peso_g, tapa


# ---- Input no-bloqueante -------------------------------------------------

class InputThread:
    """Lee input del teclado en un hilo aparte para no congelar la camara."""
    def __init__(self):
        self.valor = None
        self.listo = False

    def pedir(self, prompt):
        self.valor = None
        self.listo = False
        print(prompt, end="", flush=True)
        t = threading.Thread(target=self._leer, daemon=True)
        t.start()

    def _leer(self):
        try:
            self.valor = input()
        except EOFError:
            self.valor = None
        self.listo = True


# ---- Main -----------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--conf", type=float, default=0.4)
    ap.add_argument("--camara", type=int, default=None)
    ap.add_argument("--modelo", default=MODELO)
    a = ap.parse_args()

    if not os.path.exists(a.modelo):
        print("No encuentro el modelo:\n   %s" % a.modelo)
        return

    os.makedirs(RECORTES, exist_ok=True)

    # --- Cargar catalogo ---
    catalogo = cargar_catalogo()
    mostrar_catalogo(catalogo)

    # --- Camara ---
    cfg = json.load(open(ESCALA)) if os.path.exists(ESCALA) else {}
    cam_cfg = cfg.get("camara", {})
    idx_cam = a.camara if a.camara is not None else int(cam_cfg.get("indice", 0))
    cm_px = cfg.get("cm_por_px")
    factor = cfg.get("factor_correccion", 1.0)

    print("Abriendo camara %d..." % idx_cam)
    cap = camara.abrir(idx_cam)
    if cap is None:
        print("No pude abrir la camara.")
        return
    camara.preparar(cap, cam_cfg)

    print("Cargando modelo...")
    det = deteccion.Detector(a.modelo, conf=a.conf)

    n = contar_existentes()
    print()
    print("=" * 55)
    print("  CAPTURA DE DATOS PARA REGRESOR DE PESO")
    print("=" * 55)
    print("  Muestras existentes: %d" % n)
    print()
    print("  Pon una botella -> escribe su NUMERO -> ENTER")
    print("  'menu' = ver catalogo | 'q' = salir")
    print("=" * 55)
    print()

    cv2.namedWindow("Captura peso", cv2.WINDOW_NORMAL)
    ultima_det = None
    ultimo_frame = None

    inp = InputThread()
    inp.pedir("  Botella #: ")

    while True:
        ok, frame = cap.read()
        if not ok:
            continue

        # --- Deteccion ---
        dets = det.detectar(frame)
        vista = frame.copy()

        if dets:
            d = dets[0]
            ultima_det = d
            ultimo_frame = frame.copy()
            x1, y1, x2, y2 = d["caja"]
            col = VERDE if d["clase"] == 0 else NARANJO
            cv2.rectangle(vista, (x1, y1), (x2, y2), col, 4)
            etiq = "%s %.0f%%" % (d["etiqueta"], d["conf"] * 100)
            cv2.putText(vista, etiq, (x1 + 6, max(y1 - 12, 34)),
                        cv2.FONT_HERSHEY_SIMPLEX, 1.1, col, 3)
        else:
            ultima_det = None

        # --- Barra superior ---
        cv2.rectangle(vista, (0, 0), (vista.shape[1], 50), (30, 30, 30), -1)
        if ultima_det:
            cv2.putText(vista,
                        "Escribe numero + ENTER | Muestras: %d" % n,
                        (15, 35), cv2.FONT_HERSHEY_SIMPLEX, 0.9, CYAN, 2)
        else:
            cv2.putText(vista,
                        "Pon una botella... | Muestras: %d" % n,
                        (15, 35), cv2.FONT_HERSHEY_SIMPLEX, 0.9,
                        (180, 180, 180), 2)

        cv2.imshow("Captura peso", vista)
        cv2.waitKey(1)

        # --- Revisar input ---
        if not inp.listo:
            continue

        texto = (inp.valor or "").strip().lower()

        if texto == "q":
            break

        if texto == "menu":
            mostrar_catalogo(catalogo)
            inp.pedir("  Botella #: ")
            continue

        if ultima_det is None:
            print("  (!) No hay botella detectada. Pon una y vuelve a intentar.")
            inp.pedir("  Botella #: ")
            continue

        try:
            num = int(texto)
            if num < 1 or num > len(catalogo):
                raise ValueError
        except ValueError:
            print("  (!) Numero no valido (1-%d)." % len(catalogo))
            inp.pedir("  Botella #: ")
            continue

        item = catalogo[num - 1]
        n += 1
        nombre, peso, tapa = guardar_muestra(
            ultimo_frame, ultima_det, item, n, cm_px, factor)
        print("  OK -> %s %sL | %s tapa = %sg | %s | Total: %d" %
              (item["marca"], item["litros"], tapa, peso, nombre, n))
        inp.pedir("  Botella #: ")

    cap.release()
    cv2.destroyAllWindows()
    print()
    print("Listo. %d muestras guardadas en:" % n)
    print("  Imagenes: %s" % RECORTES)
    print("  CSV:      %s" % CSV_PATH)


if __name__ == "__main__":
    main()
