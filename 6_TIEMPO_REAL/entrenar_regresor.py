# -*- coding: utf-8 -*-
"""
entrenar_regresor.py  -  Fase 2+3: Embeddings YOLO + Regresor de peso
======================================================================
1. Carga cada imagen recortada de 7_DATOS_PESO/recortes/
2. Extrae un vector de features del backbone YOLO (embeddings)
3. Combina embeddings + area + tapa + alto + ancho
4. Entrena Random Forest y GradientBoosting con cross-validation
5. Guarda el mejor modelo en 7_DATOS_PESO/modelo_peso.joblib

Ejecutar desde 6_TIEMPO_REAL/:
  python entrenar_regresor.py
"""
import csv
import json
import os
import sys
import time
import warnings

import cv2
import numpy as np


def barra_progreso(actual, total, inicio, ancho=30):
    """Imprime una barra de progreso con % y tiempo estimado."""
    pct = actual / total
    lleno = int(ancho * pct)
    barra = "#" * lleno + "-" * (ancho - lleno)
    transcurrido = time.time() - inicio
    if actual > 0:
        restante = transcurrido / actual * (total - actual)
        eta = "ETA %ds" % int(restante)
    else:
        eta = ""
    sys.stdout.write("\r  [%s] %3d%% (%d/%d) %s   " %
                     (barra, int(pct * 100), actual, total, eta))
    sys.stdout.flush()
    if actual == total:
        print()  # salto de linea al terminar

AQUI = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.dirname(AQUI)
ESCALA = os.path.join(BASE, "2_CALIBRACION", "escala.json")
MODELO_YOLO = os.path.join(BASE, "5_PROGRAMA", "trabajo", "final", "detector_final.pt")

DATOS = os.path.join(BASE, "7_DATOS_PESO")
CSV_PATH = os.path.join(DATOS, "datos_peso.csv")
RECORTES = os.path.join(DATOS, "recortes")
MODELO_SALIDA = os.path.join(DATOS, "modelo_peso.joblib")
EMBED_CACHE = os.path.join(DATOS, "embeddings.npz")


# ---- Paso 1: Extraer embeddings del backbone YOLO -----------------------

def extraer_embeddings(csv_path, recortes_dir, modelo_path):
    """Para cada imagen recortada, pasa por el backbone YOLO y extrae
    un vector de features (global average pooling del ultimo layer
    del backbone).  Retorna X_embed, y, metadata."""

    import torch
    from ultralytics import YOLO

    print("Cargando modelo YOLO: %s" % modelo_path)
    model = YOLO(modelo_path)
    torch_model = model.model  # modelo PyTorch interno

    # --- Buscar la capa SPPF o C2f mas profunda del backbone ---
    # En YOLO11n el backbone termina tipicamente en la capa 9 (SPPF)
    backbone_layer = None
    backbone_idx = None
    for i, m in enumerate(torch_model.model):
        nombre = m.__class__.__name__
        if nombre in ("SPPF", "SPP", "C2PSA"):
            backbone_layer = m
            backbone_idx = i

    if backbone_layer is None:
        # Fallback: usar la capa 9 (comun en YOLO nano)
        backbone_idx = min(9, len(torch_model.model) - 1)
        backbone_layer = torch_model.model[backbone_idx]

    print("Usando capa %d (%s) para embeddings" %
          (backbone_idx, backbone_layer.__class__.__name__))

    # Registrar hook para capturar la salida
    features_capturadas = []

    def hook_fn(module, inp, out):
        features_capturadas.append(out.detach())

    handle = backbone_layer.register_forward_hook(hook_fn)

    # --- Leer CSV ---
    with open(csv_path) as f:
        filas = list(csv.DictReader(f))
    total = len(filas)
    print("Muestras a procesar: %d" % total)
    print()
    print("Extrayendo embeddings...")

    embeddings = []
    pesos = []
    extras = []  # area, tapa, alto, ancho
    nombres = []
    t0 = time.time()

    for i, fila in enumerate(filas):
        img_path = os.path.join(recortes_dir, fila["imagen"])
        if not os.path.exists(img_path):
            print("\n  ADVERTENCIA: no existe %s, saltando" % fila["imagen"])
            continue

        img = cv2.imread(img_path)
        if img is None:
            print("\n  ADVERTENCIA: no pude leer %s" % fila["imagen"])
            continue

        # Limpiar y correr inferencia
        features_capturadas.clear()
        with torch.no_grad():
            model.predict(img, verbose=False, imgsz=480)

        if not features_capturadas:
            print("\n  ADVERTENCIA: sin features para %s" % fila["imagen"])
            continue

        # Global Average Pooling -> vector 1D
        feat = features_capturadas[0]  # (1, C, H, W)
        vec = torch.nn.functional.adaptive_avg_pool2d(feat, 1)
        vec = vec.squeeze().cpu().numpy()  # (C,)

        embeddings.append(vec)
        pesos.append(float(fila["peso_real_g"]))

        tapa_val = 1.0 if fila["tapa"] == "con" else 0.0
        area = float(fila["area_cm2"]) if fila["area_cm2"] else 0.0
        alto = float(fila["alto_cm"]) if fila["alto_cm"] else 0.0
        ancho = float(fila["ancho_cm"]) if fila["ancho_cm"] else 0.0
        extras.append([area, tapa_val, alto, ancho])
        nombres.append(fila["imagen"])

        barra_progreso(i + 1, total, t0)

    elapsed = time.time() - t0
    print("  Completado en %.1f segundos (%.2fs por imagen)" %
          (elapsed, elapsed / max(len(embeddings), 1)))

    handle.remove()

    X_embed = np.array(embeddings)
    X_extra = np.array(extras)
    y = np.array(pesos)

    print()
    print("Embeddings: %d muestras x %d features del backbone" %
          X_embed.shape)
    print("Extras: area, tapa, alto, ancho (%d features)" % X_extra.shape[1])

    return X_embed, X_extra, y, nombres


