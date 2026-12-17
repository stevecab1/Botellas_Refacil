# -*- coding: utf-8 -*-
"""
db_refacil.py
=============
Base de datos local (SQLite) del contenedor inteligente de reciclaje ReFacil.

Proyecto    : Deteccion de botellas limpias y sucias - Grupo A05
Asignatura  : Gestion de Proyectos de IA, UCN 2026-02
Autores     : Daniel Aguilera, Stevens Alday
Tarea       : s52 - Base SQLite implementada con persistencia tras reinicio
Entregable  : E-03, puntos (i) y (ii)

Que hace este archivo
---------------------
Crea y administra la base de datos donde el contenedor guarda todo lo que hace:
cada botella que clasifica, cada incidencia, cada arranque del equipo y las
mediciones de llenado. Tambien entrega resumenes con los KPIs (Data Payload).

Como se usa (version corta)
---------------------------
    import db_refacil as db

    con = db.inicializar()                       # abre la base y crea las tablas
    db.registrar_clasificacion(con, ...)         # guarda una botella
    resumen = db.resumen_periodo(con)            # KPIs del dia
    db.cerrar(con)                               # cierra dejando constancia

No requiere instalar nada: sqlite3 viene incluido en Python 3.
"""

import os
import sqlite3
from datetime import datetime, timedelta

# ==========================================================================
# CONFIGURACION
# ==========================================================================

# Ruta del archivo de base de datos. En el mini PC conviene una ruta absoluta,
# por ejemplo "/home/pi/refacil/refacil.db".
RUTA_BD = "refacil.db"

# Identificador de este contenedor. Si manana hay un segundo contenedor,
# basta cambiar este valor para poder distinguir los registros.
ID_CONTENEDOR = "REFACIL-01"

# Politica de imagenes (ver seccion 2.5 del documento del esquema):
# solo se guarda la foto de las botellas rechazadas y no clasificables.
GUARDAR_IMAGENES = True
DIAS_RETENCION_IMAGENES = 30

# Version del esquema. Si manana se agregan campos, se sube este numero
# y se escribe la migracion correspondiente en aplicar_migraciones().
VERSION_ESQUEMA = 4

# Valores permitidos. Se definen aqui para que el codigo y la base digan
# exactamente lo mismo y no haya errores de tipeo silenciosos.
DECISIONES = ("aceptada", "rechazada", "no_clasificable", "solo_deteccion")
MOTIVOS_RECHAZO = ("sucia_por_peso", "no_detectada", "fuera_de_rango", "sin_tapa", "confianza_baja")
CATEGORIAS = ("chica", "mediana", "grande")
SEVERIDADES = ("info", "advertencia", "error")
TIPOS_OBJETO = ("botella", "lata")

# Material por defecto segun el tipo de objeto detectado.
MATERIAL_POR_TIPO = {"botella": "PET", "lata": "ALU"}


# ==========================================================================
# UTILIDADES
# ==========================================================================

def ahora():
    """Devuelve la fecha y hora local en formato ISO-8601 sin microsegundos."""
    return datetime.now().replace(microsecond=0).isoformat()


def _validar(valor, permitidos, nombre_campo):
    """Avisa temprano si llega un valor que la base va a rechazar."""
    if valor is not None and valor not in permitidos:
        raise ValueError(
            "%s = %r no es valido. Valores permitidos: %s"
            % (nombre_campo, valor, ", ".join(permitidos))
        )


# ==========================================================================
# CONEXION Y CREACION DEL ESQUEMA
# ==========================================================================

