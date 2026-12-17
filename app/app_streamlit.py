# -*- coding: utf-8 -*-
"""
app_streamlit.py  -  panel web del contenedor ReFacil
=====================================================

Tiene tres secciones, que se eligen en la barra lateral:

    1. Deteccion en vivo  -> camara, cajas de deteccion y veredicto
    2. Historial          -> tabla de todo lo detectado, con filtros y descarga
    3. Resumen            -> totales, graficos y estado de la base de datos

Modelo en uso: 2 clases, botella_con_tapa (0) y botella_sin_tapa (1).
Si manana se carga un modelo con latas, el codigo ya las contempla.

Como se ejecuta:
    streamlit run app_streamlit.py
"""

import os
import json
import time
import sqlite3

import cv2
import pandas as pd
import altair as alt
import streamlit as st

from deteccion import Detector, SeguidorBotella
import db_refacil as db
import puente_deteccion as puente


# ==========================================================================
# RUTAS
# ==========================================================================

AQUI = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.dirname(AQUI)                        # ReFacil_v2/
ESCALA = os.path.join(BASE, "calibracion", "escala.json")
MODELO = os.path.join(AQUI, "modelo", "Modelo_botellas_tapa.pt")
BD = os.path.join(AQUI, "refacil.db")
LOGO = os.path.join(AQUI, "assets", "logo_refacil.png")


# ==========================================================================
# IDENTIDAD VISUAL
# ==========================================================================
# Los dos primeros colores vienen del logo de ReFacil. Los tres de clase
# estan verificados para daltonismo (protanopia, deuteranopia, tritanopia)
# y para contraste sobre fondo blanco: se distinguen entre si aunque la
# persona no vea bien los colores.

AZUL_MARINO = "#0C1E56"     # color principal del logo
LIMA = "#C9D428"            # color de acento del logo

COLOR_CON_TAPA = "#047857"  # verde
COLOR_SIN_TAPA = "#D97706"  # ambar
COLOR_LATA = "#3B82F6"      # azul

TINTA = "#1F2937"           # texto principal
TINTA_SUAVE = "#6B7280"     # texto secundario
LINEA = "#E5E7EB"           # bordes y grilla

# Los mismos colores en BGR, que es el orden que usa OpenCV para dibujar
# sobre el video. Asi el recuadro de la camara y los graficos coinciden.
BGR_CON_TAPA = (87, 120, 4)
BGR_SIN_TAPA = (6, 119, 217)
BGR_LATA = (246, 130, 59)

# Nombre legible, color y color BGR de cada clase, en un solo lugar.
CLASES = {
    "con_tapa": {"nombre": "Con tapa", "color": COLOR_CON_TAPA, "bgr": BGR_CON_TAPA},
    "sin_tapa": {"nombre": "Sin tapa", "color": COLOR_SIN_TAPA, "bgr": BGR_SIN_TAPA},
    "lata":     {"nombre": "Lata",     "color": COLOR_LATA,     "bgr": BGR_LATA},
}
ORDEN_CLASES = ["con_tapa", "sin_tapa", "lata"]

# De la etiqueta que entrega el detector a la clave de CLASES.
ETIQUETA_A_CLAVE = {"CON TAPA": "con_tapa", "SIN TAPA": "sin_tapa", "LATA": "lata"}


# ==========================================================================
# ESTILOS
# ==========================================================================

