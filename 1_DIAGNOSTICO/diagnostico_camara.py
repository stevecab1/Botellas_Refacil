# -*- coding: utf-8 -*-
"""
DIAGNOSTICO DE CAMARA   -   ReFacil A05
=======================================

Le pregunta a la camara que puede hacer DE VERDAD, en vez de creerle a la
ficha del vendedor. Las webcams baratas aceptan casi cualquier orden y
despues entregan otra cosa, asi que todo lo que se afirma aqui se COMPRUEBA
leyendo un cuadro de verdad.

Averigua cinco cosas:

  1. QUE RESOLUCIONES acepta. Se pide una y se mira que tamano tiene el
     cuadro que llega. Si no coincide, la camara la sustituyo por otra.

  2. CUANTO SE VE en cada una. Esto es lo mas importante para nosotros.
     Muchas webcams RECORTAN el centro del sensor en las resoluciones bajas,
     asi que a 640x480 entra MENOS escena que a 1920x1080. No es que se vea
     con menos detalle: es que se ve un pedazo. Por eso la botella no cabia.
     El script guarda una foto de muestra por cada resolucion para que se
     comparen a ojo.

  3. CUANTOS FPS da realmente. El numero del vendedor casi nunca es el real,
     sobre todo si la camara entrega video sin comprimir.

  4. SI DEJA FIJAR EL FOCO Y LA EXPOSICION. Esto decide si el proyecto puede
     medir en centimetros con confianza:
       - si el foco se mueve solo, el aumento cambia y la escala baila;
       - si la exposicion se mueve sola, el amarillo de la pala cambia de
         brillo y el programa deja de encontrarla.

  5. QUE BACKEND conviene en Windows (DirectShow o Media Foundation). No dan
     los mismos controles, y uno de los dos suele dejar fijar mas cosas.

Uso:
    python diagnostico_camara.py                 busca la camara sola
    python diagnostico_camara.py --camara 1      usa la camara 1
    python diagnostico_camara.py --rapido        salta la prueba de FPS

Mientras corre, deja la PALA con una BOTELLA encima delante de la camara,
quieta. Asi las fotos de muestra sirven para comparar cuanto entra en cada
resolucion.
"""

import argparse
import json
import os
import platform
import sys
import time

# Callar los avisos internos de OpenCV. El backend Media Foundation de
# Windows escupe decenas de WARN con algunas webcams y tapan lo que importa.
os.environ.setdefault("OPENCV_LOG_LEVEL", "SILENT")
os.environ.setdefault("OPENCV_VIDEOIO_PRIORITY_MSMF", "0")

try:
    import cv2
except ImportError:
    print("Falta OpenCV. Instalalo con:  pip install opencv-python")
    sys.exit(1)

import numpy as np

CARPETA = os.path.dirname(os.path.abspath(__file__))
MUESTRAS = os.path.join(CARPETA, "muestras")
INFORME = os.path.join(CARPETA, "informe_camara.json")

ES_WINDOWS = platform.system() == "Windows"

# Resoluciones a probar, de menor a mayor. Mezcla 4:3 y 16:9 a proposito:
# si la camara recorta el sensor, se nota al comparar las dos formas.
RESOLUCIONES = [
    (320, 240), (640, 360), (640, 480), (800, 600), (1024, 576),
    (1280, 720), (1280, 960), (1600, 896), (1920, 1080), (2048, 1536),
    (2560, 1440), (3264, 2448), (3840, 2160),
]

# Controles que nos importan. El tercer campo son valores de prueba.
CONTROLES = [
    ("enfoque automatico", "CAP_PROP_AUTOFOCUS", [0, 1]),
    ("foco manual", "CAP_PROP_FOCUS", [0, 100, 255]),
    ("exposicion automatica", "CAP_PROP_AUTO_EXPOSURE", [0.25, 0.75, 1, 3]),
    ("exposicion manual", "CAP_PROP_EXPOSURE", [-7, -5, -3]),
    ("balance de blancos auto", "CAP_PROP_AUTO_WB", [0, 1]),
    ("temperatura de color", "CAP_PROP_WB_TEMPERATURE", [3000, 5000, 6500]),
    ("brillo", "CAP_PROP_BRIGHTNESS", [0, 64, 128]),
    ("contraste", "CAP_PROP_CONTRAST", [0, 32, 64]),
    ("saturacion", "CAP_PROP_SATURATION", [0, 64, 128]),
    ("ganancia", "CAP_PROP_GAIN", [0, 50, 100]),
    ("zoom", "CAP_PROP_ZOOM", [100, 200]),
]


