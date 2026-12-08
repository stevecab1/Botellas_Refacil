# -*- coding: utf-8 -*-
"""
datos.py  -  herramientas compartidas para leer y escribir los datos

Lo usan todos los demas modulos. Aqui no se entrena nada: solo se leen los
exports de Roboflow, se convierten a un formato comun y se copian archivos.

FORMATO YOLO (el que usa el detector)
-------------------------------------
Por cada foto hay un .txt con una linea por caja:
    <clase> <cx> <cy> <ancho> <alto>
Todo en fracciones de la imagen (0 a 1), no en pixeles. Asi la caja sirve
aunque la foto se achique o se agrande.
"""
import glob
import json
import os
import shutil
import tempfile
import zipfile

import config
import nombres


# ------------------------------------------------------------- utilidades
def limpiar_carpeta(ruta):
    if os.path.isdir(ruta):
        shutil.rmtree(ruta)
    os.makedirs(ruta, exist_ok=True)


def abrir_export(ruta):
    """Acepta un .zip o una carpeta ya descomprimida. Devuelve la carpeta."""
    if os.path.isdir(ruta):
        return ruta
    if not os.path.exists(ruta):
        raise FileNotFoundError("No encuentro: %s" % ruta)
    destino = tempfile.mkdtemp(prefix="refacil_")
    with zipfile.ZipFile(ruta) as z:
        z.extractall(destino)
    return destino


def grupo(info):
    """Grupo = formato + estado de tapa. Las fotos de un grupo son casi gemelas."""
    return "%s|%d" % (info["formato"], info["tapa"])


def escribir_label(ruta_txt, cajas):
    """cajas = lista de (clase, cx, cy, w, h)."""
    with open(ruta_txt, "w") as f:
        for c, cx, cy, w, h in cajas:
            f.write("%d %.6f %.6f %.6f %.6f\n" % (c, cx, cy, w, h))


def leer_label(ruta_txt):
    cajas = []
    if not os.path.exists(ruta_txt):
        return cajas
    for linea in open(ruta_txt).read().split("\n"):
        p = linea.split()
        if len(p) == 5:
            cajas.append((int(p[0]), float(p[1]), float(p[2]), float(p[3]), float(p[4])))
    return cajas


def clase_por_nombre(nombre_clase):
    """Pasa el nombre de clase de Roboflow a nuestro indice (0 con, 1 sin)."""
    n = nombre_clase.strip().lower()
    if n == "botella_con_tapa":
        return 0
    if n == "botella_sin_tapa":
        return 1
    return None          # 'Detector-de-botellas' u otras: se descartan


# ------------------------------------------------------ export YOLOv8
def leer_export_yolo(carpeta):
    """Devuelve lista de (ruta_imagen, base_original, info, cajas)."""
    yaml_path = None
    for p in glob.glob(os.path.join(carpeta, "**", "data.yaml"), recursive=True):
        yaml_path = p
        break
    if yaml_path is None:
        raise FileNotFoundError("El export YOLO no trae data.yaml")

    # leer los nombres de clase del yaml (sin depender de pyyaml)
    nombres_clase = []
    for linea in open(yaml_path, encoding="utf-8"):
        if linea.strip().startswith("names:"):
            dentro = linea.split(":", 1)[1].strip().strip("[]")
            nombres_clase = [x.strip().strip("'\"") for x in dentro.split(",")]
    mapa = {i: clase_por_nombre(n) for i, n in enumerate(nombres_clase)}

    salida = []
    for lab in glob.glob(os.path.join(carpeta, "**", "labels", "*.txt"), recursive=True):
        stem = os.path.splitext(os.path.basename(lab))[0]
        carpeta_img = os.path.join(os.path.dirname(os.path.dirname(lab)), "images")
        img = None
        for ext in (".jpg", ".jpeg", ".png"):
            cand = os.path.join(carpeta_img, stem + ext)
            if os.path.exists(cand):
                img = cand
                break
        info = nombres.parse(stem)
        if img is None or info is None:
            continue
        cajas = []
        for c, cx, cy, w, h in leer_label(lab):
            nc = mapa.get(c)
            if nc is None or w * h < 0.001:     # clase basura o clic accidental
                continue
            cajas.append((nc, cx, cy, w, h))
        if cajas:
            salida.append((img, nombres.base_original(stem), info, cajas))
    return salida


