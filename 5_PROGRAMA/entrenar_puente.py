# -*- coding: utf-8 -*-
"""
PASO 2 - entrenar_puente.py
===========================
Entrena el DETECTOR PUENTE con las fotos etiquetadas a mano.

Para que sirve: no es el modelo final. Su unico trabajo es dibujar las cajas
de las ~215 fotos que no etiquetaste, para no hacerlo a mano.

Como se separa:
  De cada grupo (formato + tapa) con 3 fotos o mas, UNA va a validacion y el
  resto a entrenamiento. Aqui SI se mezclan formatos entre train y val, a
  proposito: el puente solo tiene que reconocer las mismas botellas que ya
  vio, no botellas nuevas. Por eso su nota sale alta y no hay que creersela
  como nota del proyecto (esa la da el paso 6).

Uso:
    python entrenar_puente.py               (las epocas de config.py)
    python entrenar_puente.py --epocas 5    (prueba rapida, para ver que corre)
"""
import argparse
import collections
import json
import os

import config
import datos


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--epocas", type=int, default=config.EPOCAS_PUENTE)
    a = ap.parse_args()

    datos.titulo("PASO 2 - DETECTOR PUENTE")
    items = datos.leer_carpeta_yolo(config.D_HAND)
    if not items:
        print("  No hay fotos en %s. Corre primero preparar.py" % config.D_HAND)
        return

    grupos = collections.defaultdict(list)
    for it in items:
        grupos[datos.grupo(it[2])].append(it)
    train, val = [], []
    for g in sorted(grupos):
        lista = sorted(grupos[g], key=lambda x: x[2]["num"])
        if len(lista) >= 3:
            medio = len(lista) // 2           # la del medio, no la primera
            val.append(lista[medio])
            train += lista[:medio] + lista[medio + 1:]
        else:
            train += lista

    d = os.path.join(config.PUENTE, "datos")
    datos.limpiar_carpeta(d)
    datos.guardar_items(train, os.path.join(d, "train"))
    datos.guardar_items(val, os.path.join(d, "val"))
    yaml = os.path.join(d, "data.yaml")
    datos.escribir_yaml(yaml, os.path.join(d, "train", "images"),
                        os.path.join(d, "val", "images"))

    print("\n  Entrenamiento: %d fotos   Validacion: %d fotos" % (len(train), len(val)))
    print("  Modelo base  : %s   imagen %d px   %d epocas (para solo si no mejora en %d)"
          % (config.MODELO_BASE, config.IMGSZ, a.epocas, config.PACIENCIA))
    print("  En CPU esto tarda. Puedes dejarlo corriendo.\n")

    r = datos.entrenar(yaml, a.epocas, config.PUENTE, "puente.pt")
    r.update(train=len(train), val=len(val), epocas=a.epocas)
    json.dump(r, open(os.path.join(config.TRABAJO, "2_puente.json"), "w"), indent=2)

    datos.titulo("PUENTE LISTO")
    print("  mAP50     : %.3f   (encontro la botella con la caja bien puesta)" % r["mAP50"])
    print("  mAP50-95  : %.3f   (lo mismo, pero exigiendo cajas mas justas)" % r["mAP50_95"])
    print("  Tiempo    : %.1f min" % r["minutos"])
    print("  Modelo    : %s" % r["modelo"])
    if r["mAP50"] < 0.9:
        print("\n  OJO: un puente bajo 0.9 va a propagar cajas malas. Avisame antes de seguir.")
    print("\n  Siguiente: python propagar.py")


if __name__ == "__main__":
    main()
