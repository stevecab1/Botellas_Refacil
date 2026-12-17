# -*- coding: utf-8 -*-
"""
cargar_catalogo.py
==================
Carga el catalogo de formatos de envase en la base de datos, leyendo el
Excel de mediciones que esta en datos/catalogo/.

Para que sirve el catalogo
--------------------------
La camara mide el alto y el ancho de un envase, pero no su peso. El catalogo
guarda, para cada formato (por ejemplo "PET 1500 ml"), que alto, que ancho y
que peso tiene cuando esta vacio y limpio. Con eso, mas adelante, el sistema
podra:

    1. medir el envase con la camara          -> alto_cm, ancho_cm
    2. buscar el formato que calza            -> catalogo_formatos
    3. comparar el peso real con el esperado  -> limpia o sucia

Hoy el paso 3 todavia no se usa porque falta la balanza, pero el catalogo ya
queda cargado y listo.

Como se usa
-----------
    python cargar_catalogo.py

Es idempotente: se puede ejecutar las veces que haga falta. Si el Excel
cambia, se vuelve a correr y los formatos se actualizan (no se duplican).

Requiere openpyxl:
    pip install openpyxl
"""

import os
import sys
from collections import defaultdict

import db_refacil as db

# --------------------------------------------------------------------------
# CONFIGURACION
# --------------------------------------------------------------------------

AQUI = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.dirname(AQUI)                      # ReFacil_v2/
EXCEL = os.path.join(BASE, "datos", "catalogo", "Datos Botellas.xlsx")

# Nombre de cada hoja del Excel y que tipo de objeto contiene.
HOJAS = {
    "Pesos y Altura": "botella",
    "LATAS": "lata",
}

# Columnas que se leen de cada hoja (por posicion, empezando en 0).
COL_LITROS = 3
COL_GRAMOS = 4
COL_ALTO = 7
COL_ANCHO = 8

# Limites para clasificar el tamano, en mililitros.
LIMITE_CHICA = 600
LIMITE_MEDIANA = 1500

# Prefijo del nombre de formato segun el tipo.
PREFIJO = {"botella": "PET", "lata": "LATA"}


# --------------------------------------------------------------------------
# FUNCIONES
# --------------------------------------------------------------------------

def categoria_por_volumen(ml):
    """Traduce el volumen en ml a chica / mediana / grande."""
    if ml <= LIMITE_CHICA:
        return "chica"
    if ml <= LIMITE_MEDIANA:
        return "mediana"
    return "grande"


def leer_excel(ruta=EXCEL):
    """Lee el Excel y agrupa las mediciones por (tipo_objeto, volumen_ml).

    Devuelve una lista de diccionarios lista para db.cargar_catalogo().
    """
    try:
        import openpyxl
    except ImportError:
        print("Falta la libreria openpyxl. Instalala con:")
        print("    pip install openpyxl")
        sys.exit(1)

    if not os.path.isfile(ruta):
        print("No se encuentra el Excel en:")
        print("   ", ruta)
        sys.exit(1)

    libro = openpyxl.load_workbook(ruta, data_only=True)

    # grupos[(tipo, ml)] = {"pesos": [...], "altos": [...], "anchos": [...]}
    grupos = defaultdict(lambda: {"pesos": [], "altos": [], "anchos": []})

    for nombre_hoja, tipo_objeto in HOJAS.items():
        if nombre_hoja not in libro.sheetnames:
            print("Aviso: la hoja '%s' no esta en el Excel, se omite." % nombre_hoja)
            continue

        hoja = libro[nombre_hoja]
        filas = list(hoja.iter_rows(values_only=True))[1:]   # se salta el titulo

        for fila in filas:
            if not fila or fila[0] is None:
                continue
            litros = fila[COL_LITROS]
            gramos = fila[COL_GRAMOS]
            if litros is None or gramos is None:
                continue

            ml = round(float(litros) * 1000)
            grupo = grupos[(tipo_objeto, ml)]
            grupo["pesos"].append(float(gramos))

            if len(fila) > COL_ALTO and fila[COL_ALTO] is not None:
                grupo["altos"].append(float(fila[COL_ALTO]))
            if len(fila) > COL_ANCHO and fila[COL_ANCHO] is not None:
                grupo["anchos"].append(float(fila[COL_ANCHO]))

    formatos = []
    for (tipo_objeto, ml), datos in sorted(grupos.items()):
        pesos = datos["pesos"]
        altos = datos["altos"]
        anchos = datos["anchos"]

        formatos.append({
            "nombre_formato":   "%s %d ml" % (PREFIJO[tipo_objeto], ml),
            "tipo_objeto":      tipo_objeto,
            "categoria_tamano": categoria_por_volumen(ml),
            "volumen_ml":       ml,
            "peso_vacio_g":     round(sum(pesos) / len(pesos), 2),
            "peso_min_g":       round(min(pesos), 2),
            "peso_max_g":       round(max(pesos), 2),
            "alto_cm_min":      round(min(altos), 1) if altos else None,
            "alto_cm_max":      round(max(altos), 1) if altos else None,
            "ancho_cm_min":     round(min(anchos), 1) if anchos else None,
            "ancho_cm_max":     round(max(anchos), 1) if anchos else None,
            "n_muestras":       len(pesos),
        })

    return formatos


def main():
    print("Leyendo:", EXCEL)
    formatos = leer_excel()
    print("Formatos encontrados:", len(formatos))
    print()

    con = db.inicializar(os.path.join(AQUI, db.RUTA_BD), registrar_arranque=False)
    cargados = db.cargar_catalogo(con, formatos)

    print("%-14s %-8s %-9s %7s %8s %8s %8s %6s" % (
        "FORMATO", "TIPO", "TAMANO", "VOL_ML", "VACIO_G", "MIN_G", "MAX_G", "N"))
    print("-" * 78)
    for f in formatos:
        print("%-14s %-8s %-9s %7d %8.1f %8.1f %8.1f %6d" % (
            f["nombre_formato"], f["tipo_objeto"], f["categoria_tamano"],
            f["volumen_ml"], f["peso_vacio_g"], f["peso_min_g"],
            f["peso_max_g"], f["n_muestras"]))

    db.registrar_evento(con, "carga_catalogo",
                        "Catalogo cargado desde Excel: %d formatos" % cargados)
    db.cerrar(con, registrar_apagado=False)

    print()
    print("Listo. %d formatos guardados en la base de datos." % cargados)


if __name__ == "__main__":
    main()