ESQUEMA_SQL = """
CREATE TABLE IF NOT EXISTS catalogo_formatos (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre_formato   TEXT    NOT NULL UNIQUE,
    tipo_objeto      TEXT    CHECK (tipo_objeto IN ('botella','lata')),
    categoria_tamano TEXT    CHECK (categoria_tamano IN ('chica','mediana','grande')),
    volumen_ml       INTEGER,
    peso_vacio_g     REAL,
    peso_min_g       REAL,
    peso_max_g       REAL,
    area_norm_min    REAL,
    area_norm_max    REAL,
    alto_cm_min      REAL,
    alto_cm_max      REAL,
    ancho_cm_min     REAL,
    ancho_cm_max     REAL,
    n_muestras       INTEGER,
    activo           INTEGER NOT NULL DEFAULT 1,
    actualizado_en   TEXT
);

CREATE TABLE IF NOT EXISTS clasificaciones (
    id                   INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp            TEXT    NOT NULL,
    id_contenedor        TEXT    NOT NULL,
    material             TEXT    NOT NULL DEFAULT 'PET',
    tipo_objeto          TEXT    CHECK (tipo_objeto IN ('botella','lata')),
    clase_detectada      TEXT,
    confianza            REAL,
    area_px              REAL,
    area_normalizada     REAL,
    largo_cm             REAL,
    ancho_cm             REAL,
    bbox_x               INTEGER,
    bbox_y               INTEGER,
    bbox_w               INTEGER,
    bbox_h               INTEGER,
    categoria_tamano     TEXT    CHECK (categoria_tamano IN ('chica','mediana','grande')),
    formato_id           INTEGER REFERENCES catalogo_formatos(id),
    peso_esperado_g      REAL,
    peso_real_g          REAL,
    diferencia_g         REAL,
    tiene_tapa           INTEGER CHECK (tiene_tapa IN (0,1)),
    decision             TEXT    NOT NULL
                                 CHECK (decision IN ('aceptada','rechazada','no_clasificable','solo_deteccion')),
    motivo_rechazo       TEXT    CHECK (motivo_rechazo IN
                                 ('sucia_por_peso','no_detectada','fuera_de_rango','sin_tapa','confianza_baja')),
    tiempo_inferencia_ms REAL,
    version_modelo       TEXT,
    ruta_imagen          TEXT,
    observaciones        TEXT
);

CREATE TABLE IF NOT EXISTS incidencias (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp        TEXT    NOT NULL,
    id_contenedor    TEXT    NOT NULL,
    tipo             TEXT    NOT NULL,
    severidad        TEXT    CHECK (severidad IN ('info','advertencia','error')),
    descripcion      TEXT,
    clasificacion_id INTEGER REFERENCES clasificaciones(id),
    resuelta         INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS eventos_sistema (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp     TEXT NOT NULL,
    id_contenedor TEXT NOT NULL,
    tipo_evento   TEXT NOT NULL,
    detalle       TEXT
);

CREATE TABLE IF NOT EXISTS mediciones_llenado (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp     TEXT NOT NULL,
    id_contenedor TEXT NOT NULL,
    porcentaje    REAL,
    origen        TEXT CHECK (origen IN ('sensor','manual','estimado'))
);

CREATE TABLE IF NOT EXISTS meta (
    clave TEXT PRIMARY KEY,
    valor TEXT
);

"""

# --------------------------------------------------------------------------
# INDICES
# --------------------------------------------------------------------------
# Van aparte de las tablas porque se crean DESPUES de las migraciones: si un
# indice apunta a una columna que una migracion todavia no agrego, SQLite
# falla. Ponerlos aqui evita ese orden equivocado.
INDICES_SQL = """
CREATE INDEX IF NOT EXISTS idx_clas_timestamp ON clasificaciones(timestamp);
CREATE INDEX IF NOT EXISTS idx_clas_decision  ON clasificaciones(decision);
CREATE INDEX IF NOT EXISTS idx_clas_clase     ON clasificaciones(clase_detectada);
CREATE INDEX IF NOT EXISTS idx_clas_tipo      ON clasificaciones(tipo_objeto);
CREATE INDEX IF NOT EXISTS idx_clas_cont_ts   ON clasificaciones(id_contenedor, timestamp);
CREATE INDEX IF NOT EXISTS idx_inc_timestamp  ON incidencias(timestamp);
CREATE INDEX IF NOT EXISTS idx_evt_timestamp  ON eventos_sistema(timestamp);
"""

# --------------------------------------------------------------------------
# VISTAS SQL
# --------------------------------------------------------------------------
# Se definen aparte porque, a diferencia de las tablas, conviene rehacerlas
# en cada arranque (DROP + CREATE). Asi, si manana alguien cambia una vista,
# basta con editar este texto: no hace falta escribir una migracion.
#
# Para quien retome el proyecto: estas vistas son la puerta de entrada a los
# datos. Se consultan como una tabla normal, por ejemplo
#     SELECT * FROM v_clasificaciones WHERE fecha = '2026-12-16';
# y evitan tener que recordar los JOIN y las traducciones de codigos.
VISTAS_SQL = """
DROP VIEW IF EXISTS v_clasificaciones;
CREATE VIEW v_clasificaciones AS
SELECT
    c.id,
    c.timestamp,
    substr(c.timestamp, 1, 10)  AS fecha,
    substr(c.timestamp, 12, 5)  AS hora,
    c.id_contenedor,
    c.tipo_objeto,
    c.material,
    c.clase_detectada,
    CASE c.clase_detectada
        WHEN 'con_tapa' THEN 'Con tapa'
        WHEN 'sin_tapa' THEN 'Sin tapa'
        WHEN 'lata'     THEN 'Lata'
        ELSE c.clase_detectada
    END                         AS clase_legible,
    c.confianza,
    c.largo_cm,
    c.ancho_cm,
    ROUND(c.largo_cm * c.ancho_cm, 1) AS area_cm2,
    c.peso_esperado_g,
    c.peso_real_g,
    c.diferencia_g,
    c.tiene_tapa,
    c.decision,
    c.motivo_rechazo,
    c.tiempo_inferencia_ms,
    c.version_modelo,
    f.nombre_formato,
    f.volumen_ml,
    f.categoria_tamano
FROM clasificaciones c
LEFT JOIN catalogo_formatos f ON f.id = c.formato_id;

DROP VIEW IF EXISTS v_resumen_diario;
CREATE VIEW v_resumen_diario AS
SELECT
    substr(timestamp, 1, 10)                                   AS fecha,
    id_contenedor,
    COUNT(*)                                                   AS total,
    SUM(clase_detectada = 'con_tapa')                          AS con_tapa,
    SUM(clase_detectada = 'sin_tapa')                          AS sin_tapa,
    SUM(tipo_objeto = 'lata')                                  AS latas,
    SUM(decision = 'aceptada')                                 AS aceptadas,
    SUM(decision = 'rechazada')                                AS rechazadas,
    SUM(decision = 'no_clasificable')                          AS no_clasificables,
    ROUND(AVG(confianza), 3)                                   AS confianza_media,
    ROUND(SUM(peso_esperado_g), 1)                             AS peso_total_g
FROM clasificaciones
GROUP BY fecha, id_contenedor;
"""


