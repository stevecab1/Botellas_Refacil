# -*- coding: utf-8 -*-
"""
puente_deteccion.py
===================
Puente entre el detector de botellas (deteccion.py) y la base de datos
(db_refacil.py).

Traduce el diccionario "veredicto" que entrega SeguidorBotella.feed()
al formato que espera db_refacil.registrar_clasificacion().

Uso rapido
----------
    import puente_deteccion as puente

    con = puente.abrir()           # abre/crea la base de datos
    # ... en cada veredicto:
    puente.guardar(con, veredicto) # traduce y guarda
    # ... al cerrar:
    puente.cerrar(con)             # cierra la base de datos

Formato del veredicto que llega de SeguidorBotella.feed()
---------------------------------------------------------
    {
        "clase":      0 o 1          (int: 0 = con tapa, 1 = sin tapa)
        "etiqueta":   "CON TAPA" o "SIN TAPA"   (str)
        "tipo":       "botella" o "lata"        (str)
        "confianza":  0.84           (float, ya redondeado)
        "largo_cm":   21.5 o None    (float o None)
        "ancho_cm":   6.8 o None     (float o None)
        "peso_g":     25.3 o None    (float o None, estimado por regresion)
    }
"""

import os

import db_refacil as db

# --------------------------------------------------------------------------
# CONFIGURACION
# --------------------------------------------------------------------------

# Nombre del archivo .pt que usa el detector. No se escribe a mano: lo fija
# app_streamlit.py al arrancar con fijar_modelo(), leyendo el .pt que
# realmente se cargo. Asi la base nunca queda diciendo que uso un modelo que
# en realidad no uso, que es lo que pasaba cuando este nombre era fijo.
VERSION_MODELO = "desconocido"


def fijar_modelo(ruta_modelo):
    """Registra que archivo .pt se esta usando, para guardarlo en la base.

    Se llama una vez al arrancar, despues de cargar el modelo:
        puente.fijar_modelo(MODELO)
    """
    global VERSION_MODELO
    VERSION_MODELO = os.path.basename(ruta_modelo)
    return VERSION_MODELO

# Regla de peso para rechazar botellas sucias. None = sin regla todavia.
# Cuando se active, sera algo como {"max_diferencia_g": 8.0}.
REGLA = None

# Confianza minima para considerar valida una deteccion.
UMBRAL_CONFIANZA = 0.70


# --------------------------------------------------------------------------
# ADAPTADOR: veredicto del detector -> campos de la base de datos
# --------------------------------------------------------------------------

def adaptar(veredicto):
    """
    Convierte el diccionario de SeguidorBotella.feed() a los campos
    que espera db_refacil.registrar_clasificacion().

    Mapeo de clase (int) a texto:
        0  ->  "con_tapa"   (tiene_tapa = 1)
        1  ->  "sin_tapa"   (tiene_tapa = 0)
        otra -> "lata"      (tiene_tapa = None, no aplica)
    """
    clase_int = veredicto.get("clase")           # 0 o 1
    tipo_objeto = veredicto.get("tipo", "botella")

    # Mapear entero a texto legible para la base de datos
    if tipo_objeto == "lata":
        clase_texto = "lata"
        tiene_tapa = None
    elif clase_int == 0:
        clase_texto = "con_tapa"
        tiene_tapa = 1
    elif clase_int == 1:
        clase_texto = "sin_tapa"
        tiene_tapa = 0
    else:
        clase_texto = None
        tiene_tapa = None

    return {
        "clase_detectada":  clase_texto,
        "tipo_objeto":      tipo_objeto,
        "tiene_tapa":       tiene_tapa,
        "confianza":        veredicto.get("confianza"),
        "largo_cm":         veredicto.get("largo_cm"),
        "ancho_cm":         veredicto.get("ancho_cm"),
        "peso_esperado_g":  veredicto.get("peso_g"),    # peso estimado
        "version_modelo":   VERSION_MODELO,
    }


# --------------------------------------------------------------------------
# DECISION: aceptar, rechazar o solo_deteccion
# --------------------------------------------------------------------------

def decidir(campos):
    """
    Aplica las reglas de negocio y devuelve (decision, motivo_rechazo).

    Reglas actuales:
    1. Si la confianza es menor que UMBRAL_CONFIANZA -> "no_clasificable"
    2. Si hay regla de peso y la diferencia excede   -> "rechazada" / "sucia_por_peso"
    3. Si no hay regla de peso activa                -> "solo_deteccion"
       (registra la botella pero sin juzgar limpieza)
    4. Con regla de peso y dentro del rango          -> "aceptada"

    Nota: tener o no tapa NO es motivo de rechazo. El contenedor
    acepta botellas PET limpias con o sin tapa.
    """
    confianza = campos.get("confianza")

    # Regla 1: confianza baja
    if confianza is not None and confianza < UMBRAL_CONFIANZA:
        return "no_clasificable", "confianza_baja"

    # Regla 2-4: peso
    if REGLA is not None:
        peso_esperado = campos.get("peso_esperado_g")
        max_dif = REGLA.get("max_diferencia_g", 8.0)
        # Nota: peso_real_g vendria de una balanza. Hoy no tenemos balanza,
        # asi que esta rama no se activa hasta que REGLA != None Y haya
        # peso_real_g disponible.
        return "solo_deteccion", None

    # Sin regla de peso -> solo registrar la deteccion
    return "solo_deteccion", None


# --------------------------------------------------------------------------
# FUNCIONES PUBLICAS (las que usa app_streamlit.py)
# --------------------------------------------------------------------------

def abrir(ruta=db.RUTA_BD, registrar_arranque=True, compartir_entre_hilos=False):
    """Abre la base de datos y la deja lista."""
    return db.inicializar(ruta,
                          registrar_arranque=registrar_arranque,
                          compartir_entre_hilos=compartir_entre_hilos)


def guardar(con, veredicto):
    """
    Recibe un veredicto de SeguidorBotella.feed(), lo adapta,
    decide que hacer con la botella y lo guarda en la base de datos.

    Devuelve el id del registro creado.
    """
    campos = adaptar(veredicto)
    decision, motivo = decidir(campos)

    return db.registrar_clasificacion(
        con,
        decision=decision,
        motivo_rechazo=motivo,
        tipo_objeto=campos["tipo_objeto"],
        clase_detectada=campos["clase_detectada"],
        confianza=campos["confianza"],
        tiene_tapa=campos["tiene_tapa"],
        largo_cm=campos["largo_cm"],
        ancho_cm=campos["ancho_cm"],
        peso_esperado_g=campos["peso_esperado_g"],
        version_modelo=campos["version_modelo"],
    )


def cerrar(con):
    """Cierra la base de datos."""
    db.cerrar(con)
