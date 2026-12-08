# -*- coding: utf-8 -*-
"""
nombres.py  -  entender los nombres de archivo de las fotos

Las fotos se llaman:
    botella_<marca>_<ml>_<gramos>_<limpia>_<tapa>_<num>.jpg

Roboflow, al exportar, les cambia el nombre:
  - reemplaza el punto del peso por un guion:  42.45  ->  42-45
  - agrega una cola:  _jpg.rf.<hash>.jpg

Este modulo recupera los datos originales de cualquiera de las dos formas.
"""
import re

# pescamos marca, ml, gramos, limpia, tapa, num  (el peso con punto o guion)
_PAT = re.compile(
    r"botella_([a-z0-9]+)_(\d+)_(\d+(?:[.\-]\d+)?)_(\d)_(\d)_(\d+)", re.I)


def parse(nombre):
    """Devuelve un dict con los datos del nombre, o None si no calza."""
    m = _PAT.search(nombre)
    if not m:
        return None
    marca, ml, gr, limpia, tapa, num = m.groups()
    return dict(
        marca=marca.lower(),
        ml=int(ml),
        formato="%s_%s" % (marca.lower(), ml),
        gramos=float(gr.replace("-", ".")),
        limpia=int(limpia),
        tapa=int(tapa),          # 1 = con tapa, 0 = sin tapa
        num=int(num),
    )


def base_original(nombre):
    """Reconstruye el nombre original de la foto (sin la cola de Roboflow)."""
    d = parse(nombre)
    if not d:
        return None
    g = ("%s" % d["gramos"]).rstrip("0").rstrip(".")
    return "botella_%s_%d_%s_%d_%d_%03d.jpg" % (
        d["marca"], d["ml"], g, d["limpia"], d["tapa"], d["num"])


if __name__ == "__main__":
    for n in ["botella_cocacola_1500_42.45_1_1_006.jpg",
              "botella_sanluis_1000_27-3_1_1_025_jpg.rf.XHYydW21.jpg",
              "botella_7up_1250_39.6_1_0_001.jpg"]:
        print(n, "->", parse(n), "->", base_original(n))