def conectar(ruta=RUTA_BD, compartir_entre_hilos=False):
    """Abre la conexion a la base de datos y la deja lista para usar.

    compartir_entre_hilos=True hace falta en Streamlit, porque atiende cada
    recarga de la pagina en un hilo distinto y SQLite, por defecto, no deja
    usar una conexion fuera del hilo que la creo.
    """
    con = sqlite3.connect(ruta, check_same_thread=not compartir_entre_hilos)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON;")
    con.execute("PRAGMA journal_mode = WAL;")
    con.execute("PRAGMA synchronous = FULL;")
    return con


def crear_esquema(con):
    """Crea las tablas y los indices si todavia no existen."""
    con.executescript(ESQUEMA_SQL)
    if leer_meta(con, "version_esquema") is None:
        escribir_meta(con, "version_esquema", str(VERSION_ESQUEMA))
        escribir_meta(con, "id_contenedor_default", ID_CONTENEDOR)
        escribir_meta(con, "dias_retencion_imagenes", str(DIAS_RETENCION_IMAGENES))
        escribir_meta(con, "creada_en", ahora())
    con.commit()


def _columnas(con, tabla):
    """Devuelve los nombres de las columnas de una tabla."""
    return [fila[1] for fila in con.execute("PRAGMA table_info(%s)" % tabla)]


def _agregar_columna(con, tabla, columna, definicion):
    """Agrega una columna solo si todavia no existe.

    Asi una migracion se puede volver a correr sin reventar, por ejemplo si
    se interrumpio a medias o si alguien restaura una base antigua.
    """
    if columna not in _columnas(con, tabla):
        con.execute("ALTER TABLE %s ADD COLUMN %s %s;" % (tabla, columna, definicion))
        return True
    return False


def aplicar_migraciones(con):
    """Punto de extension del esquema."""
    version_actual = int(leer_meta(con, "version_esquema") or VERSION_ESQUEMA)
    if version_actual < 2:
        con.execute("ALTER TABLE clasificaciones ADD COLUMN largo_cm REAL;")
        escribir_meta(con, "version_esquema", "2")
        con.commit()
        version_actual = 2
    if version_actual < 3:
        con.execute(
            "ALTER TABLE catalogo_formatos ADD COLUMN tipo_objeto "
            "TEXT CHECK (tipo_objeto IN ('botella','lata'));"
        )
        # Marcar registros existentes segun su nombre
        con.execute(
            "UPDATE catalogo_formatos SET tipo_objeto = 'lata' "
            "WHERE nombre_formato LIKE 'LATA%'"
        )
        con.execute(
            "UPDATE catalogo_formatos SET tipo_objeto = 'botella' "
            "WHERE tipo_objeto IS NULL"
        )
        escribir_meta(con, "version_esquema", "3")
        con.commit()
        version_actual = 3
    if version_actual < 4:
        # v4: se separa el ancho del largo (antes solo se guardaba el largo) y
        # se registra si el objeto es botella o lata, para que la base siga
        # sirviendo cuando el modelo detecte mas de un tipo de envase.
        _agregar_columna(con, "clasificaciones", "ancho_cm", "REAL")
        _agregar_columna(con, "clasificaciones", "tipo_objeto",
                         "TEXT CHECK (tipo_objeto IN ('botella','lata'))")
        # Los registros antiguos son todos botellas: hasta v3 el modelo en uso
        # solo detectaba botellas con y sin tapa.
        con.execute(
            "UPDATE clasificaciones SET tipo_objeto = 'lata' "
            "WHERE clase_detectada = 'lata'"
        )
        con.execute(
            "UPDATE clasificaciones SET tipo_objeto = 'botella' "
            "WHERE tipo_objeto IS NULL"
        )
        # El catalogo guarda ahora el alto y el ancho tipicos de cada formato.
        # Sirven para cruzar lo que mide la camara (largo_cm, ancho_cm) con el
        # formato del catalogo y de ahi sacar el peso esperado.
        for columna in ("alto_cm_min", "alto_cm_max",
                        "ancho_cm_min", "ancho_cm_max", "n_muestras"):
            _agregar_columna(con, "catalogo_formatos", columna, "REAL")
        escribir_meta(con, "version_esquema", "4")
        con.commit()
        version_actual = 4
    return version_actual