def titulo(t):
    print("\n" + "=" * 68)
    print("  " + t)
    print("=" * 68)


def abrir(idx, backend=None, intentos=5):
    """Abre la camara y devuelve el objeto, o None.

    Insiste varias veces antes de rendirse: las webcams USB suelen tardar un
    momento en empezar a entregar video, y si se da por perdida al primer
    intento desaparecen de la lista. Fue justo lo que paso al principio.
    """
    try:
        cap = cv2.VideoCapture(idx, backend) if backend is not None else cv2.VideoCapture(idx)
    except Exception:
        return None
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
    """Lista los indices de camara que responden."""
    encontradas = []
    print("  Buscando camaras", end="", flush=True)
    for i in range(maximo):
        print(".", end="", flush=True)
        cap = abrir(i, cv2.CAP_DSHOW if ES_WINDOWS else None)
        if cap is not None:
            w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
            encontradas.append((i, w, h))
            cap.release()
    print()
    return encontradas


def elegir_camara(camaras):
    """Muestra cada camara en vivo para que elijas cual es la correcta.

    No hay forma fiable de adivinarla: OpenCV no entrega el nombre del
    dispositivo, y la del portatil puede aparecer con mayor resolucion que la
    USB. Asi que se muestra y se elige a ojo.
    """
    print("\n  Te voy a mostrar cada camara EN VIVO para que elijas.")
    print("  En cada ventana:   S = es esta    N = siguiente    Q = escribir el numero")
    print("  (si la ventana no aparece, buscala en la barra de tareas)")
    print("\n  OJO: no se analiza nada hasta que aprietes S en la correcta.")

    for i, w, h in camaras:
        cap = abrir(i, cv2.CAP_DSHOW if ES_WINDOWS else None)
        if cap is None:
            continue
        ventana = "Camara %d" % i
        cv2.namedWindow(ventana, cv2.WINDOW_NORMAL)
        cv2.resizeWindow(ventana, 900, 650)
        elegida = None
        t0 = time.time()
        while True:
            ok, img = cap.read()
            if ok and img is not None:
                v = img.copy()
                cv2.rectangle(v, (0, 0), (640, 52), (0, 0, 0), -1)
                cv2.putText(v, "Camara %d    S = es esta    N = siguiente" % i,
                            (12, 36), cv2.FONT_HERSHEY_SIMPLEX, 0.8,
                            (0, 255, 255), 2, cv2.LINE_AA)
                cv2.imshow(ventana, v)
            k = cv2.waitKey(30) & 0xFF
            if k in (ord("s"), ord("S")):
                elegida = i
                break
            if k in (ord("n"), ord("N")):
                break
            if k in (ord("q"), ord("Q"), 27):
                elegida = -1
                break
            if time.time() - t0 > 180:       # por si nadie aprieta nada
                break
        cap.release()
        cv2.destroyWindow(ventana)
        cv2.waitKey(1)
        if elegida == -1:
            return None
        if elegida is not None:
            return elegida

    # se acabaron las camaras sin que eligiera ninguna, o apreto Q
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
        cap = abrir(n, cv2.CAP_DSHOW if ES_WINDOWS else None)
        if cap is None:
            print("  La camara %d no responde. Prueba otro numero." % n)
            continue
        cap.release()
        return n


def fourcc_texto(v):
    """Convierte el codigo de formato a letras legibles (MJPG, YUY2...)."""
    try:
        n = int(v)
        if n <= 0:
            return "?"
        s = "".join(chr((n >> (8 * k)) & 0xFF) for k in range(4))
        return s.strip() or "?"
    except Exception:
        return "?"


def pedir_resolucion(cap, w, h):
    """Pide una resolucion y devuelve la que REALMENTE llego, con el cuadro.

    Va envuelto en try porque algunos backends de Windows no fallan limpio:
    revientan dentro de OpenCV al leer un cuadro con un formato que no
    soportan. Si pasa, se devuelve None y se sigue con la siguiente.
    """
    try:
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, w)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, h)
        for _ in range(5):        # los primeros cuadros tras el cambio vienen viejos
            cap.read()
        ok, img = cap.read()
    except Exception:
        return None, None, None
    if not ok or img is None:
        return None, None, None
    return img.shape[1], img.shape[0], img


def medir_fps(cap, n=20):
    """Mide los FPS de verdad cronometrando n cuadros."""
    try:
        cap.read()
        t0 = time.time()
        leidos = 0
        for _ in range(n):
            ok, _ = cap.read()
            if ok:
                leidos += 1
        dt = time.time() - t0
    except Exception:
        return 0.0
    return (leidos / dt) if dt > 0 else 0.0