# --------------------------------------------------------- export COCO
def leer_export_coco(carpeta):
    """Igual que leer_export_yolo, pero para un export COCO."""
    salida = []
    for js in glob.glob(os.path.join(carpeta, "**", "_annotations.coco.json"), recursive=True):
        d = json.load(open(js, encoding="utf-8"))
        cats = {c["id"]: clase_por_nombre(c["name"]) for c in d["categories"]}
        por_img = {}
        for a in d["annotations"]:
            por_img.setdefault(a["image_id"], []).append(a)
        for im in d["images"]:
            ruta = os.path.join(os.path.dirname(js), im["file_name"])
            info = nombres.parse(im["file_name"])
            if not os.path.exists(ruta) or info is None:
                continue
            W, H = float(im["width"]), float(im["height"])
            cajas = []
            for a in por_img.get(im["id"], []):
                nc = cats.get(a["category_id"])
                x, y, w, h = a["bbox"]
                if nc is None or (w * h) / (W * H) < 0.001:
                    continue
                cajas.append((nc, (x + w / 2) / W, (y + h / 2) / H, w / W, h / H))
            if cajas:
                salida.append((ruta, nombres.base_original(im["file_name"]), info, cajas))
    return salida


# ----------------------------------------------- escribir un dataset YOLO
def guardar_items(items, carpeta):
    """items = lista de (ruta_imagen, base, info, cajas). Copia y escribe labels."""
    os.makedirs(os.path.join(carpeta, "images"), exist_ok=True)
    os.makedirs(os.path.join(carpeta, "labels"), exist_ok=True)
    for ruta, base, info, cajas in items:
        shutil.copy2(ruta, os.path.join(carpeta, "images", base))
        escribir_label(os.path.join(carpeta, "labels", base[:-4] + ".txt"), cajas)


def leer_carpeta_yolo(carpeta):
    """Lee una carpeta con images/ y labels/ que ya armamos nosotros."""
    items = []
    for img in sorted(glob.glob(os.path.join(carpeta, "images", "*.jpg"))):
        base = os.path.basename(img)
        cajas = leer_label(os.path.join(carpeta, "labels", base[:-4] + ".txt"))
        info = nombres.parse(base)
        if info and cajas:
            items.append((img, base, info, cajas))
    return items


def escribir_yaml(ruta, train, val, test=None):
    lineas = ["train: %s" % train.replace("\\", "/"),
              "val: %s" % val.replace("\\", "/")]
    if test:
        lineas.append("test: %s" % test.replace("\\", "/"))
    lineas.append("nc: %d" % len(config.CLASES))
    lineas.append("names: [%s]" % ", ".join("'%s'" % c for c in config.CLASES))
    open(ruta, "w", encoding="utf-8").write("\n".join(lineas) + "\n")


# ------------------------------------------------ revisar a ojo
COLORES = {0: (60, 200, 60), 1: (40, 140, 255)}    # BGR: verde con tapa, naranjo sin


def dibujar(img, cajas, grosor=6, color=None, texto=True):
    """Dibuja cajas YOLO (normalizadas) sobre una imagen OpenCV."""
    import cv2
    H, W = img.shape[:2]
    for c in cajas:
        k, cx, cy, w, h = c[:5]
        x1, y1 = int((cx - w / 2) * W), int((cy - h / 2) * H)
        x2, y2 = int((cx + w / 2) * W), int((cy + h / 2) * H)
        col = color or COLORES.get(k, (255, 255, 255))
        cv2.rectangle(img, (x1, y1), (x2, y2), col, grosor)
        if texto:
            t = "con" if k == 0 else "sin"
            if len(c) > 5:
                t += " %.2f" % c[5]
            cv2.putText(img, t, (x1 + 8, max(y1 - 12, 40)),
                        cv2.FONT_HERSHEY_SIMPLEX, 1.6, col, 4)
    return img


