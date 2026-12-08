# -*- coding: utf-8 -*-
"""
TOMAR FOTOS   -   ReFacil A05   (camara nueva, cajon prototipo)
===============================================================

Saca las fotos del dataset y las nombra solas, sin que haya que escribir
nada a mano en cada una.

POR QUE IMPORTA QUE LAS NOMBRE EL PROGRAMA
------------------------------------------
En el dataset anterior aparecieron DOS grupos mal rotulados: decian "sin
tapa" cuando la botella si la tenia. Se detectaron tarde, cruzando las
cajas dibujadas a mano con la planilla de pesos, y hubo que parchearlos.

Aqui el estado se elige una vez en pantalla y se mantiene hasta que lo
cambies, asi que ese error no puede ocurrir: lo que se ve en pantalla es
exactamente lo que se escribe en el nombre del archivo.

NOMBRE DE LOS ARCHIVOS
----------------------
Se mantiene el mismo esquema de siempre:

    botella_<marca>_<ml>_<gramos>_<limpia>_<tapa>_<numero>.jpg

              limpia : 1 = limpia      0 = sucia
              tapa   : 1 = con tapa    0 = sin tapa

Ejemplo:  botella_cocacola_1500_42.45_1_1_007.jpg
          Coca-Cola 1,5 L de 42,45 g, limpia, con tapa, foto 7 del grupo.

CONFIGURACION DE LA CAMARA
--------------------------
La toma de `2_CALIBRACION/escala.json`, para que todas las fotos salgan con
el mismo aumento que la calibracion:

    camara 1  ·  1920x1080  ·  MJPG  ·  DirectShow  ·  foco clavado

Ademas CLAVA LA EXPOSICION y el BALANCE DE BLANCOS. Si quedan en
automatico, la camara los va cambiando sola entre foto y foto y el
clasificador aprende esas variaciones en vez de aprender la botella.
"""

import datetime as dt
import json
import os
import platform
import re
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
BOTELLAS = os.path.join(CARPETA, "botellas.json")
ESCALA = os.path.join(os.path.dirname(CARPETA), "2_CALIBRACION", "escala.json")

ES_WINDOWS = platform.system() == "Windows"
MAX_PANTALLA = 1280
VENTANA = "Tomar fotos - ReFacil A05"

PAT = re.compile(r"botella_([a-z0-9]+)_(\d+)_([\d.]+)_(\d)_(\d)_(\d+)", re.I)

VERDE = (0, 220, 0)
AMBAR = (0, 200, 255)
ROJO = (0, 60, 255)
CIAN = (255, 255, 0)
BLANCO = (255, 255, 255)


# ====================================================== utilidades de pantalla
def texto(img, t, x, y, tam=0.7, col=BLANCO, gr=2):
    cv2.putText(img, t, (x, y), cv2.FONT_HERSHEY_SIMPLEX, tam, (0, 0, 0), gr + 4, cv2.LINE_AA)
    cv2.putText(img, t, (x, y), cv2.FONT_HERSHEY_SIMPLEX, tam, col, gr, cv2.LINE_AA)