# Columnas que el codigo da por existentes. Se revisan en cada arranque.
COLUMNAS_ESPERADAS = {
    "clasificaciones": [
        ("largo_cm",    "REAL"),
        ("ancho_cm",    "REAL"),
        ("tipo_objeto", "TEXT CHECK (tipo_objeto IN ('botella','lata'))"),
    ],
    "catalogo_formatos": [
        ("tipo_objeto",  "TEXT CHECK (tipo_objeto IN ('botella','lata'))"),
        ("alto_cm_min",  "REAL"),
        ("alto_cm_max",  "REAL"),
        ("ancho_cm_min", "REAL"),
        ("ancho_cm_max", "REAL"),
        ("n_muestras",   "REAL"),
    ],
}


def reparar_esquema(con):
    """Agrega cualquier columna que falte, sin mirar el numero de version.

    Es una red de seguridad: si una migracion se corto a la mitad o alguien
    restaura una base vieja, el programa arranca igual en vez de fallar.
    Devuelve la lista de columnas que tuvo que agregar.
    """
    agregadas = []
    for tabla, columnas in COLUMNAS_ESPERADAS.items():
        for columna, definicion in columnas:
            if _agregar_columna(con, tabla, columna, definicion):
                agregadas.append("%s.%s" % (tabla, columna))
    if agregadas:
        con.commit()
    return agregadas


def crear_indices(con):
    """Crea los indices. Se llama despues de las migraciones."""
    con.executescript(INDICES_SQL)
    con.commit()


def crear_vistas(con):
    """Rehace las vistas SQL de consulta.

    Se ejecuta en cada arranque. Las vistas no guardan datos, solo son una
    forma comoda de leerlos, asi que rehacerlas siempre garantiza que esten
    al dia con el codigo sin necesidad de una migracion.
    """
    con.executescript(VISTAS_SQL)
    con.commit()


def inicializar(ruta=RUTA_BD, registrar_arranque=True, compartir_entre_hilos=False):
    """Deja la base lista para trabajar."""
    con = conectar(ruta, compartir_entre_hilos=compartir_entre_hilos)
    crear_esquema(con)
    aplicar_migraciones(con)
    reparar_esquema(con)
    crear_indices(con)
    crear_vistas(con)
    if registrar_arranque:
        registrar_evento(con, "arranque", "Inicio del programa db_refacil")
    return con


def cerrar(con, registrar_apagado=True):
    """Cierra la conexion dejando constancia del apagado."""
    if registrar_apagado:
        registrar_evento(con, "apagado", "Cierre ordenado del programa")
    con.close()


# ==========================================================================
# TABLA meta (version y configuracion)
# ==========================================================================

def leer_meta(con, clave):
    """Devuelve el valor guardado en meta, o None si no existe."""
    fila = con.execute("SELECT valor FROM meta WHERE clave = ?", (clave,)).fetchone()
    return fila["valor"] if fila else None


def escribir_meta(con, clave, valor):
    """Guarda o actualiza un parametro en meta."""
    con.execute(
        "INSERT INTO meta (clave, valor) VALUES (?, ?) "
        "ON CONFLICT(clave) DO UPDATE SET valor = excluded.valor",
        (clave, str(valor)),
    )
    con.commit()


# ==========================================================================
# CATALOGO DE FORMATOS
# ==========================================================================

# (nombre, tipo_objeto, categoria, volumen, vacio, pmin, pmax)
CATALOGO_INICIAL = [
    ("PET 500 ml",         "botella", "chica",      500,    20.0,  15.0,  25.0),
    ("PET 600 ml",         "botella", "chica",      600,    23.0,  18.0,  28.0),
    ("PET 1000 ml",        "botella", "mediana",   1000,    32.0,  25.0,  40.0),
    ("PET 1500 ml",        "botella", "mediana",   1500,    38.0,  30.0,  45.0),
    ("PET 2000 ml",        "botella", "grande",    2000,    47.0,  40.0,  55.0),
    ("PET 3000 ml",        "botella", "grande",    3000,    52.0,  45.0,  60.0),
]