# ---- Paso 2: Entrenar regresor ------------------------------------------

def entrenar(X_embed, X_extra, y):
    """Entrena Random Forest y GradientBoosting con cross-validation.
    Compara: solo embeddings vs embeddings + extras.
    Retorna el mejor modelo y su configuracion."""

    from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor
    from sklearn.model_selection import cross_val_score, KFold
    from sklearn.preprocessing import StandardScaler
    from sklearn.decomposition import PCA
    from sklearn.pipeline import Pipeline

    print()
    print("=" * 60)
    print("  ENTRENAMIENTO DEL REGRESOR DE PESO")
    print("=" * 60)
    print()
    print("Muestras: %d" % len(y))
    print("Features embedding originales: %d" % X_embed.shape[1])
    print("Features extra: %d (area, tapa, alto, ancho)" % X_extra.shape[1])

    # --- PCA para reducir embeddings de 256 a pocas componentes ---
    # Probamos varios niveles de compresion
    pca_dims = [5, 10, 15, 20]

    # Usar 5-Fold CV (LOO con R2 da nan en folds de 1 muestra)
    cv = KFold(n_splits=5, shuffle=True, random_state=42)
    cv_name = "5-Fold (shuffle)"
    print("Cross-validation: %s" % cv_name)
    print()

    resultados = []
    configs = []

    # --- Baseline: solo extras (area+tapa+alto+ancho) sin embeddings ---
    configs.append(
        ("RF solo extras", X_extra,
         Pipeline([("scaler", StandardScaler()),
                   ("rf", RandomForestRegressor(
                       n_estimators=200, min_samples_leaf=2,
                       random_state=42))]))
    )

    # --- Con PCA a distintas dimensiones ---
    for n_comp in pca_dims:
        # Reducir embeddings
        pca = PCA(n_components=n_comp, random_state=42)
        X_pca = pca.fit_transform(X_embed)
        varianza = pca.explained_variance_ratio_.sum() * 100
        X_pca_extras = np.hstack([X_pca, X_extra])

        print("  PCA %d componentes -> %.1f%% varianza explicada" %
              (n_comp, varianza))

        configs.append(
            ("RF PCA%d+extras" % n_comp, X_pca_extras,
             Pipeline([("scaler", StandardScaler()),
                       ("rf", RandomForestRegressor(
                           n_estimators=200, min_samples_leaf=2,
                           random_state=42))]))
        )
        configs.append(
            ("GB PCA%d+extras" % n_comp, X_pca_extras,
             Pipeline([("scaler", StandardScaler()),
                       ("gb", GradientBoostingRegressor(
                           n_estimators=200, max_depth=3,
                           learning_rate=0.05, min_samples_leaf=2,
                           random_state=42))]))
        )

    # --- Sin PCA (256 raw) como referencia ---
    X_completo_raw = np.hstack([X_embed, X_extra])
    configs.append(
        ("RF 256raw+extras", X_completo_raw,
         Pipeline([("scaler", StandardScaler()),
                   ("rf", RandomForestRegressor(
                       n_estimators=200, min_samples_leaf=2,
                       random_state=42))]))
    )

    print()

    mejor_nombre = None
    mejor_mae = 999
    mejor_r2 = 0
    mejor_modelo = None
    mejor_X = None
    total_configs = len(configs)

    for ci, (nombre, X, modelo) in enumerate(configs):
        print("  [%d/%d] Evaluando %s..." % (ci + 1, total_configs, nombre))
        t0 = time.time()

        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            mae_scores = cross_val_score(modelo, X, y,
                                          cv=cv, scoring="neg_mean_absolute_error")
            r2_scores = cross_val_score(modelo, X, y, cv=cv, scoring="r2")
        mae = -mae_scores.mean()
        std = mae_scores.std()
        r2 = r2_scores.mean()

        elapsed = time.time() - t0
        print("         MAE = %.2fg  (std %.2f)  R2 = %.3f  [%.1fs]" %
              (mae, std, r2, elapsed))
        resultados.append((nombre, mae, r2))

        if mae < mejor_mae:
            mejor_mae = mae
            mejor_r2 = r2
            mejor_nombre = nombre
            mejor_modelo = modelo
            mejor_X = X

    print()
    print(">>> Mejor: %s (MAE = %.2fg, R2 = %.3f)" %
          (mejor_nombre, mejor_mae, mejor_r2))
    print()

    # Entrenar el mejor con TODOS los datos
    print("Entrenando modelo final con todas las muestras...")
    mejor_modelo.fit(mejor_X, y)

    # Comparar con la regresion lineal anterior
    print()
    print("-" * 60)
    print("Comparacion con regresion lineal anterior:")
    print("  Lineal:         MAE ~ 6g,     R2 = 0.68")
    print("  Nuevo (mejor):  MAE = %.2fg,  R2 = %.3f" %
          (mejor_mae, mejor_r2))
    if mejor_mae < 6.0:
        print("  >>> MEJORA de %.1fg en MAE" % (6.0 - mejor_mae))
    else:
        print("  >>> Sin mejora sobre lineal (diferencia: +%.1fg)" %
              (mejor_mae - 6.0))
    print("-" * 60)

    usa_extras = "extras" in mejor_nombre

    # Detectar cuantos componentes PCA uso el mejor
    import re
    m = re.search(r"PCA(\d+)", mejor_nombre)
    n_pca = int(m.group(1)) if m else 0

    return mejor_modelo, mejor_nombre, usa_extras, n_pca, resultados