def guardar_muestra(img, w, h, fps, etiqueta_extra=""):
    """Guarda la foto con su resolucion escrita encima, para comparar a ojo."""
    os.makedirs(MUESTRAS, exist_ok=True)
    v = img.copy()
    texto = "%dx%d" % (w, h)
    if fps:
        texto += "   %.0f fps" % fps
    if etiqueta_extra:
        texto += "   " + etiqueta_extra
    # fondo negro para que el texto se lea sobre cualquier imagen
    escala = max(0.8, w / 1600.0)
    grosor = max(2, int(escala * 2))
    (tw, th), _ = cv2.getTextSize(texto, cv2.FONT_HERSHEY_SIMPLEX, escala, grosor)
    cv2.rectangle(v, (0, 0), (tw + 20, th + 24), (0, 0, 0), -1)
    cv2.putText(v, texto, (10, th + 12), cv2.FONT_HERSHEY_SIMPLEX,
                escala, (0, 255, 255), grosor, cv2.LINE_AA)
    nombre = "%04dx%04d%s.jpg" % (w, h, ("_" + etiqueta_extra) if etiqueta_extra else "")
    ruta = os.path.join(MUESTRAS, nombre)
    cv2.imwrite(ruta, v, [int(cv2.IMWRITE_JPEG_QUALITY), 92])
    return ruta


def probar_control(cap, prop, valores):
    """Prueba si un control se puede fijar a mano.

    No basta con que set() devuelva True: casi siempre lo hace. La prueba de
    verdad es escribir un valor, volver a leerlo, y ver si quedo.
    """
    try:
        inicial = cap.get(prop)
    except Exception:
        return dict(soportado=False, motivo="la camara no reporta este control")
    if inicial == -1:
        return dict(soportado=False, motivo="no disponible (devuelve -1)")

    lecturas = []
    for v in valores:
        try:
            cap.set(prop, v)
            time.sleep(0.12)
            leido = cap.get(prop)
        except Exception:
            leido = None
        lecturas.append(dict(pedido=v, leido=leido))
    try:
        cap.set(prop, inicial)      # dejarlo como estaba
    except Exception:
        pass

    distintos = {round(l["leido"], 3) for l in lecturas if l["leido"] is not None}
    return dict(soportado=len(distintos) > 1, inicial=inicial,
                lecturas=lecturas,
                motivo="" if len(distintos) > 1 else "acepta la orden pero no cambia")


def analizar_backend(idx, backend, nombre_backend, rapido=False, guardar=False):
    """Prueba un backend completo: resoluciones, fps y controles."""
    titulo("BACKEND: %s" % nombre_backend)
    cap = abrir(idx, backend)
    if cap is None:
        print("  No se pudo abrir la camara con este backend.")
        return None

    info = dict(backend=nombre_backend, resoluciones=[], controles={}, formato=None)

    # --- formato de video (MJPG comprime, YUY2 no y limita mucho los fps) ---
    try:
        info["formato"] = fourcc_texto(cap.get(cv2.CAP_PROP_FOURCC))
        print("  Formato de video actual: %s" % info["formato"])
        if info["formato"] != "MJPG":
            cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
            time.sleep(0.2)
            nuevo = fourcc_texto(cap.get(cv2.CAP_PROP_FOURCC))
            if nuevo == "MJPG":
                print("  -> se cambio a MJPG (comprimido, permite mas fps)")
                info["formato"] = "MJPG (forzado)"
            else:
                print("  -> no acepta MJPG, se queda en %s" % nuevo)
    except Exception as e:
        print("  No se pudo consultar el formato de video (%s)" % e)

    # --- resoluciones ---
    print("\n  Probando resoluciones...")
    print("  %-12s %-12s %-9s %s" % ("pedida", "entregada", "fps", "nota"))
    print("  " + "-" * 56)
    vistas = {}
    for pw, ph in RESOLUCIONES:
        rw, rh, img = pedir_resolucion(cap, pw, ph)
        if rw is None:
            print("  %-12s %-12s %-9s %s" % ("%dx%d" % (pw, ph), "-", "-", "no responde"))
            continue
        clave = (rw, rh)
        nota = "" if clave == (pw, ph) else "sustituida"
        fps = 0.0
        if clave not in vistas:
            fps = 0.0 if rapido else medir_fps(cap)
            # La muestra se guarda RECIEN AHORA, no antes: tras leer decenas de
            # cuadros la exposicion automatica ya se asento y la foto sale con
            # el brillo real. Si se guarda apenas cambia la resolucion, sale
            # oscura y la comparacion entre resoluciones enganna.
            try:
                for _ in range(8):
                    cap.read()
                ok2, img2 = cap.read()
                if ok2 and img2 is not None:
                    img = img2
            except Exception:
                pass
            ruta = guardar_muestra(img, rw, rh, fps) if guardar else None
            vistas[clave] = dict(ancho=rw, alto=rh, fps=round(fps, 1),
                                 aspecto=round(rw / float(rh), 3), muestra=ruta)
        else:
            nota = (nota + " repetida").strip()
        print("  %-12s %-12s %-9s %s" % (
            "%dx%d" % (pw, ph), "%dx%d" % (rw, rh),
            ("%.0f" % vistas[clave]["fps"]) if vistas[clave]["fps"] else "-", nota))

    info["resoluciones"] = sorted(vistas.values(), key=lambda d: d["ancho"] * d["alto"])

    # --- controles manuales ---
    print("\n  Probando controles manuales...")
    print("  %-26s %s" % ("control", "resultado"))
    print("  " + "-" * 56)
    for etiqueta, nombre_prop, valores in CONTROLES:
        prop = getattr(cv2, nombre_prop, None)
        if prop is None:
            continue
        r = probar_control(cap, prop, valores)
        info["controles"][etiqueta] = r
        if r["soportado"]:
            estado = "SI se puede fijar"
        else:
            estado = "NO  (%s)" % r.get("motivo", "")
        print("  %-26s %s" % (etiqueta, estado))

    cap.release()
    return info