def hoja_contactos(fichas, ruta_salida, columnas=6, ancho=320):
    """fichas = lista de (imagen_cv2_ya_dibujada, titulo). Guarda un mosaico."""
    import cv2
    import numpy as np
    if not fichas:
        return
    alto = int(ancho * 9 / 16)
    celdas = []
    for img, titulo in fichas:
        p = cv2.resize(img, (ancho, alto))
        barra = np.full((22, ancho, 3), 30, np.uint8)
        cv2.putText(barra, titulo[:44], (4, 15), cv2.FONT_HERSHEY_SIMPLEX,
                    0.42, (255, 255, 255), 1)
        celdas.append(np.vstack([barra, p]))
    while len(celdas) % columnas:
        celdas.append(np.zeros_like(celdas[0]))
    filas = [np.hstack(celdas[i:i + columnas]) for i in range(0, len(celdas), columnas)]
    cv2.imwrite(ruta_salida, np.vstack(filas), [cv2.IMWRITE_JPEG_QUALITY, 85])


def iou(a, b):
    """IoU entre dos cajas (cx, cy, w, h) normalizadas."""
    ax1, ay1, ax2, ay2 = a[0] - a[2] / 2, a[1] - a[3] / 2, a[0] + a[2] / 2, a[1] + a[3] / 2
    bx1, by1, bx2, by2 = b[0] - b[2] / 2, b[1] - b[3] / 2, b[0] + b[2] / 2, b[1] + b[3] / 2
    iw = max(0.0, min(ax2, bx2) - max(ax1, bx1))
    ih = max(0.0, min(ay2, by2) - max(ay1, by1))
    inter = iw * ih
    union = a[2] * a[3] + b[2] * b[3] - inter
    return inter / union if union > 0 else 0.0


def titulo(texto):
    print("\n" + "=" * 66)
    print("  " + texto)
    print("=" * 66)


# ------------------------------------------------ entrenar (puente y final)
def entrenar(yaml, epocas, carpeta, nombre_pt):
    """Entrena YOLO con los ajustes de config y deja el mejor modelo como
    <carpeta>/<nombre_pt>. Devuelve las metricas de validacion."""
    import time
    from ultralytics import YOLO
    t0 = time.time()
    modelo = YOLO(config.MODELO_BASE)            # parte de un modelo ya entrenado (COCO)
    modelo.train(
        data=yaml, epochs=epocas, patience=config.PACIENCIA,
        imgsz=config.IMGSZ, batch=config.BATCH, device=config.DEVICE,
        workers=config.WORKERS, cache=config.CACHE, seed=config.SEMILLA,
        project=carpeta, name="entrenamiento", exist_ok=True,
        plots=True, verbose=False, **config.AUG)
    mejor = os.path.join(carpeta, "entrenamiento", "weights", "best.pt")
    destino = os.path.join(carpeta, nombre_pt)
    shutil.copy2(mejor, destino)
    try:                                         # grafico limpio en espanol
        import graficos
        graficos.graficos_entrenamiento(os.path.join(carpeta, "entrenamiento"),
                                        os.path.basename(nombre_pt)[:-3])
    except Exception as e:
        print("  (no se pudo dibujar el grafico en espanol: %s)" % e)
    m = YOLO(destino).val(data=yaml, imgsz=config.IMGSZ, device=config.DEVICE,
                          batch=config.BATCH, workers=config.WORKERS, plots=False,
                          verbose=False, project=carpeta, name="val", exist_ok=True)
    return dict(mAP50=float(m.box.map50), mAP50_95=float(m.box.map),
                precision=float(m.box.mp), recall=float(m.box.mr),
                minutos=round((time.time() - t0) / 60, 1), modelo=destino)