def nitidez(img):
    """Cuan enfocada esta la imagen, mirando solo la franja central.

    Se mide la varianza del Laplaciano: cuanto mas marcados son los bordes,
    mas alto el numero. Sirve para VER si el foco esta bien antes de sacar
    500 fotos borrosas, que es un dia perdido que no se nota hasta revisarlas.

    El valor absoluto no significa nada por si solo: lo que importa es
    moverlo con + y - y quedarse donde sea MAS ALTO.
    """
    H, W = img.shape[:2]
    franja = img[H // 4:3 * H // 4, W // 4:3 * W // 4]
    g = cv2.cvtColor(franja, cv2.COLOR_BGR2GRAY)
    if g.shape[1] > 600:
        g = cv2.resize(g, (600, int(600 * g.shape[0] / g.shape[1])))
    return float(cv2.Laplacian(g, cv2.CV_64F).var())


# ============================================================ camara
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


def preparar(cap, cfg):
    """Deja la camara fija: resolucion, formato, foco, exposicion y color.

    Todo lo que la camara pueda ajustar sola hay que apagarlo. Una foto
    tomada con otra exposicion es, para el modelo, una botella distinta.
    """
    cam = cfg.get("camara", {})
    ancho = int(cam.get("ancho", 1920))
    alto = int(cam.get("alto", 1080))
    foco = cam.get("foco")

    cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, ancho)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, alto)

    # --- foco: el valor que guardo la calibracion ---
    cap.set(cv2.CAP_PROP_AUTOFOCUS, 0)
    if foco is not None:
        cap.set(cv2.CAP_PROP_FOCUS, float(foco))

    # --- exposicion: dejar que se asiente y despues clavarla ---
    print("  Dejando que la exposicion se asiente...", flush=True)
    for _ in range(60):
        cap.read()
    exp = cap.get(cv2.CAP_PROP_EXPOSURE)
    if exp is not None and exp != -1:
        cap.set(cv2.CAP_PROP_EXPOSURE, exp)      # escribirla la pasa a manual
        print("  Exposicion clavada en %.1f" % exp)
    else:
        print("  La camara no informa la exposicion.")

    # --- balance de blancos ---
    #
    # Esta camara deja APAGAR el balance automatico pero NO deja fijar la
    # temperatura de color (se comprobo en el diagnostico). Apagarlo sin
    # darle un valor la manda a su valor de fabrica, que con luz calida tine
    # todo de naranjo y satura: se pierde informacion de color, justo la que
    # hace falta para distinguir marcas y ver residuos.
    #
    # Asi que se apaga, se mide, y si el color se desvia se vuelve atras.
    def balance(im):
        """Cuan lejos del gris esta la imagen: azul dividido por rojo."""
        b, g, r = [float(c.mean()) for c in cv2.split(im)]
        return b / max(r, 1.0)

    for _ in range(20):
        cap.read()
    ok, antes = cap.read()
    ref = balance(antes) if ok and antes is not None else None

    cap.set(cv2.CAP_PROP_AUTO_WB, 0)
    for _ in range(20):
        cap.read()
    ok, despues = cap.read()
    ahora = balance(despues) if ok and despues is not None else None

    auto_wb = False
    if ref and ahora and abs(ahora - ref) / ref > 0.12:
        # apagarlo descuadro el color: mejor que lo siga ajustando la camara
        cap.set(cv2.CAP_PROP_AUTO_WB, 1)
        for _ in range(20):
            cap.read()
        auto_wb = True
        print("  Balance de blancos: se deja AUTOMATICO")
        print("     (al fijarlo el color se iba un %.0f%%; la camara no deja"
              % (abs(ahora - ref) / ref * 100))
        print("      elegir la temperatura, asi que automatico es mejor)")
    else:
        print("  Balance de blancos: fijado")

    ok, img = cap.read()
    real = (img.shape[1], img.shape[0]) if ok and img is not None else (ancho, alto)
    return dict(ancho=real[0], alto=real[1], foco=foco,
                exposicion=float(exp) if exp is not None else None,
                balance_auto=auto_wb, formato="MJPG",
                indice=int(cam.get("indice", 1)))


