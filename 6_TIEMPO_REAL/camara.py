# -*- coding: utf-8 -*-
"""
camara.py  -  abre la camara IGUAL que el programa de captura

Usa la misma configuracion que 2_CALIBRACION/escala.json (camara, foco,
resolucion) para que el modelo vea en vivo el mismo tipo de imagen con que
entreno. Si la camara ve distinto (otra exposicion, otro color), detecta
peor.

Es una copia compacta de la logica de 3_CAPTURA/tomar_fotos.py, ya probada:
DirectShow + MJPG, foco clavado, exposicion que se asienta y se fija, y el
balance de blancos con su red de seguridad.
"""
import os
import platform

ES_WINDOWS = platform.system() == "Windows"


def abrir(idx, intentos=5):
    import cv2
    import time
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


def preparar(cap, cam):
    """cam = el dict 'camara' de escala.json. Deja la camara fija."""
    import cv2
    ancho = int(cam.get("ancho", 1920))
    alto = int(cam.get("alto", 1080))
    foco = cam.get("foco")

    cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, ancho)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, alto)

    cap.set(cv2.CAP_PROP_AUTOFOCUS, 0)
    if foco is not None:
        cap.set(cv2.CAP_PROP_FOCUS, float(foco))

    print("  Dejando que la exposicion se asiente...", flush=True)
    for _ in range(60):
        cap.read()

    # --- desactivar TODO lo automatico ---
    cap.set(cv2.CAP_PROP_AUTO_EXPOSURE, 1)      # 1 = manual en DirectShow
    cap.set(cv2.CAP_PROP_BACKLIGHT, 0)           # compensacion de contraluz OFF
    cap.set(cv2.CAP_PROP_GAIN, 0)                # ganancia automatica OFF
    cap.set(cv2.CAP_PROP_AUTO_WB, 0)             # balance de blancos auto OFF

    # --- fijar exposicion ---
    exp = cap.get(cv2.CAP_PROP_EXPOSURE)
    # En DirectShow los valores tipicos van de -13 (muy oscuro) a -1 (muy claro).
    # Si el valor leido es raro o fuera de rango, usar -6 (exposicion intermedia).
    if exp is None or exp == -1 or exp == 0:
        exp = -6
    cap.set(cv2.CAP_PROP_EXPOSURE, exp)
    print("  Exposicion: FIJADA en %d (manual)" % int(exp))

    # --- fijar balance de blancos (frio/blanco) ---
    # temperatura en Kelvin: 4000=frio/azulado, 5000=blanco neutro, 6500=calido/amarillo
    wb_temp = 2000
    cap.set(cv2.CAP_PROP_WB_TEMPERATURE, wb_temp)
    for _ in range(30):
        cap.read()
    print("  Balance de blancos: FIJADO en %dK" % wb_temp)
    print("  Ganancia y contraluz: OFF")
    return cap
