# -*- coding: utf-8 -*-
"""
PASO 4 - split.py
=================
Reparte los datos en ENTRENAMIENTO / VALIDACION / PRUEBA, por FORMATOS
ENTEROS (70 / 15 / 15).

Por que por formatos enteros:
  Las fotos de una misma botella son casi gemelas. Si una cae en train y su
  gemela en prueba, el modelo "se la sabe" y la nota sale inflada (eso paso
  con el 94.8% anterior). Mandando cada formato completo a un solo lado, la
  prueba mide lo que importa en la realidad: botellas que NUNCA vio.

Reglas:
  - train      = fotos a mano + propagadas, de los formatos de train
  - val / test = SOLO fotos a mano (las propagadas no se usan para medir,
                 porque una nota medida contra cajas puestas por otro
                 modelo no vale)
  - control    = las 28 de las 3 botellas nuevas, aparte, solo para probar
  - El reparto se sortea con una semilla fija: siempre sale el mismo.

Deja trabajo/dataset_final/ con train, val, test y data.yaml.
"""
import collections
import json
import os
import random

import config
import datos


def main():
    datos.titulo("PASO 4 - REPARTO POR FORMATOS")
    hand = datos.leer_carpeta_yolo(config.D_HAND)
    prop = datos.leer_carpeta_yolo(config.D_PROP)
    if not hand:
        print("  Falta trabajo/a_mano. Corre preparar.py")
        return
    if not prop:
        print("  (No hay propagadas: se entrena solo con las de a mano)")

    formatos = sorted({it[2]["formato"] for it in hand + prop})
    rnd = random.Random(config.SEMILLA)
    rnd.shuffle(formatos)
    n = len(formatos)
    n_val = max(1, round(n * config.PROP_VAL))
    n_test = max(1, round(n * config.PROP_TEST))
    parte = {}
    for i, f in enumerate(formatos):
        parte[f] = "val" if i < n_val else "test" if i < n_val + n_test else "train"

    sets = collections.defaultdict(list)
    sin_usar = 0
    for it in hand:
        sets[parte[it[2]["formato"]]].append(it)
    for it in prop:
        if parte[it[2]["formato"]] == "train":
            sets["train"].append(it)
        else:
            sin_usar += 1

    datos.limpiar_carpeta(config.D_FINAL)
    for p in ("train", "val", "test"):
        datos.guardar_items(sets[p], os.path.join(config.D_FINAL, p))
    img = lambda p: os.path.join(config.D_FINAL, p, "images")
    datos.escribir_yaml(os.path.join(config.D_FINAL, "data.yaml"),
                        img("train"), img("val"), img("test"))
    # yaml para medir el control con las mismas herramientas
    datos.escribir_yaml(os.path.join(config.D_FINAL, "data_control.yaml"),
                        img("train"), os.path.join(config.D_CONTROL, "images"))

    def cuenta(lista):
        con = sum(1 for it in lista if it[3][0][0] == 0)
        return con, len(lista) - con

    print("\n  %-6s %9s %6s %6s %6s   formatos" % ("parte", "formatos", "fotos", "con", "sin"))
    print("  " + "-" * 64)
    rep = {}
    for p in ("train", "val", "test"):
        fs = sorted(f for f in parte if parte[f] == p)
        con, sin = cuenta(sets[p])
        print("  %-6s %9d %6d %6d %6d" % (p, len(fs), len(sets[p]), con, sin))
        if p != "train":
            print("         " + ", ".join(fs))
        rep[p] = dict(formatos=fs, fotos=len(sets[p]), con_tapa=con, sin_tapa=sin)
    ctrl = datos.leer_carpeta_yolo(config.D_CONTROL)
    con, sin = cuenta(ctrl)
    print("  %-6s %9s %6d %6d %6d   (bilz 250, sanluis 1000, benedictino nueva)"
          % ("control", "3", len(ctrl), con, sin))
    rep["control"] = dict(fotos=len(ctrl), con_tapa=con, sin_tapa=sin)
    rep["propagadas_sin_usar"] = sin_usar
    print("\n  %d propagadas no se usan (son de formatos de val/test)." % sin_usar)

    for p in ("val", "test"):
        if rep[p]["con_tapa"] == 0 or rep[p]["sin_tapa"] == 0:
            print("  OJO: %s no tiene de las dos clases. Cambia SEMILLA en config.py." % p)

    json.dump(rep, open(os.path.join(config.TRABAJO, "4_split.json"), "w"), indent=2)
    print("\n  Siguiente: python entrenar_final.py")


if __name__ == "__main__":
    main()