CSS = """
<style>
/* ---- encabezado ---- */
.rf-cabecera {
    display: flex; align-items: center; gap: 14px;
    background: %(marino)s; border-radius: 12px;
    padding: 14px 20px; margin-bottom: 20px;
}
.rf-cabecera h1 {
    color: #FFFFFF; font-size: 1.25rem; font-weight: 600;
    margin: 0; letter-spacing: .2px;
}
.rf-cabecera .rf-sub {
    color: %(lima)s; font-size: .8rem; margin: 2px 0 0 0; font-weight: 500;
}
.rf-marca {
    width: 8px; height: 38px; background: %(lima)s; border-radius: 4px;
}

/* ---- tarjetas de indicador ---- */
.rf-tarjetas { display: flex; gap: 12px; flex-wrap: wrap; margin-bottom: 8px; }
.rf-tarjeta {
    flex: 1 1 130px; border: 1px solid %(linea)s;
    border-left: 4px solid %(marino)s; border-radius: 10px;
    padding: 12px 14px;
}
.rf-tarjeta .rf-valor {
    font-size: 1.7rem; font-weight: 650;
    line-height: 1.1; font-variant-numeric: tabular-nums;
}
.rf-tarjeta .rf-nombre {
    font-size: .74rem; color: %(suave)s; text-transform: uppercase;
    letter-spacing: .6px; margin-top: 3px; font-weight: 600;
}
.rf-tarjeta .rf-pie { font-size: .72rem; color: %(suave)s; margin-top: 2px; }

/* ---- tarjeta de veredicto ---- */
.rf-veredicto {
    border: 1px solid %(linea)s; border-radius: 12px;
    padding: 16px; text-align: center; margin-top: 10px;
}
.rf-veredicto .rf-etiqueta {
    font-size: 1.1rem; font-weight: 650; margin: 0 0 6px 0;
}
.rf-veredicto .rf-detalle {
    font-size: .82rem; color: %(suave)s; line-height: 1.5; margin: 0;
}
.rf-punto {
    display: inline-block; width: 10px; height: 10px;
    border-radius: 50%%; margin-right: 7px; vertical-align: middle;
}

/* ---- varios ---- */
.rf-titulo-seccion {
    font-size: .95rem; font-weight: 650;
    margin: 18px 0 8px 0;
}
.rf-nota { font-size: .78rem; color: %(suave)s; }
</style>
""" % {"marino": AZUL_MARINO, "lima": LIMA,
       "suave": TINTA_SUAVE, "linea": LINEA}


def encabezado(subtitulo):
    """Barra superior con el logo y el nombre de la seccion."""
    if os.path.isfile(LOGO):
        izquierda, derecha = st.columns([1, 6])
        with izquierda:
            st.image(LOGO, width=150)
        with derecha:
            st.markdown(
                '<div style="padding-top:10px">'
                '<div style="font-size:1.2rem;font-weight:650;color:%s">%s</div>'
                '<div style="font-size:.8rem;color:%s">Contenedor inteligente de reciclaje</div>'
                '</div>' % (LIMA, subtitulo, TINTA_SUAVE),
                unsafe_allow_html=True)
    else:
        st.markdown(
            '<div class="rf-cabecera"><div class="rf-marca"></div><div>'
            '<h1>ReFacil &mdash; %s</h1>'
            '<p class="rf-sub">Contenedor inteligente de reciclaje</p>'
            '</div></div>' % subtitulo,
            unsafe_allow_html=True)
    st.markdown("")


def tarjetas(items):
    """Dibuja una fila de tarjetas.

    items es una lista de diccionarios:
        {"nombre": "Con tapa", "valor": 12, "color": "#047857", "pie": "hoy"}
    """
    trozos = ['<div class="rf-tarjetas">']
    for it in items:
        trozos.append(
            '<div class="rf-tarjeta" style="border-left-color:%s">'
            '<div class="rf-valor">%s</div>'
            '<div class="rf-nombre">%s</div>'
            '%s</div>' % (
                it.get("color", AZUL_MARINO),
                it["valor"],
                it["nombre"],
                '<div class="rf-pie">%s</div>' % it["pie"] if it.get("pie") else "",
            ))
    trozos.append("</div>")
    st.markdown("".join(trozos), unsafe_allow_html=True)


# ==========================================================================
# CONEXION A LA BASE DE DATOS
# ==========================================================================

@st.cache_resource
def conexion():
    """Abre la base una sola vez y la reutiliza en toda la sesion.

    st.cache_resource hace que Streamlit guarde el objeto entre recargas de
    la pagina. Sin esto se abriria una conexion nueva cada vez que se toca
    un boton, y la tabla de eventos se llenaria de arranques repetidos.
    """
    return puente.abrir(BD, registrar_arranque=True, compartir_entre_hilos=True)


def como_tabla(filas):
    """Convierte una lista de sqlite3.Row en un DataFrame de pandas."""
    if not filas:
        return pd.DataFrame()
    return pd.DataFrame([dict(f) for f in filas])