# ---- Main ----------------------------------------------------------------

def main():
    if not os.path.exists(CSV_PATH):
        print("No encuentro %s" % CSV_PATH)
        print("Ejecuta primero captura_peso.py para recolectar datos.")
        return

    if not os.path.exists(MODELO_YOLO):
        print("No encuentro el modelo YOLO: %s" % MODELO_YOLO)
        return

    # --- Extraer embeddings (o cargar cache) ---
    if os.path.exists(EMBED_CACHE):
        print("Cargando embeddings desde cache: %s" % EMBED_CACHE)
        data = np.load(EMBED_CACHE, allow_pickle=True)
        X_embed = data["X_embed"]
        X_extra = data["X_extra"]
        y = data["y"]
        nombres = data["nombres"]
        print("  %d muestras x %d features cargadas" %
              (X_embed.shape[0], X_embed.shape[1]))
    else:
        X_embed, X_extra, y, nombres = extraer_embeddings(
            CSV_PATH, RECORTES, MODELO_YOLO)

        # Guardar cache para no re-extraer cada vez
        print("Guardando cache de embeddings: %s" % EMBED_CACHE)
        np.savez(EMBED_CACHE, X_embed=X_embed, X_extra=X_extra,
                 y=y, nombres=nombres)

    # --- Entrenar ---
    modelo, nombre, usa_extras, n_pca, resultados = entrenar(
        X_embed, X_extra, y)

    # --- Guardar PCA entrenado si se uso ---
    pca_fitted = None
    if n_pca > 0:
        from sklearn.decomposition import PCA
        pca_fitted = PCA(n_components=n_pca, random_state=42)
        pca_fitted.fit(X_embed)
        print("PCA guardado: %d -> %d componentes" %
              (X_embed.shape[1], n_pca))

    # --- Guardar ---
    import joblib
    info = {
        "modelo": modelo,
        "nombre": nombre,
        "usa_extras": usa_extras,
        "embed_dim": X_embed.shape[1],
        "n_pca": n_pca,
        "pca": pca_fitted,
        "resultados_cv": resultados,
    }
    joblib.dump(info, MODELO_SALIDA)
    print()
    print("Modelo guardado en: %s" % MODELO_SALIDA)
    print()
    print("Siguiente paso: integrar en deteccion.py (Fase 4)")


if __name__ == "__main__":
    main()
