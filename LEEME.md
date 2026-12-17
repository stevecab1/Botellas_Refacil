# ReFacil v2 — Detector de Botellas y Latas

Estructura limpia del proyecto de detección para el contenedor ReFácil.

## Estructura

```
ReFacil_v2/
├── app/                      ← Aplicación de tiempo real (Streamlit)
│   ├── app_streamlit.py      ← Dashboard web
│   ├── deteccion.py          ← Lógica de detección YOLO
│   ├── camara.py             ← Captura de cámara
│   ├── db_refacil.py         ← Base de datos SQLite
│   ├── puente_deteccion.py   ← Puente detector → BD
│   ├── tiempo_real.py        ← Bucle de detección
│   ├── captura_peso.py       ← Captura de datos de peso
│   ├── entrenar_regresor.py  ← Entrenamiento regresión peso
│   ├── veredictos.csv        ← Reglas de veredicto
│   ├── TIEMPO_REAL.bat       ← Lanzador Windows
│   └── modelo/               ← Modelo .pt entrenado (poner aquí)
│
├── calibracion/              ← Calibración de cámara
│   ├── escala.json           ← Parámetros actuales (cm_por_px, factor)
│   └── calibrar_escala.py    ← Script de calibración
│
├── datos/                    ← Datos y fotos
│   ├── catalogo/             ← Excel de formatos + CSV de pesos
│   └── roboflow_export/      ← ZIP original de RoboFlow (respaldo)
│
├── entrenamiento/            ← Todo lo del entrenamiento YOLO
│   ├── dataset/              ← Dataset separado (train/valid/test)
│   │   ├── data.yaml         ← Configuración YOLO
│   │   ├── train/            ← 341 imgs (70%)
│   │   ├── valid/            ← 107 imgs (20%)
│   │   └── test/             ← 52 imgs (10%)
│   ├── split_agrupado.py     ← Script de separación por objeto físico
│   ├── config.py             ← Configuración de entrenamiento
│   └── entrenar.py           ← Script de entrenamiento
│
├── requirements.txt
└── LEEME.md
```

## Modelo: 4 clases

| Clase | ID | Descripción |
|-------|-----|------------|
| botella_con_tapa | 0 | Botella PET con tapa |
| botella_sin_tapa | 1 | Botella PET sin tapa |
| lata_deformada | 2 | Lata de aluminio deformada |
| lata_normal | 3 | Lata de aluminio en buen estado |

## Split agrupado

El dataset está separado por **objeto físico**: todas las fotos de la misma
botella/lata van al mismo split. Esto evita data leakage.

- **Train**: 341 imgs, 30 grupos
- **Valid**: 107 imgs, 8 grupos
- **Test**: 52 imgs, 5 grupos
