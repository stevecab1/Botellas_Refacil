# -*- coding: utf-8 -*-
"""
graficos.py  -  dibuja los graficos de interes del entrenamiento

YOLO ya deja sus propios graficos en la carpeta entrenamiento\\ (results.png,
confusion_matrix.png, etc.), pero vienen en ingles y apretados. Esto arma una
version limpia, en espanol, a partir de results.csv:

  - PERDIDA por epoca: entrenamiento vs validacion. Si la de entrenamiento
    baja pero la de validacion se queda o sube, el modelo se esta aprendiendo
    de memoria las fotos (sobreajuste).
  - METRICAS por epoca: mAP50, mAP50-95, precision y recall.

La linea punteada vertical marca la MEJOR epoca (la que se guardo como modelo).
"""
import csv
import os


def _leer_csv(ruta):
    filas = list(csv.DictReader(open(ruta)))
    col = {c.strip(): c for c in filas[0].keys()}     # nombres sin espacios
    def serie(nombre):
        return [float(f[col[nombre]]) for f in filas]
    return serie


def graficos_entrenamiento(carpeta_entrenamiento, titulo=""):
    """carpeta_entrenamiento = la que tiene results.csv. Deja el png al lado."""
    csvp = os.path.join(carpeta_entrenamiento, "results.csv")
    if not os.path.exists(csvp):
        return None
    import matplotlib
    matplotlib.use("Agg")                              # sin ventana, solo guarda
    import matplotlib.pyplot as plt

    s = _leer_csv(csvp)
    ep = s("epoch")
    # perdida total = suma de las tres (caja + clase + ajuste fino)
    tr = [a + b + c for a, b, c in zip(s("train/box_loss"),
                                       s("train/cls_loss"), s("train/dfl_loss"))]
    va = [a + b + c for a, b, c in zip(s("val/box_loss"),
                                       s("val/cls_loss"), s("val/dfl_loss"))]
    mAP = s("metrics/mAP50(B)")
    mejor = ep[mAP.index(max(mAP))]                    # epoca con mejor mAP50

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5))
    fig.suptitle("Entrenamiento del detector" + (" - " + titulo if titulo else ""),
                 fontsize=14, fontweight="bold")

    # --- panel 1: perdida ---
    ax1.plot(ep, tr, color="#2563eb", lw=2, label="entrenamiento")
    ax1.plot(ep, va, color="#dc2626", lw=2, label="validacion")
    ax1.axvline(mejor, color="#16a34a", ls="--", lw=1.5, label="mejor epoca (%d)" % mejor)
    ax1.set_title("Perdida por epoca\n(mas bajo = mejor)")
    ax1.set_xlabel("epoca")
    ax1.set_ylabel("perdida")
    ax1.legend()
    ax1.grid(alpha=0.3)

    # --- panel 2: metricas ---
    ax2.plot(ep, s("metrics/mAP50(B)"), color="#16a34a", lw=2, label="mAP50")
    ax2.plot(ep, s("metrics/mAP50-95(B)"), color="#0891b2", lw=2, label="mAP50-95")
    ax2.plot(ep, s("metrics/precision(B)"), color="#9333ea", lw=1.5, ls="--", label="precision")
    ax2.plot(ep, s("metrics/recall(B)"), color="#ea580c", lw=1.5, ls="--", label="recall")
    ax2.axvline(mejor, color="#16a34a", ls="--", lw=1)
    ax2.set_title("Metricas por epoca\n(mas alto = mejor)")
    ax2.set_xlabel("epoca")
    ax2.set_ylim(0, 1)
    ax2.legend()
    ax2.grid(alpha=0.3)

    plt.tight_layout()
    salida = os.path.join(carpeta_entrenamiento, "graficos_es.png")
    plt.savefig(salida, dpi=110)
    plt.close()
    return salida