# ============================================================ estado
class Estado:
    """Lo que se va a escribir en el nombre del proximo archivo."""

    def __init__(self, botellas, salida):
        self.botellas = botellas
        self.salida = salida
        self.i = 0
        self.tapa = 1
        self.limpia = 1
        self.peso = None
        self.peso_manual = False
        self.contadores = {}
        self._contar_lo_que_ya_hay()
        self._peso_del_catalogo()

    # ------------------------------------------------- formato y pesos
    @property
    def botella(self):
        return self.botellas[self.i]

    @property
    def formato(self):
        return self.botella["formato"]

    def _peso_del_catalogo(self):
        if self.peso_manual:
            return
        b = self.botella
        g = b["g_con_tapa"] if self.tapa else b["g_sin_tapa"]
        self.peso = float(g) if g is not None else None

    def cambiar_formato(self, i):
        self.i = i % len(self.botellas)
        self.peso_manual = False
        self._peso_del_catalogo()

    def alternar_tapa(self):
        self.tapa = 1 - self.tapa
        self.peso_manual = False
        self._peso_del_catalogo()

    def alternar_limpia(self):
        self.limpia = 1 - self.limpia
        # Una botella sucia pesa mas que vacia: el peso del catalogo ya no
        # sirve y hay que pesarla. Se avisa poniendolo en rojo.
        if not self.limpia:
            self.peso_manual = False
            self._peso_del_catalogo()

    # ------------------------------------------------- nombres y conteo
    def clave(self):
        return (self.formato, "%.2f" % (self.peso or 0), self.limpia, self.tapa)

    def siguiente_numero(self):
        return self.contadores.get(self.clave(), 0) + 1

    def nombre(self):
        b = self.botella
        if self.peso is None:
            return None
        return "botella_%s_%d_%s_%d_%d_%03d.jpg" % (
            b["marca"], b["ml"], ("%.2f" % self.peso).rstrip("0").rstrip("."),
            self.limpia, self.tapa, self.siguiente_numero())

    def anotar(self):
        k = self.clave()
        self.contadores[k] = self.contadores.get(k, 0) + 1

    def _contar_lo_que_ya_hay(self):
        """Sigue la numeracion si la carpeta ya tiene fotos de antes."""
        if not os.path.isdir(self.salida):
            return
        for n in os.listdir(self.salida):
            m = PAT.search(n)
            if not m:
                continue
            fmt = "%s_%s" % (m.group(1).lower(), m.group(2))
            k = (fmt, "%.2f" % float(m.group(3)), int(m.group(4)), int(m.group(5)))
            self.contadores[k] = max(self.contadores.get(k, 0), int(m.group(6)))


# ============================================================ pantalla
def panel(img, e, ajustes, ultima, total, nit=None, mejor_nit=0.0):
    v = img.copy()
    H, W = v.shape[:2]

    alto_panel = 196
    cv2.rectangle(v, (0, 0), (W, alto_panel), (0, 0, 0), -1)

    # --- foco y nitidez, arriba a la derecha ---
    if nit is not None:
        x0 = W - 290
        texto(v, "FOCO %s" % ajustes.get("foco"), x0, 92, 0.62, (170, 170, 170), 1)
        texto(v, "[+] [-] ajustar", x0, 114, 0.52, (130, 130, 130), 1)
        # barra: compara con lo mejor visto en esta sesion
        frac = 0.0 if mejor_nit <= 0 else min(1.0, nit / mejor_nit)
        col = VERDE if frac > 0.9 else (AMBAR if frac > 0.7 else ROJO)
        cv2.rectangle(v, (x0, 128), (x0 + 240, 148), (60, 60, 60), -1)
        cv2.rectangle(v, (x0, 128), (x0 + int(240 * frac), 148), col, -1)
        texto(v, "nitidez %.0f" % nit, x0, 170, 0.56, col, 1)
        if frac <= 0.7:
            texto(v, "DESENFOCADA", x0 + 130, 170, 0.56, ROJO, 1)

    texto(v, "FORMATO", 16, 38, 0.62, (170, 170, 170), 1)
    texto(v, e.formato, 190, 38, 0.82, CIAN)
    texto(v, "[F] cambiar", W - 620, 38, 0.6, (150, 150, 150), 1)

    texto(v, "TAPA", 16, 78, 0.62, (170, 170, 170), 1)
    texto(v, "CON TAPA" if e.tapa else "SIN TAPA", 190, 78, 0.82,
          VERDE if e.tapa else AMBAR)
    texto(v, "[T] cambiar", W - 620, 78, 0.6, (150, 150, 150), 1)

    texto(v, "ESTADO", 16, 118, 0.62, (170, 170, 170), 1)
    texto(v, "LIMPIA" if e.limpia else "S U C I A", 190, 118, 0.82,
          VERDE if e.limpia else ROJO)
    texto(v, "[S] cambiar", W - 620, 118, 0.6, (150, 150, 150), 1)

    texto(v, "PESO", 16, 158, 0.62, (170, 170, 170), 1)
    if e.peso is None:
        texto(v, "sin peso - aprieta P", 190, 158, 0.78, ROJO)
    else:
        col = AMBAR if (not e.limpia and not e.peso_manual) else BLANCO
        fuente = "escrito" if e.peso_manual else "del catalogo"
        texto(v, "%.2f g" % e.peso, 190, 158, 0.82, col)
        texto(v, "(%s)" % fuente, 330, 158, 0.6, (150, 150, 150), 1)
    texto(v, "[P] cambiar", W - 620, 158, 0.6, (150, 150, 150), 1)

    # aviso: botella sucia con peso de catalogo
    if not e.limpia and not e.peso_manual:
        texto(v, "OJO: una botella sucia pesa mas. Pesala y aprieta P.",
              16, 188, 0.6, AMBAR, 1)
    else:
        n = e.nombre()
        texto(v, n if n else "-", 16, 188, 0.6, (200, 200, 200), 1)

    # pie
    cv2.rectangle(v, (0, H - 62), (W, H), (0, 0, 0), -1)
    texto(v, "[ESPACIO] capturar    [F] formato  [T] tapa  [S] sucia/limpia  "
             "[P] peso    [+/-] foco    [Q] salir", 16, H - 34, 0.6, (210, 210, 210), 1)
    estegrupo = e.contadores.get(e.clave(), 0)
    texto(v, "de este grupo: %d       total de la sesion: %d" % (estegrupo, total),
          16, H - 10, 0.58, (150, 150, 150), 1)

    if ultima and time.time() - ultima[1] < 1.2:
        texto(v, "GUARDADA: " + ultima[0], 16, alto_panel + 44, 0.72, VERDE)
        cv2.rectangle(v, (0, 0), (W - 1, H - 1), VERDE, 6)
    return v


