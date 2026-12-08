# -*- coding: utf-8 -*-
"""
config.py  -  todo lo ajustable del detector, en un solo lugar

Si quieres cambiar algo (tamano, epocas, proporciones...), se cambia aqui
y no hay que tocar el resto del codigo.
"""
import os

# ------------------------------------------------------------------ rutas
# Todo se calcula desde donde esta este archivo (5_PROGRAMA).
AQUI = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.dirname(AQUI)                       # Camara Nueva 4K

# De donde salen los datos
CAPTURA = os.path.join(BASE, "3_CAPTURA")
# La carpeta con TODAS las fotos del cajon. Si la renombras, cambia aqui
# el nombre entre comillas y listo.
SESION_PRINCIPAL = os.path.join(CAPTURA, "Imagenes Cajon")

# El export de Roboflow con las 171 cajas a mano (formato YOLOv8).
# Pon aqui la ruta a la CARPETA ya descomprimida, o al .zip.
EXPORT_ENTRENAMIENTO = os.path.join(
    BASE, "4_ETIQUETADO", "Modelo Roboflow",
    "Detector de botellas.v1-version_camara_4k.yolov8.zip")

# El export de Roboflow con las 28 de control (formato COCO).
EXPORT_CONTROL = os.path.join(AQUI, "control",
                              "Detector_de_botellas-Botellas_nuevas.coco.zip")

# Donde se va armando todo
TRABAJO = os.path.join(AQUI, "trabajo")
D_HAND = os.path.join(TRABAJO, "a_mano")            # las 171 etiquetadas
D_FALTAN = os.path.join(TRABAJO, "faltan")          # las 215 sin etiqueta
D_PROP = os.path.join(TRABAJO, "propagadas")        # las 215 ya con caja
D_CONTROL = os.path.join(TRABAJO, "control")        # las 28, en formato YOLO
D_FINAL = os.path.join(TRABAJO, "dataset_final")    # train/val/test
PUENTE = os.path.join(TRABAJO, "puente")            # el detector puente
FINAL = os.path.join(TRABAJO, "final")              # el detector final

# ------------------------------------------------------------- las clases
CLASES = ["botella_con_tapa", "botella_sin_tapa"]   # 0 = con tapa, 1 = sin tapa

# ------------------------------------------------------- control: cuales son
# Se reconocen por el formato. La benedictino de control lleva un peso
# distinto al de la del catalogo (36/38.4 en vez de 40.15/42.35).
CONTROL_FORMATOS = {"bilz_250", "sanluis_1000"}
CONTROL_BENEDICTINO_GRAMOS = {36.0, 38.4}           # la benedictino de control

# El control usa SIEMPRE la clase dibujada a mano en Roboflow (no el nombre),
# asi que no hay correcciones de tapa en el codigo: la unica foto con el
# nombre mal puesto (sanluis _025) se renombro en la carpeta.

# --------------------------------------------------------------- el modelo
MODELO_BASE = "yolo11n.pt"      # el nano, liviano para Raspberry
IMGSZ = 480                     # tamano al que mira la red
DEVICE = "cpu"                  # este PC no tiene GPU

# -------------------------------------------------------- el entrenamiento
EPOCAS_PUENTE = 120
EPOCAS_FINAL = 150
PACIENCIA = 30                  # si no mejora en 30 epocas, para solo
BATCH = 8
WORKERS = 2                     # procesos que cargan fotos (Windows: pocos)
CACHE = True                    # guarda las fotos ya achicadas en RAM: mucho mas rapido
CONF_PROPAGAR = 0.25            # confianza minima para aceptar una caja propagada

# Augmentation LIGERA y realista (camara y caja fijas):
#   espejo horizontal, giros chicos, brillo/color suave. Nada de mosaico
#   ni perspectiva, que crearian imagenes imposibles en la caja.
AUG = dict(
    degrees=5, translate=0.08, scale=0.3,
    fliplr=0.5, flipud=0.0,
    hsv_h=0.01, hsv_s=0.4, hsv_v=0.4,
    mosaic=0.0, mixup=0.0, perspective=0.0,
)

# --------------------------------------------------------------- el split
# Por formatos ENTEROS: cada formato va completo a train, val o test.
PROP_TRAIN, PROP_VAL, PROP_TEST = 0.70, 0.15, 0.15
SEMILLA = 42                    # para que el reparto sea siempre el mismo

# Guardia al propagar: si la caja sale muy distinta al resto de su grupo,
# se marca para revisar en vez de aceptarla a ciegas.
TOLERANCIA_TAMANO = 0.20        # +-20% respecto a la mediana del grupo


def es_control(info):
    """True si una foto (ya parseada por nombres.parse) es de control."""
    if info is None:
        return False
    if info["formato"] in CONTROL_FORMATOS:
        return True
    if info["formato"] == "benedictino_1500" and \
            round(info["gramos"], 2) in CONTROL_BENEDICTINO_GRAMOS:
        return True
    return False
