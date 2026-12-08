# -*- coding: utf-8 -*-
"""
app_streamlit.py  -  Dashboard ReFácil
======================================
Interfaz web para visualizar la detección de botellas PET en tiempo real.
Reutiliza deteccion.py (Detector + SeguidorBotella) tal cual.

Cómo ejecutar:
  cd 6_TIEMPO_REAL
  streamlit run app_streamlit.py

Opciones:
  En la barra lateral se puede ajustar la confianza mínima y la cámara.
"""
import json
import os
import time

import cv2
import numpy as np
import streamlit as st

import deteccion

# ── Rutas ──────────────────────────────────────────────
AQUI = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.dirname(AQUI)
ESCALA = os.path.join(BASE, "2_CALIBRACION", "escala.json")
MODELO = os.path.join(BASE, "5_PROGRAMA", "trabajo", "final", "detector_final.pt")

VERDE = (60, 200, 60)
NARANJO = (40, 140, 255)


# ── Configuración de página ───────────────────────────
st.set_page_config(
    page_title="ReFácil - Detector de Botellas",
    page_icon="♻️",
    layout="wide",
)


# ── Funciones auxiliares ──────────────────────────────
def cargar_escala():
    """Lee escala.json si existe."""
    if os.path.exists(ESCALA):
        with open(ESCALA) as f:
            return json.load(f)
    return {}


def dibujar_cajas(frame, dets):
    """Dibuja las detecciones sobre el frame (BGR -> RGB para Streamlit)."""
    for d in dets[:3]:  # máximo 3 cajas visibles
        x1, y1, x2, y2 = d["caja"]
        col = VERDE if d["clase"] == 0 else NARANJO
        cv2.rectangle(frame, (x1, y1), (x2, y2), col, 3)
        texto = f'{d["etiqueta"]} {d["conf"]:.0%}'
        cv2.putText(frame, texto, (x1 + 4, max(y1 - 10, 30)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.9, col, 2)
    return cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)


# ── Estado de sesión ──────────────────────────────────
if "historial" not in st.session_state:
    st.session_state.historial = []  # lista de veredictos


# ── Sidebar ───────────────────────────────────────────
st.sidebar.title("⚙️ Configuración")
conf_min = st.sidebar.slider("Confianza mínima", 0.1, 0.9, 0.4, 0.05)
cam_idx = st.sidebar.number_input("Índice de cámara", 0, 10, 0, step=1)
ejecutar = st.sidebar.toggle("▶️ Cámara activa", value=False)

st.sidebar.markdown("---")
st.sidebar.markdown("**ReFácil** — Grupo A05")
st.sidebar.markdown("GPIA · UCN 2026-02")


# ── Layout principal (video arriba a ancho completo, info abajo) ──
st.title("♻️ ReFácil — Detector de Botellas PET")

st.subheader("📹 Feed en vivo")
placeholder_video = st.empty()

# Info en columnas debajo del video
col_veredicto, col_metricas = st.columns([1, 1])

with col_veredicto:
    st.subheader("📊 Último veredicto")
    placeholder_veredicto = st.empty()

with col_metricas:
    st.subheader("📈 Resumen")
    placeholder_metricas = st.empty()

st.subheader("📋 Historial de detecciones")
placeholder_tabla = st.empty()


# ── Mostrar métricas acumuladas ───────────────────────
def mostrar_metricas():
    h = st.session_state.historial
    total = len(h)
    con_tapa = sum(1 for v in h if v["clase"] == 0)
    sin_tapa = total - con_tapa
    peso_total = sum(v.get("peso_g", 0) or 0 for v in h)

    with placeholder_metricas.container():
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Total", total)
        m2.metric("Con tapa", con_tapa)
        m3.metric("Sin tapa", sin_tapa)
        m4.metric("Peso total", f"{peso_total:.0f} g")


def mostrar_tabla():
    h = st.session_state.historial
    if not h:
        placeholder_tabla.info("Aún no hay detecciones.")
        return
    import pandas as pd
    df = pd.DataFrame(h[::-1])  # más reciente arriba
    cols_mostrar = ["etiqueta", "confianza", "largo_cm", "ancho_cm", "peso_g"]
    cols_disponibles = [c for c in cols_mostrar if c in df.columns]
    placeholder_tabla.dataframe(df[cols_disponibles], use_container_width=True,
                                 hide_index=True)


def mostrar_veredicto(v):
    with placeholder_veredicto.container():
        color = "green" if v["clase"] == 0 else "orange"
        st.markdown(f'### :{color}[{v["etiqueta"]}]')
        c1, c2 = st.columns(2)
        c1.metric("Confianza", f'{v["confianza"]:.0%}')
        if v.get("peso_g"):
            c2.metric("Peso estimado", f'{v["peso_g"]} g')
        if v.get("largo_cm"):
            st.caption(f'Dimensiones: {v["largo_cm"]} × {v.get("ancho_cm", "?")} cm')


# ── Bucle principal ───────────────────────────────────
if not ejecutar:
    placeholder_video.info(
        "Activa la cámara desde la barra lateral para comenzar la detección."
    )
    mostrar_metricas()
    mostrar_tabla()
    st.stop()

# Verificar modelo
if not os.path.exists(MODELO):
    st.error(f"No se encontró el modelo en:\n`{MODELO}`")
    st.stop()

# Cargar modelo y calibración
cfg = cargar_escala()
cm_px = cfg.get("cm_por_px")
factor = cfg.get("factor_correccion", 1.0)

det = deteccion.Detector(MODELO, conf=conf_min)
seg = deteccion.SeguidorBotella(cm_por_px=cm_px, factor_correccion=factor)

cap = cv2.VideoCapture(cam_idx)
if not cap.isOpened():
    st.error(f"No se pudo abrir la cámara {cam_idx}.")
    st.stop()

st.sidebar.success(f"Cámara {cam_idx} conectada")

try:
    while ejecutar:
        ok, frame = cap.read()
        if not ok:
            time.sleep(0.05)
            continue

        # Detectar
        dets = det.detectar(frame)
        v = seg.feed(dets[0] if dets else None)

        # Nuevo veredicto
        if v:
            st.session_state.historial.append(v)
            mostrar_veredicto(v)
            mostrar_tabla()
            mostrar_metricas()

        # Mostrar frame
        frame_rgb = dibujar_cajas(frame.copy(), dets[:1])
        placeholder_video.image(frame_rgb, channels="RGB", use_container_width=True)

        time.sleep(0.05)  # ~20 fps máximo

finally:
    cap.release()