# ==========================================================================
# GRAFICOS
# ==========================================================================
# Reglas que se siguen en los dos graficos:
#   - el valor va escrito al lado de la barra, asi no hace falta leer el color
#   - no hay leyenda: el nombre de la clase esta en el eje
#   - la grilla y los ejes son grises claros, para que no compitan con los datos

def grafico_por_clase(conteo):
    """Barras horizontales con cuantos objetos de cada clase se detectaron."""
    datos = pd.DataFrame([
        {"clase": CLASES[c]["nombre"], "clave": c, "cantidad": conteo.get(c, 0)}
        for c in ORDEN_CLASES
    ])
    orden = [CLASES[c]["nombre"] for c in ORDEN_CLASES]
    colores = [CLASES[c]["color"] for c in ORDEN_CLASES]

    base = alt.Chart(datos)

    barras = base.mark_bar(cornerRadiusEnd=4, height=26).encode(
        x=alt.X("cantidad:Q", title=None,
                axis=alt.Axis(grid=True, gridColor=LINEA, tickCount=5,
                              domain=False, labelColor=TINTA_SUAVE)),
        y=alt.Y("clase:N", title=None, sort=orden,
                axis=alt.Axis(domain=False, ticks=False,
                              labelColor=TINTA, labelFontSize=13)),
        color=alt.Color("clase:N",
                        scale=alt.Scale(domain=orden, range=colores),
                        legend=None),
        tooltip=[alt.Tooltip("clase:N", title="Clase"),
                 alt.Tooltip("cantidad:Q", title="Detecciones")],
    )

    etiquetas = base.mark_text(align="left", dx=8, fontSize=13,
                               fontWeight=600, color=TINTA).encode(
        x=alt.X("cantidad:Q"),
        y=alt.Y("clase:N", sort=orden),
        text=alt.Text("cantidad:Q"),
    )

    return (barras + etiquetas).properties(height=120).configure_view(stroke=None)


def grafico_por_dia(filas):
    """Barras apiladas con las detecciones de cada dia."""
    datos = como_tabla(filas)
    if datos.empty:
        return None

    columnas = {"con_tapa": "Con tapa", "sin_tapa": "Sin tapa", "latas": "Lata"}
    presentes = [c for c in columnas if c in datos.columns]
    largo = datos.melt(
        id_vars="fecha", value_vars=presentes,
        var_name="clave", value_name="cantidad",
    )
    largo["clase"] = largo["clave"].map(columnas)
    largo["cantidad"] = largo["cantidad"].fillna(0)
    # Etiqueta corta del eje: "2026-12-16" se muestra como "16/12"
    largo["dia"] = largo["fecha"].str.slice(8, 10) + "/" + largo["fecha"].str.slice(5, 7)
    # La consulta trae los dias del mas nuevo al mas viejo; en el grafico se
    # muestran al reves, del mas viejo al mas nuevo.
    largo = largo.sort_values("fecha")
    orden_dias = list(dict.fromkeys(largo["dia"]))

    orden = [columnas[c] for c in ["con_tapa", "sin_tapa", "latas"] if c in presentes]
    mapa_color = {"Con tapa": COLOR_CON_TAPA, "Sin tapa": COLOR_SIN_TAPA,
                  "Lata": COLOR_LATA}
    colores = [mapa_color[n] for n in orden]

    return alt.Chart(largo).mark_bar(
        cornerRadiusTopLeft=4, cornerRadiusTopRight=4,
        stroke="#FFFFFF", strokeWidth=2,      # separador de 2 px entre tramos
        size=38,                              # evita una barra enorme si hay un solo dia
    ).encode(
        x=alt.X("dia:N", title=None, sort=orden_dias,
                axis=alt.Axis(domain=False, ticks=False, labelAngle=0,
                              labelColor=TINTA_SUAVE)),
        y=alt.Y("cantidad:Q", title="Detecciones", stack="zero",
                axis=alt.Axis(grid=True, gridColor=LINEA, domain=False,
                              tickCount=5, labelColor=TINTA_SUAVE,
                              titleColor=TINTA_SUAVE)),
        color=alt.Color("clase:N",
                        scale=alt.Scale(domain=orden, range=colores),
                        legend=alt.Legend(title=None, orient="top",
                                          labelColor=TINTA)),
        tooltip=[alt.Tooltip("fecha:N", title="Fecha"),
                 alt.Tooltip("clase:N", title="Clase"),
                 alt.Tooltip("cantidad:Q", title="Detecciones")],
    ).properties(height=240).configure_view(stroke=None)