class Entrada:
    """Escritura DENTRO de la ventana de OpenCV.

    No se puede usar input() de la consola: mientras input() espera, la
    ventana de OpenCV deja de procesar sus mensajes, Windows la da por
    colgada y el programa se cae. Por eso se escribe aqui mismo, leyendo
    las teclas por waitKey como todo lo demas.
    """

    def __init__(self):
        self.modo = None          # None | "formato" | "peso"
        self.buf = ""

    def abrir(self, modo):
        self.modo, self.buf = modo, ""

    def cerrar(self):
        self.modo, self.buf = None, ""

    def tecla(self, k):
        """Procesa una tecla. Devuelve 'ok', 'cancelar' o None."""
        if k == 27:                       # ESC
            return "cancelar"
        if k in (13, 10):                 # ENTER
            return "ok"
        if k in (8, 127):                 # BORRAR
            self.buf = self.buf[:-1]
            return None
        ch = chr(k) if 32 <= k < 127 else ""
        if self.modo == "formato":
            if ch.isdigit() and len(self.buf) < 2:
                self.buf += ch
        elif self.modo == "peso":
            if ch == ",":
                ch = "."
            if ch == "." and "." in self.buf:
                return None
            if (ch.isdigit() or ch == ".") and len(self.buf) < 7:
                self.buf += ch
        return None


def overlay_formatos(v, botellas, actual, buf):
    """Lista de formatos sobre el video, para elegir escribiendo el numero."""
    H, W = v.shape[:2]
    oscuro = np.zeros_like(v)
    cv2.addWeighted(v, 0.15, oscuro, 0.85, 0, v)

    texto(v, "ELEGIR FORMATO", 40, 64, 1.0, AMBAR)
    texto(v, "escribe el numero y aprieta ENTER        ESC = cancelar     "
             "BORRAR = corregir", 40, 104, 0.62, (175, 175, 175), 1)

    FILAS = 10
    x0, y0, dx, dy = 40, 168, 580, 44
    for i, b in enumerate(botellas):
        col, fila = divmod(i, FILAS)
        x, y = x0 + col * dx, y0 + fila * dy
        sel = (i == actual)
        if sel:
            cv2.rectangle(v, (x - 10, y - 30), (x + dx - 40, y + 12), (45, 45, 45), -1)
        texto(v, "%2d  %-20s %5.1f / %-5.1f g"
              % (i, b["formato"], b["g_sin_tapa"] or 0, b["g_con_tapa"] or 0),
              x, y, 0.6, CIAN if sel else (205, 205, 205), 2 if sel else 1)

    yb = y0 + FILAS * dy + 54
    texto(v, "numero:", 40, yb, 0.85, (175, 175, 175), 1)
    texto(v, (buf if buf else "_"), 215, yb, 1.15, VERDE)
    if buf:
        n = int(buf)
        if 0 <= n < len(botellas):
            texto(v, "-> " + botellas[n]["formato"], 330, yb, 0.9, CIAN)
        else:
            texto(v, "no existe ese numero", 330, yb, 0.8, ROJO)
    return v