def cargar_catalogo(con, formatos=None):
    """Carga o actualiza el catalogo de formatos.

    Cada formato puede venir como tupla de 7 elementos (formato antiguo)
        (nombre, tipo_objeto, categoria, volumen, vacio, pmin, pmax)
    o como diccionario con esas mismas claves mas las dimensiones:
        {"nombre_formato":..., "tipo_objeto":..., "categoria_tamano":...,
         "volumen_ml":..., "peso_vacio_g":..., "peso_min_g":..., "peso_max_g":...,
         "alto_cm_min":..., "alto_cm_max":..., "ancho_cm_min":...,
         "ancho_cm_max":..., "n_muestras":...}

    Es idempotente: volver a ejecutarla actualiza los formatos existentes
    en vez de duplicarlos (se apoya en que nombre_formato es UNIQUE).
    """
    formatos = formatos if formatos is not None else CATALOGO_INICIAL
    for formato in formatos:
        if not isinstance(formato, dict):
            nombre, tipo_obj, categoria, volumen, vacio, pmin, pmax = formato
            formato = {
                "nombre_formato": nombre, "tipo_objeto": tipo_obj,
                "categoria_tamano": categoria, "volumen_ml": volumen,
                "peso_vacio_g": vacio, "peso_min_g": pmin, "peso_max_g": pmax,
            }
        _validar(formato.get("categoria_tamano"), CATEGORIAS, "categoria_tamano")
        _validar(formato.get("tipo_objeto"), TIPOS_OBJETO, "tipo_objeto")
        con.execute(
            """
            INSERT INTO catalogo_formatos
                (nombre_formato, tipo_objeto, categoria_tamano, volumen_ml,
                 peso_vacio_g, peso_min_g, peso_max_g,
                 alto_cm_min, alto_cm_max, ancho_cm_min, ancho_cm_max,
                 n_muestras, activo, actualizado_en)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,1,?)
            ON CONFLICT(nombre_formato) DO UPDATE SET
                tipo_objeto      = excluded.tipo_objeto,
                categoria_tamano = excluded.categoria_tamano,
                volumen_ml       = excluded.volumen_ml,
                peso_vacio_g     = excluded.peso_vacio_g,
                peso_min_g       = excluded.peso_min_g,
                peso_max_g       = excluded.peso_max_g,
                alto_cm_min      = excluded.alto_cm_min,
                alto_cm_max      = excluded.alto_cm_max,
                ancho_cm_min     = excluded.ancho_cm_min,
                ancho_cm_max     = excluded.ancho_cm_max,
                n_muestras       = excluded.n_muestras,
                actualizado_en   = excluded.actualizado_en
            """,
            (formato["nombre_formato"], formato["tipo_objeto"],
             formato["categoria_tamano"], formato.get("volumen_ml"),
             formato.get("peso_vacio_g"), formato.get("peso_min_g"),
             formato.get("peso_max_g"), formato.get("alto_cm_min"),
             formato.get("alto_cm_max"), formato.get("ancho_cm_min"),
             formato.get("ancho_cm_max"), formato.get("n_muestras"), ahora()),
        )
    con.commit()
    return len(formatos)


def obtener_formato(con, nombre_formato=None, formato_id=None):
    """Busca un formato del catalogo por nombre o por id."""
    if formato_id is not None:
        sql, parametro = "SELECT * FROM catalogo_formatos WHERE id = ?", formato_id
    else:
        sql, parametro = "SELECT * FROM catalogo_formatos WHERE nombre_formato = ?", nombre_formato
    return con.execute(sql, (parametro,)).fetchone()


def listar_catalogo(con, solo_activos=True):
    """Devuelve todos los formatos del catalogo."""
    sql = "SELECT * FROM catalogo_formatos"
    if solo_activos:
        sql += " WHERE activo = 1"
    return con.execute(sql + " ORDER BY volumen_ml").fetchall()


# ==========================================================================
# ESCRITURA DE EVENTOS  (entregable E-03, punto ii)
# ==========================================================================