# ==========================================================================
# DIBUJO SOBRE EL VIDEO
# ==========================================================================

def color_bgr(clase):
    """Color del recuadro segun la clase que entrega el modelo."""
    if clase == 0:
        return BGR_CON_TAPA
    if clase == 1:
        return BGR_SIN_TAPA
    return BGR_LATA


def dibujar_cajas(frame, detecciones):
    """Dibuja los rectangulos y las etiquetas sobre el frame."""
    for d in detecciones:
        x1, y1, x2, y2 = d["caja"]
        col = color_bgr(d["clase"])
        cv2.rectangle(frame, (x1, y1), (x2, y2), col, 2)
        texto = "%s %.0f%%" % (d["etiqueta"], d["conf"] * 100)
        # Fondo solido detras del texto para que se lea sobre cualquier imagen
        (ancho_t, alto_t), _ = cv2.getTextSize(
            texto, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)
        cv2.rectangle(frame, (x1, y1 - alto_t - 10), (x1 + ancho_t + 8, y1), col, -1)
        cv2.putText(frame, texto, (x1 + 4, y1 - 6),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
    return frame


def panel_veredicto(hueco, veredicto):
    """Tarjeta con el ultimo objeto reconocido."""
    clave = ETIQUETA_A_CLAVE.get(veredicto["etiqueta"], "con_tapa")
    info = CLASES[clave]

    detalle = ["Confianza %.0f%%" % (veredicto["confianza"] * 100)]
    if veredicto.get("largo_cm") is not None:
        detalle.append("%.1f &times; %.1f cm" % (veredicto["largo_cm"],
                                                 veredicto["ancho_cm"]))
    if veredicto.get("peso_g") is not None:
        detalle.append("Peso estimado %.1f g" % veredicto["peso_g"])

    hueco.markdown(
        '<div class="rf-veredicto">'
        '<p class="rf-etiqueta" style="color:%s">'
        '<span class="rf-punto" style="background:%s"></span>%s</p>'
        '<p class="rf-detalle">%s</p>'
        '</div>' % (info["color"], info["color"], info["nombre"],
                    "<br>".join(detalle)),
        unsafe_allow_html=True)


# ==========================================================================
# SECCION 1: DETECCION EN VIVO
# ==========================================================================

def seccion_en_vivo(con):
    encabezado("Deteccion en vivo")

    if not os.path.isfile(MODELO):
        st.error("No se encuentra el modelo en:\n\n%s" % MODELO)
        st.stop()

    indice_camara = st.sidebar.number_input("Camara", 0, 4, 0, 1)
    confianza_min = st.sidebar.slider("Confianza minima", 0.1, 0.9, 0.4, 0.05)
    st.sidebar.caption("Modelo: %s" % os.path.basename(MODELO))

    if "camara_activa" not in st.session_state:
        st.session_state.camara_activa = False
    if "historial_sesion" not in st.session_state:
        st.session_state.historial_sesion = []

    boton_izq, boton_der = st.columns([1, 1])
    if boton_izq.button("Iniciar camara", use_container_width=True,
                        disabled=st.session_state.camara_activa):
        st.session_state.camara_activa = True
        st.rerun()
    if boton_der.button("Detener", use_container_width=True,
                        disabled=not st.session_state.camara_activa):
        st.session_state.camara_activa = False
        st.rerun()

    hueco_tarjetas = st.empty()
    columna_video, columna_lado = st.columns([3, 1])
    hueco_video = columna_video.empty()
    with columna_lado:
        st.markdown('<div class="rf-titulo-seccion">Ultimo objeto</div>',
                    unsafe_allow_html=True)
        hueco_veredicto = st.empty()

    def pintar_tarjetas():
        historial = st.session_state.historial_sesion
        conteo = {c: 0 for c in ORDEN_CLASES}
        for v in historial:
            clave = ETIQUETA_A_CLAVE.get(v["etiqueta"])
            if clave:
                conteo[clave] += 1
        with hueco_tarjetas.container():
            tarjetas([
                {"nombre": "Con tapa", "valor": conteo["con_tapa"],
                 "color": COLOR_CON_TAPA},
                {"nombre": "Sin tapa", "valor": conteo["sin_tapa"],
                 "color": COLOR_SIN_TAPA},
                {"nombre": "Lata", "valor": conteo["lata"], "color": COLOR_LATA},
                {"nombre": "Total sesion", "valor": len(historial),
                 "color": AZUL_MARINO},
            ])

    pintar_tarjetas()

    if not st.session_state.camara_activa:
        hueco_video.info("La camara esta detenida. Presiona **Iniciar camara** "
                         "para comenzar a detectar.")
        if st.session_state.historial_sesion:
            panel_veredicto(hueco_veredicto, st.session_state.historial_sesion[-1])
        return

    # --- modelo ---
    with st.spinner("Cargando modelo..."):
        detector = Detector(MODELO, imgsz=480, conf=confianza_min)
    puente.fijar_modelo(MODELO)

    # --- calibracion ---
    cm_por_px = None
    f_alto, f_ancho = 1.0, 1.0
    if os.path.isfile(ESCALA):
        with open(ESCALA) as archivo:
            escala = json.load(archivo)
        cm_por_px = escala.get("cm_por_px")
        # Factores separados; si no existen, cae al general
        general = escala.get("factor_correccion", 1.0)
        f_alto = escala.get("factor_alto", general)
        f_ancho = escala.get("factor_ancho", general)
    else:
        st.warning("No hay archivo de calibracion: no se podran estimar "
                   "las medidas ni el peso.")

    seguidor = SeguidorBotella(cm_por_px=cm_por_px,
                               factor_alto=f_alto, factor_ancho=f_ancho)

    # --- camara ---
    camara = cv2.VideoCapture(indice_camara)
    camara.set(cv2.CAP_PROP_FRAME_WIDTH, 1920)
    camara.set(cv2.CAP_PROP_FRAME_HEIGHT, 1080)
    # Escalar cm_por_px si la cámara real tiene menor resolución
    ancho_real = camara.get(cv2.CAP_PROP_FRAME_WIDTH)
    ancho_calib = 1920  # resolución con la que se calibró
    if cm_por_px and ancho_real and ancho_real != ancho_calib:
        factor_res = ancho_calib / ancho_real
        cm_por_px *= factor_res
        seguidor.cm_por_px = cm_por_px
        st.info(f"Cámara a {int(ancho_real)}px — cm/px ajustado a {cm_por_px:.6f}")
    if not camara.isOpened():
        st.error("No se pudo abrir la camara %d." % indice_camara)
        st.session_state.camara_activa = False
        st.stop()

    try:
        while st.session_state.camara_activa and camara.isOpened():
            leido, frame = camara.read()
            if not leido:
                break

            detecciones = detector.detectar(frame)
            frame = dibujar_cajas(frame, detecciones)
            veredicto = seguidor.feed(detecciones[0] if detecciones else None)

            if veredicto:
                st.session_state.historial_sesion.append(veredicto)
                try:
                    puente.guardar(con, veredicto)
                except sqlite3.Error as error:
                    st.warning("No se pudo guardar en la base: %s" % error)
                panel_veredicto(hueco_veredicto, veredicto)
                pintar_tarjetas()

            hueco_video.image(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB),
                              channels="RGB", use_container_width=True)
            time.sleep(0.05)
    finally:
        camara.release()


