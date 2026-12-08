# -*- coding: utf-8 -*-
"""
PASO 1 - preparar.py
====================
Ordena los datos. No entrena nada, tarda segundos.

Que hace:
  1. Lee el export de Roboflow con las cajas hechas a mano (las ~171).
     Les devuelve su nombre original (Roboflow cambia el punto del peso por
     guion y le pega un codigo al final) y descarta la clase basura
     'Detector-de-botellas' y los clics accidentales.
  2. Revisa que la clase dibujada calce con el nombre del archivo
     (con tapa / sin tapa). Si alguna no calza, AVISA, no la cambia.
  3. Busca en la sesion las fotos que NO etiquetaste (las ~215). Esas son
     las que el detector puente va a etiquetar despues.
  4. Lee el export de las 28 de control (formato COCO).

Deja todo en  trabajo/a_mano,  trabajo/faltan  y  trabajo/control.
"""
import collections
import glob
import json
import os

import config
import datos
import nombres


def main():
    datos.titulo("PASO 1 - PREPARAR LOS DATOS")

    # --- 1. las etiquetadas a mano ---------------------------------------
    print("\n  Export a mano : %s" % config.EXPORT_ENTRENAMIENTO)
    hand = datos.leer_export_yolo(datos.abrir_export(config.EXPORT_ENTRENAMIENTO))
    unicas = {}
    for it in hand:
        if config.es_control(it[2]):
            continue                    # por si alguna de control se colo
        unicas[it[1]] = it              # si se repite, queda una sola
    hand = sorted(unicas.values(), key=lambda x: x[1])

    # --- 2. clase dibujada vs nombre -------------------------------------
    no_calzan = []
    for ruta, base, info, cajas in hand:
        esperada = 0 if info["tapa"] == 1 else 1
        if any(c[0] != esperada for c in cajas):
            no_calzan.append(base)
    varias = [b for _, b, _, c in hand if len(c) > 1]

    datos.limpiar_carpeta(config.D_HAND)
    datos.guardar_items(hand, config.D_HAND)

    # --- 3. las que faltan ------------------------------------------------
    ya = {b for _, b, _, _ in hand}
    faltan = []
    for f in sorted(glob.glob(os.path.join(config.SESION_PRINCIPAL, "*.jpg"))):
        info = nombres.parse(os.path.basename(f))
        if info is None or config.es_control(info):
            continue
        base = nombres.base_original(os.path.basename(f))
        if base not in ya:
            faltan.append((f, base))
    datos.limpiar_carpeta(config.D_FALTAN)
    os.makedirs(os.path.join(config.D_FALTAN, "images"))
    import shutil
    for f, base in faltan:
        shutil.copy2(f, os.path.join(config.D_FALTAN, "images", base))

    # --- 4. control -------------------------------------------------------
    print("  Export control: %s" % config.EXPORT_CONTROL)
    control = datos.leer_export_coco(datos.abrir_export(config.EXPORT_CONTROL))
    datos.limpiar_carpeta(config.D_CONTROL)
    datos.guardar_items(control, config.D_CONTROL)
    ctrl_no_calzan = [b for _, b, i, c in control
                      if any(k != (0 if i["tapa"] == 1 else 1) for k, *_ in c)]

    # --- resumen ----------------------------------------------------------
    por_fmt = collections.defaultdict(lambda: [0, 0])
    for _, _, info, _ in hand:
        por_fmt[info["formato"]][0] += 1
    for _, base in faltan:
        por_fmt[nombres.parse(base)["formato"]][1] += 1

    print("\n  %-22s %8s %8s" % ("formato", "a mano", "faltan"))
    print("  " + "-" * 40)
    for f in sorted(por_fmt):
        print("  %-22s %8d %8d" % (f, por_fmt[f][0], por_fmt[f][1]))
    print("  " + "-" * 40)
    n_con = sum(1 for *_, c in hand if c[0][0] == 0)
    print("  %-22s %8d %8d" % ("TOTAL", len(hand), len(faltan)))
    print("\n  A mano : %d  (%d con tapa, %d sin tapa)" % (len(hand), n_con, len(hand) - n_con))
    print("  Faltan : %d  (las etiquetara el puente)" % len(faltan))
    print("  Control: %d  (solo para la prueba final)" % len(control))

    if no_calzan:
        print("\n  OJO: %d fotos tienen la caja con una clase distinta a su nombre:" % len(no_calzan))
        for b in no_calzan:
            print("     " + b)
        print("  Revisalas en Roboflow o en el nombre del archivo antes de seguir.")
    if ctrl_no_calzan:
        print("\n  Aviso: en control, %d tienen el nombre distinto a la caja dibujada:" % len(ctrl_no_calzan))
        for b in ctrl_no_calzan:
            print("     " + b)
        print("  En control MANDA LA CAJA de Roboflow. Si es la sanluis _025, ya la")
        print("  conocemos: el export de Roboflow conserva el nombre antiguo.")
    if varias:
        print("\n  Aviso: %d fotos tienen mas de una caja (deberia haber una)." % len(varias))
    if not no_calzan:
        print("\n  Todas las clases calzan con su nombre de archivo.")

    rep = dict(a_mano=len(hand), faltan=len(faltan), control=len(control),
               no_calzan=no_calzan, control_no_calzan=ctrl_no_calzan,
               varias_cajas=varias, por_formato=dict(por_fmt))
    json.dump(rep, open(os.path.join(config.TRABAJO, "1_preparar.json"), "w"), indent=2)
    print("\n  Siguiente: python entrenar_puente.py")


if __name__ == "__main__":
    main()