def registrar_clasificacion(
    con,
    decision,
    motivo_rechazo=None,
    id_contenedor=None,
    material=None,
    tipo_objeto=None,
    clase_detectada=None,
    confianza=None,
    area_px=None,
    area_normalizada=None,
    largo_cm=None,
    ancho_cm=None,
    bbox=None,
    categoria_tamano=None,
    formato_id=None,
    peso_esperado_g=None,
    peso_real_g=None,
    tiene_tapa=None,
    tiempo_inferencia_ms=None,
    version_modelo=None,
    ruta_imagen=None,
    observaciones=None,
    timestamp=None,
):
    """Guarda una botella procesada. Devuelve el id del registro creado."""
    _validar(decision, DECISIONES, "decision")
    _validar(motivo_rechazo, MOTIVOS_RECHAZO, "motivo_rechazo")
    _validar(categoria_tamano, CATEGORIAS, "categoria_tamano")
    _validar(tipo_objeto, TIPOS_OBJETO, "tipo_objeto")

    # El material se deduce del tipo de objeto si no se indica: una botella
    # es PET y una lata es aluminio.
    if material is None:
        material = MATERIAL_POR_TIPO.get(tipo_objeto, "PET")

    if decision in ("aceptada", "solo_deteccion"):
        motivo_rechazo = None

    diferencia_g = None
    if peso_real_g is not None and peso_esperado_g is not None:
        diferencia_g = round(peso_real_g - peso_esperado_g, 2)

    if not GUARDAR_IMAGENES or decision in ("aceptada", "solo_deteccion"):
        ruta_imagen = None

    bx, by, bw, bh = bbox if bbox else (None, None, None, None)

    cur = con.execute(
        """
        INSERT INTO clasificaciones (
            timestamp, id_contenedor, material, tipo_objeto, clase_detectada,
            confianza, area_px, area_normalizada, largo_cm, ancho_cm,
            bbox_x, bbox_y, bbox_w, bbox_h,
            categoria_tamano, formato_id, peso_esperado_g, peso_real_g,
            diferencia_g, tiene_tapa, decision, motivo_rechazo,
            tiempo_inferencia_ms, version_modelo, ruta_imagen, observaciones
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        """,
        (
            timestamp or ahora(), id_contenedor or ID_CONTENEDOR, material,
            tipo_objeto, clase_detectada, confianza, area_px, area_normalizada,
            largo_cm, ancho_cm,
            bx, by, bw, bh, categoria_tamano, formato_id,
            peso_esperado_g, peso_real_g, diferencia_g, tiene_tapa,
            decision, motivo_rechazo, tiempo_inferencia_ms,
            version_modelo, ruta_imagen, observaciones,
        ),
    )
    con.commit()
    return cur.lastrowid


def registrar_incidencia(
    con, tipo, descripcion=None, severidad="advertencia",
    clasificacion_id=None, id_contenedor=None, timestamp=None,
):
    """Guarda un evento anomalo. Devuelve el id del registro creado."""
    _validar(severidad, SEVERIDADES, "severidad")
    cur = con.execute(
        """
        INSERT INTO incidencias
            (timestamp, id_contenedor, tipo, severidad, descripcion, clasificacion_id)
        VALUES (?,?,?,?,?,?)
        """,
        (timestamp or ahora(), id_contenedor or ID_CONTENEDOR,
         tipo, severidad, descripcion, clasificacion_id),
    )
    con.commit()
    return cur.lastrowid


def registrar_evento(con, tipo_evento, detalle=None, id_contenedor=None, timestamp=None):
    """Guarda un evento del sistema: arranque, apagado, retiro_bidon, etc."""
    cur = con.execute(
        "INSERT INTO eventos_sistema (timestamp, id_contenedor, tipo_evento, detalle) "
        "VALUES (?,?,?,?)",
        (timestamp or ahora(), id_contenedor or ID_CONTENEDOR, tipo_evento, detalle),
    )
    con.commit()
    return cur.lastrowid


def registrar_llenado(con, porcentaje, origen="manual", id_contenedor=None, timestamp=None):
    """Guarda una medicion de nivel de llenado (KPI M5)."""
    cur = con.execute(
        "INSERT INTO mediciones_llenado (timestamp, id_contenedor, porcentaje, origen) "
        "VALUES (?,?,?,?)",
        (timestamp or ahora(), id_contenedor or ID_CONTENEDOR, porcentaje, origen),
    )
    con.commit()
    return cur.lastrowid


# ==========================================================================
# CONSULTAS
# ==========================================================================

def historial(con, limite=50, desde=None, hasta=None, decision=None):
    """Devuelve las clasificaciones mas recientes."""
    sql = "SELECT * FROM clasificaciones WHERE 1=1"
    parametros = []
    if desde:
        sql += " AND timestamp >= ?"
        parametros.append(desde)
    if hasta:
        sql += " AND timestamp <= ?"
        parametros.append(hasta + "T23:59:59" if len(hasta) == 10 else hasta)
    if decision:
        _validar(decision, DECISIONES, "decision")
        sql += " AND decision = ?"
        parametros.append(decision)
    sql += " ORDER BY timestamp DESC LIMIT ?"
    parametros.append(limite)
    return con.execute(sql, parametros).fetchall()


def historial_incidencias(con, limite=50, solo_abiertas=False):
    """Devuelve las incidencias mas recientes."""
    sql = "SELECT * FROM incidencias"
    if solo_abiertas:
        sql += " WHERE resuelta = 0"
    return con.execute(sql + " ORDER BY timestamp DESC LIMIT ?", (limite,)).fetchall()


def ultimo_arranque(con):
    """Devuelve el ultimo arranque registrado (KPI C4)."""
    return con.execute(
        "SELECT * FROM eventos_sistema WHERE tipo_evento = 'arranque' "
        "ORDER BY timestamp DESC LIMIT 1"
    ).fetchone()