# ==========================================================================
# SECCION 2: HISTORIAL
# ==========================================================================

COLUMNAS_HISTORIAL = {
    "id": "N.",
    "fecha": "Fecha",
    "hora": "Hora",
    "clase_legible": "Clase",
    "confianza": "Confianza",
    "largo_cm": "Alto (cm)",
    "ancho_cm": "Ancho (cm)",
    "peso_esperado_g": "Peso est. (g)",
    "decision": "Decision",
    "motivo_rechazo": "Motivo",
    "version_modelo": "Modelo",
}


def seccion_historial(con):
    encabezado("Historial de detecciones")

    desde_bd, hasta_bd = db.rango_fechas(con)
    if not desde_bd:
        st.info("Todavia no hay detecciones guardadas. Usa la seccion "
                "**Deteccion en vivo** para empezar a registrar.")
        return

    st.sidebar.markdown("**Filtros**")
    desde = st.sidebar.date_input("Desde", value=pd.to_datetime(desde_bd)).isoformat()
    hasta = st.sidebar.date_input("Hasta", value=pd.to_datetime(hasta_bd)).isoformat()

    nombres = ["Todas"] + [CLASES[c]["nombre"] for c in ORDEN_CLASES]
    elegida = st.sidebar.selectbox("Clase", nombres)
    clase = None
    if elegida != "Todas":
        clase = next(c for c in ORDEN_CLASES if CLASES[c]["nombre"] == elegida)

    limite = st.sidebar.slider("Maximo de filas", 25, 1000, 200, 25)

    filas = db.historial_legible(con, limite=limite, desde=desde,
                                 hasta=hasta, clase=clase)
    datos = como_tabla(filas)

    if datos.empty:
        st.info("No hay detecciones con esos filtros.")
        return

    conteo = {}
    for c in ORDEN_CLASES:
        conteo[c] = int((datos["clase_detectada"] == c).sum()) \
            if "clase_detectada" in datos else 0

    tarjetas([
        {"nombre": "Detecciones", "valor": len(datos), "color": AZUL_MARINO,
         "pie": "en el periodo elegido"},
        {"nombre": "Con tapa", "valor": conteo["con_tapa"], "color": COLOR_CON_TAPA},
        {"nombre": "Sin tapa", "valor": conteo["sin_tapa"], "color": COLOR_SIN_TAPA},
        {"nombre": "Lata", "valor": conteo["lata"], "color": COLOR_LATA},
    ])

    visibles = [c for c in COLUMNAS_HISTORIAL if c in datos.columns]
    tabla = datos[visibles].rename(columns=COLUMNAS_HISTORIAL)
    if "Confianza" in tabla.columns:
        tabla["Confianza"] = (tabla["Confianza"] * 100).round(0)

    st.dataframe(
        tabla, use_container_width=True, hide_index=True, height=430,
        column_config={
            "Confianza": st.column_config.ProgressColumn(
                "Confianza", min_value=0.0, max_value=100.0, format="%d%%"),
            "Peso est. (g)": st.column_config.NumberColumn(format="%.1f g"),
            "Alto (cm)": st.column_config.NumberColumn(format="%.1f"),
            "Ancho (cm)": st.column_config.NumberColumn(format="%.1f"),
        },
    )

    col_csv, col_limpiar = st.columns([1, 1])
    with col_csv:
        st.download_button(
            "Descargar como CSV",
            data=tabla.to_csv(index=False).encode("utf-8-sig"),
            file_name="refacil_historial_%s_%s.csv" % (desde, hasta),
            mime="text/csv",
        )
    with col_limpiar:
        if "confirmar_limpiar" not in st.session_state:
            st.session_state.confirmar_limpiar = False

        if not st.session_state.confirmar_limpiar:
            if st.button("Limpiar registros", type="secondary"):
                st.session_state.confirmar_limpiar = True
                st.rerun()
        else:
            st.warning("Se borraran **%d registros**. No se puede deshacer." % len(datos))
            c1, c2 = st.columns(2)
            with c1:
                if st.button("Si, borrar todo", type="primary"):
                    n = db.limpiar_clasificaciones(con)
                    st.session_state.confirmar_limpiar = False
                    st.success("Se eliminaron %d registros." % n)
                    time.sleep(1.5)
                    st.rerun()
            with c2:
                if st.button("Cancelar"):
                    st.session_state.confirmar_limpiar = False
                    st.rerun()