def overlay_peso(v, e, buf):
    """Cuadro para escribir el peso de una botella sucia."""
    H, W = v.shape[:2]
    oscuro = np.zeros_like(v)
    cv2.addWeighted(v, 0.25, oscuro, 0.75, 0, v)

    x1, y1, x2, y2 = W // 2 - 460, H // 2 - 180, W // 2 + 460, H // 2 + 180
    cv2.rectangle(v, (x1, y1), (x2, y2), (0, 0, 0), -1)
    cv2.rectangle(v, (x1, y1), (x2, y2), AMBAR, 3)

    texto(v, "PESO REAL EN GRAMOS", x1 + 36, y1 + 60, 0.92, AMBAR)
    texto(v, "%s  %s" % (e.formato, "con tapa" if e.tapa else "sin tapa"),
          x1 + 36, y1 + 104, 0.66, (185, 185, 185), 1)
    if not e.limpia:
        texto(v, "Botella SUCIA: pesala en la balanza.", x1 + 36, y1 + 142, 0.62, ROJO, 1)
    else:
        texto(v, "Del catalogo seria %.2f g" % (e.peso or 0),
              x1 + 36, y1 + 142, 0.62, (185, 185, 185), 1)

    texto(v, (buf if buf else "_") + " g", x1 + 36, y1 + 226, 1.5, VERDE)
    texto(v, "ENTER = aceptar     ESC = cancelar     BORRAR = corregir",
          x1 + 36, y2 - 30, 0.6, (175, 175, 175), 1)
    return v