def resumen_periodo(con, desde=None, hasta=None):
    """Calcula los KPIs del periodo y los devuelve como diccionario (Data Payload)."""
    desde = desde or datetime.now().strftime("%Y-%m-%d")
    hasta = hasta or desde
    ini, fin = desde + "T00:00:00", hasta + "T23:59:59"
    rango = (ini, fin)

    def uno(sql, parametros=rango, defecto=0):
        valor = con.execute(sql, parametros).fetchone()[0]
        return valor if valor is not None else defecto

    base = "FROM clasificaciones WHERE timestamp BETWEEN ? AND ?"

    procesadas = uno("SELECT COUNT(*) " + base)
    aceptadas = uno("SELECT COUNT(*) " + base + " AND decision = 'aceptada'")
    rechazadas = uno("SELECT COUNT(*) " + base + " AND decision = 'rechazada'")
    no_clasificables = uno("SELECT COUNT(*) " + base + " AND decision = 'no_clasificable'")
    solo_deteccion = uno("SELECT COUNT(*) " + base + " AND decision = 'solo_deteccion'")

    def agrupar(columna, filtro=""):
        filas = con.execute(
            "SELECT %s AS k, COUNT(*) AS n %s %s GROUP BY k ORDER BY n DESC"
            % (columna, base, filtro), rango
        ).fetchall()
        return {(f["k"] if f["k"] is not None else "sin_dato"): f["n"] for f in filas}

    ultimo = ultimo_arranque(con)

    con_decision = procesadas - solo_deteccion

    return {
        "periodo": {"desde": desde, "hasta": hasta},
        "id_contenedor": ID_CONTENEDOR,
        "generado_en": ahora(),

        # --- MUST ---
        "M1_procesadas": procesadas,
        "M2_aceptadas": aceptadas,
        "M3_rechazadas": rechazadas,
        "M4_motivos_rechazo": agrupar("motivo_rechazo", "AND decision = 'rechazada'"),
        "M5_llenado_ultimo": (lambda f: dict(f) if f else None)(
            con.execute(
                "SELECT porcentaje, origen, timestamp FROM mediciones_llenado "
                "WHERE timestamp BETWEEN ? AND ? ORDER BY timestamp DESC LIMIT 1", rango
            ).fetchone()
        ),
        "M6_por_hora": {
            f["k"]: f["n"] for f in con.execute(
                "SELECT substr(timestamp,12,2) AS k, COUNT(*) AS n " + base +
                " GROUP BY k ORDER BY k", rango
            ).fetchall()
        },

        # --- SHOULD ---
        "S1_por_tamano": agrupar("categoria_tamano"),
        "S2_con_tapa": agrupar("tiene_tapa"),
        "S3_peso_total_g": round(uno("SELECT SUM(peso_real_g) " + base, defecto=0.0), 2),
        "S4_pet_estimado_g": round(
            uno("SELECT SUM(peso_esperado_g) " + base + " AND decision = 'aceptada'",
                defecto=0.0), 2),
        "S6_largo_cm_prom": round(uno("SELECT AVG(largo_cm) " + base, defecto=0.0), 2),

        # --- COULD ---
        "C1_tiempo_inferencia_ms_prom": round(
            uno("SELECT AVG(tiempo_inferencia_ms) " + base, defecto=0.0), 2),
        "C2_confianza_prom": round(uno("SELECT AVG(confianza) " + base, defecto=0.0), 3),
        "C3_incidencias": {
            f["k"]: f["n"] for f in con.execute(
                "SELECT tipo AS k, COUNT(*) AS n FROM incidencias "
                "WHERE timestamp BETWEEN ? AND ? GROUP BY k ORDER BY n DESC", rango
            ).fetchall()
        },
        "C4_ultimo_arranque": ultimo["timestamp"] if ultimo else None,
        "C5_no_clasificables": no_clasificables,
        "C6_solo_deteccion": solo_deteccion,

        # --- Derivados utiles ---
        "con_decision": con_decision,
        "tasa_aceptacion_pct": round(100.0 * aceptadas / con_decision, 1) if con_decision else 0.0,
        "tasa_rechazo_pct": round(100.0 * rechazadas / con_decision, 1) if con_decision else 0.0,
    }


def rendimiento_por_retiro(con):
    """KPI S5: cuantas botellas se procesaron entre dos retiros del bidon."""
    retiros = con.execute(
        "SELECT timestamp FROM eventos_sistema WHERE tipo_evento = 'retiro_bidon' "
        "ORDER BY timestamp"
    ).fetchall()
    if not retiros:
        return []

    marcas = [r["timestamp"] for r in retiros] + [ahora()]
    tramos = []
    for i in range(len(marcas) - 1):
        ini, fin = marcas[i], marcas[i + 1]
        fila = con.execute(
            "SELECT COUNT(*) AS n, COALESCE(SUM(peso_real_g), 0) AS kg "
            "FROM clasificaciones WHERE timestamp > ? AND timestamp <= ? "
            "AND decision = 'aceptada'", (ini, fin)
        ).fetchone()
        tramos.append({"desde": ini, "hasta": fin,
                       "botellas": fila["n"], "peso_g": round(fila["kg"], 2)})
    return tramos