def recomendar(informes):
    """Saca conclusiones en lenguaje claro."""
    titulo("RESUMEN Y RECOMENDACION")

    # elegir el backend que deja fijar mas controles
    mejor = None
    for inf in informes:
        if inf is None:
            continue
        n = sum(1 for c in inf["controles"].values() if c["soportado"])
        if mejor is None or n > mejor[1]:
            mejor = (inf, n)
    if mejor is None:
        print("  No se pudo analizar ninguna configuracion.")
        return
    inf, n_ctrl = mejor

    print("\n  BACKEND RECOMENDADO: %s" % inf["backend"])
    print("     (es el que deja fijar mas controles a mano: %d de %d)"
          % (n_ctrl, len(inf["controles"])))

    res = inf["resoluciones"]
    if res:
        mayor = res[-1]
        print("\n  RESOLUCION MAXIMA REAL: %dx%d" % (mayor["ancho"], mayor["alto"]))
        if mayor["fps"]:
            print("     a %.0f fps medidos" % mayor["fps"])
        # la mas util suele ser la mayor de 16:9 o la mayor en general
        utiles = [r for r in res if r["ancho"] >= 1280]
        if utiles:
            print("\n  RESOLUCIONES GRANDES DISPONIBLES:")
            for r in utiles:
                print("     %4dx%-5d  aspecto %.2f   %s fps"
                      % (r["ancho"], r["alto"], r["aspecto"],
                         ("%.0f" % r["fps"]) if r["fps"] else "?"))

        # Agrupar por forma de cuadro. Si hay dos formas, casi siempre una de
        # ellas esta RECORTANDO el sensor y se ve menos escena, aunque la foto
        # tenga los mismos pixeles. Es la trampa que hay que detectar.
        formas = {}
        for r in res:
            formas.setdefault(round(r["aspecto"], 2), []).append(r)
        if len(formas) > 1:
            print("\n  OJO: HAY DOS FORMAS DE CUADRO")
            for asp, lista in sorted(formas.items()):
                etiqueta = "16:9 apaisado " if asp > 1.6 else "4:3 mas alto  "
                print("     %s -> %s" % (etiqueta, ", ".join(
                    "%dx%d" % (r["ancho"], r["alto"]) for r in lista)))
            print("\n     Compara las muestras de una forma y de la otra.")
            print("     Es muy probable que una RECORTE la escena: se ve menos,")
            print("     no solo mas chico. Elige la que muestre la PALA ENTERA,")
            print("     aunque de menos fps. Los fps no importan aqui: la")
            print("     botella esta quieta sobre la pala.")

    print("\n  LO QUE DECIDE SI PODEMOS MEDIR BIEN:")
    for clave, texto_si, texto_no in [
        ("enfoque automatico",
         "se puede APAGAR el autofoco -> la escala se mantiene estable",
         "NO se puede apagar el autofoco -> la escala va a variar sola"),
        ("foco manual",
         "se puede FIJAR el foco a un valor -> perfecto para medir",
         "no se puede fijar el foco a mano"),
        ("exposicion automatica",
         "se puede APAGAR la exposicion automatica -> el amarillo de la pala no cambia",
         "NO se puede apagar la exposicion automatica -> ojo, la pala puede dejar de detectarse"),
        ("balance de blancos auto",
         "se puede APAGAR el balance de blancos -> el color se mantiene",
         "no se puede apagar el balance de blancos"),
    ]:
        c = inf["controles"].get(clave)
        if c is None:
            continue
        print("     %s %s" % ("[OK] " if c["soportado"] else "[!!] ",
                              texto_si if c["soportado"] else texto_no))

    print("\n  SIGUIENTE PASO:")
    print("     Abre la carpeta 'muestras' y compara las fotos.")
    print("     Busca la resolucion mas CHICA en la que todavia se vea la PALA")
    print("     ENTERA con aire a los lados. Esa es la que conviene usar para")
    print("     capturar: da el campo de vision completo sin gastar de mas.")
    print("     Si en las chicas se ve menos escena que en las grandes, se")
    print("     confirma que la camara recorta el sensor.")


