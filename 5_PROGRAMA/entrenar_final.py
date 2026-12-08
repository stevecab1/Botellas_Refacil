# -*- coding: utf-8 -*-
"""
PASO 5 - entrenar_final.py
==========================
Entrena el DETECTOR FINAL con el reparto por formatos del paso 4.

Mientras entrena, cada epoca se mide contra VALIDACION (formatos que no ve)
y se guarda la mejor version. Si en 30 epocas seguidas no mejora, para solo.
La PRUEBA (test) y el CONTROL no se tocan aqui: se usan en el paso 6.

Uso:
    python entrenar_final.py               (las epocas de config.py)
    python entrenar_final.py --epocas 5    (prueba rapida)
"""
import argparse
import json
import os

import config
import datos


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--epocas", type=int, default=config.EPOCAS_FINAL)
    a = ap.parse_args()

    datos.titulo("PASO 5 - DETECTOR FINAL")
    yaml = os.path.join(config.D_FINAL, "data.yaml")
    if not os.path.exists(yaml):
        print("  Falta %s. Corre split.py" % yaml)
        return
    print("  Modelo base %s   imagen %d px   %d epocas (para solo si no mejora en %d)"
          % (config.MODELO_BASE, config.IMGSZ, a.epocas, config.PACIENCIA))
    print("  En CPU esto tarda horas. Puedes dejarlo corriendo.\n")

    r = datos.entrenar(yaml, a.epocas, config.FINAL, "detector_final.pt")
    r["epocas"] = a.epocas
    json.dump(r, open(os.path.join(config.TRABAJO, "5_final.json"), "w"), indent=2)

    datos.titulo("DETECTOR FINAL LISTO (nota en VALIDACION)")
    print("  mAP50     : %.3f" % r["mAP50"])
    print("  mAP50-95  : %.3f" % r["mAP50_95"])
    print("  Precision : %.3f   (de lo que marco, cuanto era de verdad)" % r["precision"])
    print("  Recall    : %.3f   (de lo que habia, cuanto encontro)" % r["recall"])
    print("  Tiempo    : %.1f min" % r["minutos"])
    print("\n  Graficos del entrenamiento en: trabajo/final/entrenamiento/")
    print("  Siguiente: python validar.py")


if __name__ == "__main__":
    main()