# ==========================================================================
# MANTENIMIENTO
# ==========================================================================

def purgar_imagenes(con, dias=DIAS_RETENCION_IMAGENES):
    """Borra del disco las fotos con mas de N dias."""
    limite = (datetime.now() - timedelta(days=dias)).replace(microsecond=0).isoformat()
    filas = con.execute(
        "SELECT id, ruta_imagen FROM clasificaciones "
        "WHERE ruta_imagen IS NOT NULL AND timestamp < ?", (limite,)
    ).fetchall()

    eliminadas = 0
    for fila in filas:
        try:
            if os.path.exists(fila["ruta_imagen"]):
                os.remove(fila["ruta_imagen"])
                eliminadas += 1
        except OSError as error:
            registrar_incidencia(
                con, "error_software",
                "No se pudo borrar la imagen %s: %s" % (fila["ruta_imagen"], error),
                severidad="advertencia",
            )
    return eliminadas


def estadisticas_bd(con):
    """Devuelve cuantas filas tiene cada tabla."""
    tablas = ["clasificaciones", "incidencias", "catalogo_formatos",
              "eventos_sistema", "mediciones_llenado", "meta"]
    return {t: con.execute("SELECT COUNT(*) FROM %s" % t).fetchone()[0] for t in tablas}


# ==========================================================================
# CONSULTAS PARA EL PANEL (app_streamlit.py)
# ==========================================================================
# Todas devuelven listas de sqlite3.Row y se apoyan en las vistas de arriba,
# para que el panel no tenga SQL propio y la logica viva en un solo lugar.

def conteo_por_clase(con, desde=None, hasta=None):
    """Cuantos objetos de cada clase. Devuelve {'con_tapa': 12, ...}."""
    sql = ("SELECT clase_detectada, COUNT(*) AS n FROM clasificaciones "
           "WHERE clase_detectada IS NOT NULL")
    parametros = []
    if desde:
        sql += " AND timestamp >= ?"
        parametros.append(desde)
    if hasta:
        sql += " AND timestamp <= ?"
        parametros.append(hasta + "T23:59:59" if len(hasta) == 10 else hasta)
    sql += " GROUP BY clase_detectada"
    return {f["clase_detectada"]: f["n"] for f in con.execute(sql, parametros)}


def serie_diaria(con, dias=14):
    """Detecciones por dia de los ultimos N dias (para el grafico)."""
    return con.execute(
        "SELECT * FROM v_resumen_diario ORDER BY fecha DESC LIMIT ?", (dias,)
    ).fetchall()


def historial_legible(con, limite=100, desde=None, hasta=None, clase=None):
    """Historial listo para mostrar en pantalla, usando la vista v_clasificaciones."""
    sql = "SELECT * FROM v_clasificaciones WHERE 1=1"
    parametros = []
    if desde:
        sql += " AND fecha >= ?"
        parametros.append(desde)
    if hasta:
        sql += " AND fecha <= ?"
        parametros.append(hasta)
    if clase:
        sql += " AND clase_detectada = ?"
        parametros.append(clase)
    sql += " ORDER BY timestamp DESC LIMIT ?"
    parametros.append(limite)
    return con.execute(sql, parametros).fetchall()


def resumen_global(con):
    """Totales de toda la vida de la base, para las tarjetas del panel."""
    fila = con.execute(
        """
        SELECT COUNT(*)                        AS total,
               SUM(clase_detectada='con_tapa') AS con_tapa,
               SUM(clase_detectada='sin_tapa') AS sin_tapa,
               SUM(tipo_objeto='lata')         AS latas,
               AVG(confianza)                  AS confianza_media,
               SUM(peso_esperado_g)            AS peso_total_g,
               MIN(substr(timestamp,1,10))     AS primera_fecha,
               MAX(substr(timestamp,1,10))     AS ultima_fecha
        FROM clasificaciones
        """
    ).fetchone()
    return dict(fila) if fila else {}


def rango_fechas(con):
    """Primera y ultima fecha con datos. Devuelve (desde, hasta) o (None, None)."""
    fila = con.execute(
        "SELECT MIN(substr(timestamp,1,10)), MAX(substr(timestamp,1,10)) "
        "FROM clasificaciones"
    ).fetchone()
    return (fila[0], fila[1]) if fila else (None, None)


def limpiar_clasificaciones(con):
    """Borra TODAS las clasificaciones. Util para testing.
    Devuelve la cantidad de filas eliminadas."""
    n = con.execute("SELECT count(*) FROM clasificaciones").fetchone()[0]
    con.execute("DELETE FROM clasificaciones")
    con.execute("DELETE FROM sqlite_sequence WHERE name='clasificaciones'")
    con.commit()
    return n