def main():
    ap = argparse.ArgumentParser(description="Diagnostico de camara - ReFacil A05")
    ap.add_argument("--camara", type=int, default=None, help="indice de la camara")
    ap.add_argument("--rapido", action="store_true", help="salta la medicion de fps")
    ap.add_argument("--msmf", action="store_true",
                    help="probar tambien Media Foundation (puede reventar con algunas camaras)")
    a = ap.parse_args()

    titulo("DIAGNOSTICO DE CAMARA - ReFacil A05")
    print("  OpenCV %s   |   %s" % (cv2.__version__, platform.system()))

    # --- que camaras hay ---
    titulo("CAMARAS DETECTADAS")
    camaras = buscar_camaras()
    if not camaras:
        print("  No encontre ninguna camara. Revisa que este conectada y que")
        print("  ningun otro programa (Teams, Zoom, el navegador) la este usando.")
        return
    for i, w, h in camaras:
        print("  camara %d   -> arranca en %dx%d" % (i, w, h))

    # SIEMPRE se pregunta, aunque haya encontrado una sola: si la USB no
    # aparecio en la busqueda, desde aqui se puede escribir su numero igual.
    idx = a.camara
    if idx is None:
        idx = elegir_camara(camaras)
        if idx is None:
            print("\n  Cancelado. Si ya sabes cual es, corre:")
            print("     DIAGNOSTICO.bat --camara N")
            return
    print("\n  >>> Usando la camara %d <<<" % idx)

    # --- ahora si, a colocar la pala ---
    titulo("PREPARA LA ESCENA")
    print("  Deja la PALA con una BOTELLA encima delante de la camara, quieta,")
    print("  en la posicion de trabajo.")
    print("\n  Las fotos de muestra sirven para comparar cuanto entra en cada")
    print("  resolucion, asi que no muevas nada mientras corre.")
    try:
        input("\n  Aprieta Enter cuando este listo...")
    except (EOFError, KeyboardInterrupt):
        return

    # --- analizar backends ---
    informes = []

    def guardar_informe():
        """Escribe el JSON con lo que haya hasta ahora.

        Se llama despues de CADA backend, no solo al final: si el siguiente
        revienta, el trabajo ya hecho no se pierde.
        """
        datos = dict(opencv=cv2.__version__, sistema=platform.system(),
                     camara=idx, camaras_detectadas=camaras,
                     informes=[i for i in informes if i])
        try:
            with open(INFORME, "w", encoding="utf-8") as f:
                json.dump(datos, f, ensure_ascii=False, indent=1, default=str)
        except Exception as e:
            print("  No se pudo guardar el informe: %s" % e)

    def correr(backend, nombre, guardar):
        """Analiza un backend sin que un fallo suyo mate todo el diagnostico."""
        try:
            return analizar_backend(idx, backend, nombre, a.rapido, guardar)
        except Exception as e:
            print("\n  [!] El backend %s fallo y se salta: %s" % (nombre, e))
            print("      No es problema de la camara: es un fallo de ese")
            print("      backend de Windows con este modelo. Se sigue igual.")
            return None

    if ES_WINDOWS:
        informes.append(correr(cv2.CAP_DSHOW, "DirectShow", True))
        guardar_informe()                     # por si lo que viene se cae
        if a.msmf:
            informes.append(correr(cv2.CAP_MSMF, "Media Foundation", False))
    else:
        informes.append(correr(None, "por defecto", True))

    recomendar([i for i in informes if i])
    guardar_informe()
    print("\n  Informe guardado en: %s" % INFORME)
    print("  Fotos de muestra en: %s" % MUESTRAS)
    print("\n  Mandame esos dos y te digo con que configuracion conviene trabajar.\n")


if __name__ == "__main__":
    main()
