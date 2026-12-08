# -*- coding: utf-8 -*-
"""
PREPARAR EL LOTE PARA ROBOFLOW   -   ReFacil A05
================================================

Elige un subconjunto de las fotos capturadas, bien repartido, y lo deja
listo para subir a Roboflow.

POR QUE NO SE ETIQUETAN TODAS
-----------------------------
Dibujar 370 cajas a mano son horas. No hace falta: se etiquetan unas 150
bien repartidas, se entrena con ellas un detector puente, y ese detector
dibuja las cajas de las demas. La vez anterior ese truco propago 150 cajas
a 621 fotos sin fallar ninguna.

POR QUE NO SE PUEDEN SACAR SOLAS
--------------------------------
Se probo. El PET es transparente: donde no hay etiqueta, la botella se ve
casi igual que la pala de atras. Ni restando el fondo ni midiendo la
textura se separa bien. Por eso las primeras 150 van a mano.

COMO ELIGE
----------
Agrupa por (formato, tapa, limpia) y toma N de cada grupo, repartidas a lo
largo del grupo en vez de seguidas, para que no salgan todas de la misma
posicion de la botella.

USO
---
    python preparar_roboflow.py                  3 por grupo
    python preparar_roboflow.py --por-grupo 2    2 por grupo
    python preparar_roboflow.py --sesion <ruta>  otra carpeta de fotos
"""

import argparse
import collections
import glob
import os
import re
import shutil
import sys
import zipfile

CARPETA = os.path.dirname(os.path.abspath(__file__))
CAPTURA = os.path.join(os.path.dirname(CARPETA), "3_CAPTURA")

PAT = re.compile(r"botella_([a-z0-9]+)_(\d+)_([\d.]+)_(\d)_(\d)_(\d+)\.jpg$", re.I)


def datos(nombre):
    m = PAT.search(nombre)
    if not m:
        return None
    return dict(formato="%s_%s" % (m.group(1).lower(), m.group(2)),
                gramos=float(m.group(3)), limpia=int(m.group(4)),
                tapa=int(m.group(5)), num=int(m.group(6)))


def ultima_sesion():
    ses = sorted(glob.glob(os.path.join(CAPTURA, "sesion_*")))
    return ses[-1] if ses else None


def repartidas(lista, n):
    """n elementos repartidos a lo largo de la lista, no los n primeros."""
    if n >= len(lista):
        return list(lista)
    paso = (len(lista) - 1) / float(n - 1) if n > 1 else 0
    return [lista[int(round(i * paso))] for i in range(n)]


def main():
    ap = argparse.ArgumentParser(description="Preparar lote para Roboflow")
    ap.add_argument("--por-grupo", type=int, default=3,
                    help="cuantas fotos tomar de cada grupo (por defecto 3)")
    ap.add_argument("--sesion", default=None,
                    help="carpeta de fotos; por defecto la ultima sesion")
    a = ap.parse_args()

    ses = a.sesion or ultima_sesion()
    if not ses or not os.path.isdir(ses):
        print("No encuentro ninguna carpeta sesion_* en %s" % CAPTURA)
        return
    print("\n" + "=" * 66)
    print("  PREPARAR LOTE PARA ROBOFLOW")
    print("=" * 66)
    print("\n  Fotos de: %s" % ses)

    fotos = sorted(glob.glob(os.path.join(ses, "*.jpg")))
    g = collections.defaultdict(list)
    sin_leer = 0
    for f in fotos:
        d = datos(os.path.basename(f))
        if d is None:
            sin_leer += 1
            continue
        g[(d["formato"], d["tapa"], d["limpia"])].append(f)

    print("  %d fotos   %d grupos   %d formatos"
          % (len(fotos), len(g), len({k[0] for k in g})))
    if sin_leer:
        print("  (%d archivos con nombre raro, se saltan)" % sin_leer)

    elegidas = []
    for k in sorted(g):
        elegidas += repartidas(sorted(g[k]), a.por_grupo)

    salida = os.path.join(CARPETA, "para_roboflow")
    if os.path.isdir(salida):
        shutil.rmtree(salida)
    os.makedirs(salida)
    for f in elegidas:
        shutil.copy2(f, os.path.join(salida, os.path.basename(f)))

    zp = os.path.join(CARPETA, "para_roboflow.zip")
    with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED) as z:
        for f in elegidas:
            z.write(f, os.path.basename(f))

    # --- resumen por formato ---
    por_fmt = collections.Counter()
    for f in elegidas:
        por_fmt[datos(os.path.basename(f))["formato"]] += 1

    print("\n  Elegidas %d fotos (%d por grupo):\n" % (len(elegidas), a.por_grupo))
    print("  %-24s %s" % ("formato", "fotos"))
    print("  " + "-" * 34)
    for f in sorted(por_fmt):
        print("  %-24s %3d" % (f, por_fmt[f]))

    print("\n" + "=" * 66)
    print("  Carpeta: %s" % salida)
    print("  Zip    : %s" % zp)
    print("""
  QUE HACER AHORA:
     1. Sube para_roboflow.zip a Roboflow
     2. Crea DOS clases de anotacion:  botella_con_tapa   botella_sin_tapa
     3. Dibuja un RECTANGULO que envuelva la botella entera, justo,
        sin aire de sobra y sin cortarle nada
     4. La clase la dice el nombre del archivo: el penultimo numero antes
        del correlativo es 1 con tapa y 0 sin tapa
     5. Exporta en formato YOLOv8 y guarda el zip en esta carpeta
""")
    print("=" * 66 + "\n")


if __name__ == "__main__":
    main()
