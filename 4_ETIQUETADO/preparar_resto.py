# -*- coding: utf-8 -*-
"""
PREPARAR EL RESTO PARA LABEL ASSIST   -   ReFacil A05
=====================================================

Arma un zip con las fotos que TODAVIA NO subiste a Roboflow, para que Label
Assist les dibuje las cajas solo.

Como sabe cuales faltan:
   todas las fotos de la sesion   MENOS   las que ya estan en para_roboflow\\
   = las que faltan por etiquetar.

Deja:  resto_para_label_assist.zip   en esta carpeta.
"""

import collections
import glob
import os
import re
import zipfile

CARPETA = os.path.dirname(os.path.abspath(__file__))
CAPTURA = os.path.join(os.path.dirname(CARPETA), "3_CAPTURA")
YA_SUBIDAS = os.path.join(CARPETA, "para_roboflow")

PAT = re.compile(r"botella_[a-z0-9]+_\d+_[\d.]+_\d_\d_\d+\.jpg$", re.I)


def ultima_sesion():
    ses = sorted(glob.glob(os.path.join(CAPTURA, "sesion_*")))
    return ses[-1] if ses else None


def main():
    ses = ultima_sesion()
    if not ses:
        print("No encuentro ninguna carpeta sesion_* en", CAPTURA)
        return

    todas = {os.path.basename(f) for f in glob.glob(os.path.join(ses, "*.jpg"))
             if PAT.search(os.path.basename(f))}
    ya = {os.path.basename(f) for f in glob.glob(os.path.join(YA_SUBIDAS, "*.jpg"))}

    faltan = sorted(todas - ya)

    print("=" * 62)
    print("  PREPARAR EL RESTO PARA LABEL ASSIST")
    print("=" * 62)
    print("  Fotos de la sesion : %d" % len(todas))
    print("  Ya subidas         : %d" % len(ya))
    print("  Faltan por subir   : %d" % len(faltan))

    if not faltan:
        print("\n  No falta ninguna: ya estan todas subidas.")
        return

    zp = os.path.join(CARPETA, "resto_para_label_assist.zip")
    with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED) as z:
        for n in faltan:
            z.write(os.path.join(ses, n), n)

    por_fmt = collections.Counter()
    for n in faltan:
        m = re.match(r"botella_([a-z0-9]+)_(\d+)_", n)
        por_fmt["%s_%s" % (m.group(1), m.group(2))] += 1
    print("\n  Por formato:")
    for f in sorted(por_fmt):
        print("     %-24s %3d" % (f, por_fmt[f]))

    print("\n  Zip: %s" % zp)
    print("  Subelo a Roboflow para pasarle Label Assist.")
    print("=" * 62)


if __name__ == "__main__":
    main()