# ==========================================================================
# SECCION 3: RESUMEN
# ==========================================================================

def seccion_resumen(con):
    encabezado("Resumen")

    total = db.resumen_global(con)
    if not total or not total.get("total"):
        st.info("Todavia no hay datos que resumir.")
        return

    peso = total.get("peso_total_g") or 0
    peso_texto = "%.2f kg" % (peso / 1000) if peso >= 1000 else "%.0f g" % peso
    confianza = total.get("confianza_media")

    tarjetas([
        {"nombre": "Total detectado", "valor": total["total"], "color": AZUL_MARINO,
         "pie": "%s a %s" % (total["primera_fecha"], total["ultima_fecha"])},
        {"nombre": "Con tapa", "valor": total.get("con_tapa") or 0,
         "color": COLOR_CON_TAPA},
        {"nombre": "Sin tapa", "valor": total.get("sin_tapa") or 0,
         "color": COLOR_SIN_TAPA},
        {"nombre": "Lata", "valor": total.get("latas") or 0, "color": COLOR_LATA},
        {"nombre": "Confianza media",
         "valor": "%.0f%%" % (confianza * 100) if confianza else "-",
         "color": LIMA},
        {"nombre": "Material acumulado", "valor": peso_texto, "color": LIMA,
         "pie": "peso estimado"},
    ])

    izquierda, derecha = st.columns(2)

    with izquierda:
        st.markdown('<div class="rf-titulo-seccion">Detecciones por clase</div>',
                    unsafe_allow_html=True)
        st.altair_chart(grafico_por_clase(db.conteo_por_clase(con)),
                        use_container_width=True)

    with derecha:
        st.markdown('<div class="rf-titulo-seccion">Detecciones por dia</div>',
                    unsafe_allow_html=True)
        gr = grafico_por_dia(db.serie_diaria(con, dias=14))
        if gr is None:
            st.caption("Sin datos suficientes.")
        else:
            st.altair_chart(gr, use_container_width=True)

    # --- catalogo ---
    st.markdown('<div class="rf-titulo-seccion">Catalogo de formatos</div>',
                unsafe_allow_html=True)
    catalogo = como_tabla(db.listar_catalogo(con))
    if catalogo.empty:
        st.warning("El catalogo esta vacio. Cargalo con:  "
                   "`python cargar_catalogo.py`")
    else:
        columnas = {
            "nombre_formato": "Formato", "tipo_objeto": "Tipo",
            "categoria_tamano": "Tamano", "volumen_ml": "Volumen (ml)",
            "peso_vacio_g": "Peso vacio (g)", "peso_min_g": "Min (g)",
            "peso_max_g": "Max (g)", "alto_cm_min": "Alto min (cm)",
            "alto_cm_max": "Alto max (cm)", "n_muestras": "Muestras",
        }
        visibles = [c for c in columnas if c in catalogo.columns]
        st.dataframe(catalogo[visibles].rename(columns=columnas),
                     use_container_width=True, hide_index=True, height=260)
        st.markdown(
            '<p class="rf-nota">El catalogo relaciona el tamano medido por la '
            'camara con el peso que deberia tener ese envase vacio y limpio. '
            'Es la base de la futura regla de limpieza por peso.</p>',
            unsafe_allow_html=True)

    # --- estado de la base ---
    with st.expander("Estado de la base de datos"):
        conteos = db.estadisticas_bd(con)
        version = db.leer_meta(con, "version_esquema")
        tamano = os.path.getsize(BD) / 1024 if os.path.isfile(BD) else 0

        col_a, col_b, col_c = st.columns(3)
        col_a.metric("Version del esquema", "v%s" % version)
        col_b.metric("Tamano del archivo", "%.0f KB" % tamano)
        col_c.metric("Contenedor", db.leer_meta(con, "id_contenedor_default") or "-")

        st.dataframe(
            pd.DataFrame([{"Tabla": t, "Registros": n} for t, n in conteos.items()]),
            use_container_width=True, hide_index=True)
        st.caption("Archivo: %s" % BD)


# ==========================================================================
# PRINCIPAL
# ==========================================================================

SECCIONES = {
    "Deteccion en vivo": seccion_en_vivo,
    "Historial": seccion_historial,
    "Resumen": seccion_resumen,
}


def main():
    st.set_page_config(page_title="ReFacil", page_icon="♻️", layout="wide")
    st.markdown(CSS, unsafe_allow_html=True)

    if os.path.isfile(LOGO):
        st.sidebar.image(LOGO, use_container_width=True)
    st.sidebar.markdown("---")

    # El menu va en la barra lateral y no en pestanas porque la camara corre
    # en un bucle que bloquea la pagina: con pestanas, las otras dos no
    # alcanzarian a dibujarse mientras el video esta andando.
    seccion = st.sidebar.radio("Seccion", list(SECCIONES), label_visibility="collapsed")
    st.sidebar.markdown("---")

    con = conexion()
    SECCIONES[seccion](con)


if __name__ == "__main__":
    main()