# ============================================================ principal
def main():
    print("\n" + "=" * 70)
    print("  TOMAR FOTOS  -  ReFacil A05")
    print("=" * 70)

    if not os.path.exists(ESCALA):
        print("\n  Falta 2_CALIBRACION/escala.json.")
        print("  Corre antes CALIBRAR.bat: de ahi salen el foco y la escala.")
        return
    cfg = json.load(open(ESCALA, encoding="utf-8"))

    if not os.path.exists(BOTELLAS):
        print("\n  Falta botellas.json en esta carpeta.")
        return
    botellas = json.load(open(BOTELLAS, encoding="utf-8"))

    sesion = "sesion_" + dt.datetime.now().strftime("%Y%m%d_%H%M")
    salida = os.path.join(CARPETA, sesion)
    os.makedirs(salida, exist_ok=True)

    idx = int(cfg.get("camara", {}).get("indice", 1))
    print("\n  Abriendo la camara %d..." % idx)
    cap = abrir(idx)
    if cap is None:
        print("  No pude abrir la camara %d." % idx)
        print("  Cierra Teams, Zoom y el navegador, y vuelve a intentar.")
        return
    ajustes = preparar(cap, cfg)
    print("  %dx%d  MJPG  foco %s  exposicion %s"
          % (ajustes["ancho"], ajustes["alto"], ajustes["foco"], ajustes["exposicion"]))
    print("\n  Fotos en: %s" % salida)
    print("""
  COMO SE USA:
     Elige formato, tapa y estado UNA VEZ, y despues saca todas las fotos
     que quieras de esa botella con ESPACIO. El nombre se arma solo.

     Cambia de estado solo cuando cambies de botella. Asi no hay forma de
     equivocarse en el rotulo.
""")

    e = Estado(botellas, salida)
    esc = min(1.0, MAX_PANTALLA / float(ajustes["ancho"]))
    cv2.namedWindow(VENTANA, cv2.WINDOW_AUTOSIZE)

    ultima = None
    total = 0
    registro = []
    mejor_nit = 0.0
    nit = None
    cuadro = 0
    entrada = Entrada()

    print("  Mira la barra de NITIDEZ arriba a la derecha. Si esta en rojo,")
    print("  ajusta el foco con + y - hasta que suba al maximo.\n")

    while True:
        ok, img = cap.read()
        if not ok or img is None:
            continue

        # la nitidez se mide cada pocos cuadros: no hace falta en cada uno
        cuadro += 1
        if cuadro % 4 == 0 or nit is None:
            nit = nitidez(img)
            mejor_nit = max(mejor_nit, nit)

        vista = panel(img, e, ajustes, ultima, total, nit, mejor_nit)
        if entrada.modo == "formato":
            vista = overlay_formatos(vista, botellas, e.i, entrada.buf)
        elif entrada.modo == "peso":
            vista = overlay_peso(vista, e, entrada.buf)
        if esc < 1.0:
            vista = cv2.resize(vista, None, fx=esc, fy=esc, interpolation=cv2.INTER_AREA)
        cv2.imshow(VENTANA, vista)
        k = cv2.waitKey(20) & 0xFF

        # --- mientras se escribe, las teclas van al cuadro de entrada ---
        if entrada.modo:
            if k == 255:
                continue
            r = entrada.tecla(k)
            if r == "cancelar":
                entrada.cerrar()
            elif r == "ok":
                if entrada.modo == "formato":
                    if entrada.buf.isdigit() and 0 <= int(entrada.buf) < len(botellas):
                        e.cambiar_formato(int(entrada.buf))
                        print("  -> %s" % e.formato)
                    entrada.cerrar()
                else:
                    try:
                        g = float(entrada.buf)
                    except ValueError:
                        g = 0.0
                    if g > 0:
                        e.peso, e.peso_manual = g, True
                        print("  -> peso %.2f g (escrito)" % g)
                        entrada.cerrar()
                    elif not entrada.buf:
                        e.peso_manual = False
                        e._peso_del_catalogo()
                        print("  -> peso del catalogo")
                        entrada.cerrar()
            continue

        if k in (ord("q"), ord("Q"), 27):
            break

        if k in (ord("f"), ord("F")):
            entrada.abrir("formato")

        if k in (ord("t"), ord("T")):
            e.alternar_tapa()
            print("  -> %s" % ("CON TAPA" if e.tapa else "SIN TAPA"))

        if k in (ord("s"), ord("S")):
            e.alternar_limpia()
            print("  -> %s" % ("LIMPIA" if e.limpia else "SUCIA"))
            if not e.limpia:
                print("     (una botella sucia pesa mas: pesala y aprieta P)")

        if k in (ord("+"), ord("="), ord("-"), ord("_")):
            paso = 5 if k in (ord("+"), ord("=")) else -5
            f = ajustes.get("foco")
            f = 0.0 if f is None else float(f)
            f = max(0.0, min(255.0, f + paso))
            cap.set(cv2.CAP_PROP_AUTOFOCUS, 0)
            cap.set(cv2.CAP_PROP_FOCUS, f)
            ajustes["foco"] = f
            mejor_nit = 0.0          # reiniciar la referencia de la barra
            for _ in range(6):
                cap.read()
            print("  foco -> %.0f" % f)

        if k in (ord("p"), ord("P")):
            entrada.abrir("peso")

        if k == ord(" "):
            n = e.nombre()
            if n is None:
                print("  Falta el peso. Aprieta P.")
                continue
            ruta = os.path.join(salida, n)
            cv2.imwrite(ruta, img, [int(cv2.IMWRITE_JPEG_QUALITY), 95])
            e.anotar()
            total += 1
            ultima = (n, time.time())
            registro.append(dict(archivo=n, formato=e.formato, tapa=e.tapa,
                                 limpia=e.limpia, gramos=e.peso,
                                 hora=dt.datetime.now().isoformat(timespec="seconds")))
            print("  [%3d] %s" % (total, n))

    cap.release()
    cv2.destroyAllWindows()

    # ------------------------------------------------ cierre
    meta = dict(sesion=sesion, fotos=total, camara=ajustes,
                escala_usada=cfg.get("cm_por_px"),
                inicio=registro[0]["hora"] if registro else None,
                fin=registro[-1]["hora"] if registro else None,
                fotos_detalle=registro)
    with open(os.path.join(salida, "sesion.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=1)

    print("\n" + "=" * 70)
    print("  %d fotos guardadas en %s" % (total, salida))
    if registro:
        grupos = {}
        for r in registro:
            k = "%s %s %s" % (r["formato"],
                              "con tapa" if r["tapa"] else "sin tapa",
                              "limpia" if r["limpia"] else "SUCIA")
            grupos[k] = grupos.get(k, 0) + 1
        print("\n  Por grupo:")
        for k in sorted(grupos):
            print("     %-44s %3d" % (k, grupos[k]))
    print("=" * 70 + "\n")


if __name__ == "__main__":
    main()
