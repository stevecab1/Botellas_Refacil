# ReFácil v2 — Clasificador Inteligente de Botellas PET

Sistema de visión por computador para la clasificación automática de botellas PET reciclables, desarrollado como proyecto de la asignatura **Gestión de Proyectos de IA** (UCN, 2026-02).

El sistema detecta botellas en tiempo real mediante una cámara, determina si tienen tapa o no, estima sus dimensiones físicas y peso, y registra cada clasificación en una base de datos local.

## Características

- Detección en tiempo real con **YOLOv11n** (2 clases: `con_tapa` / `sin_tapa`)
- Estimación de dimensiones (alto, ancho) calibrada por eje con factores independientes
- Estimación de peso mediante regresión lineal sobre el área y presencia de tapa
- Dashboard interactivo con **Streamlit** (vista en vivo, historial, estadísticas)
- Base de datos **SQLite** con esquema versionado (v4), migraciones automáticas y modo WAL
- Catálogo de 19 formatos comerciales de botellas PET chilenas

## Modelo

| Clase | ID | Descripción |
|-------|-----|-------------|
| `botella_con_tapa` | 0 | Botella PET con tapa |
| `botella_sin_tapa` | 1 | Botella PET sin tapa |

**Métricas (dataset de test):**
- mAP50: **0.997**
- mAP50-95: **0.935**

## Estructura del repositorio

```
ReFacil_v2/
│
├── app/                            # Aplicación principal
│   ├── app_streamlit.py            # Dashboard web (Streamlit)
│   ├── deteccion.py                # Lógica de detección y seguimiento de botellas
│   ├── puente_deteccion.py         # Puente entre detector y base de datos
│   ├── db_refacil.py               # Base de datos SQLite (esquema, migraciones, consultas)
│   ├── cargar_catalogo.py          # Cargador de catálogo de formatos comerciales
│   ├── assets/logo_refacil.png     # Logo del proyecto
│   └── modelo/
│       └── Modelo_botellas_tapa.pt # Modelo YOLO entrenado (2 clases)
│
├── calibracion/                    # Calibración de cámara
│   ├── calibrar_escala.py          # Script interactivo de calibración
│   ├── camara.py                   # Utilidades de cámara
│   ├── captura_peso.py             # Captura de datos para regresión de peso
│   ├── entrenar_regresor.py        # Entrenamiento del modelo de estimación de peso
│   ├── escala.json                 # Parámetros de calibración actuales
│   └── foto_calibracion.jpg        # Foto de referencia de la calibración
│
├── datos/                          # Datos del proyecto
│   ├── catalogo/                   # Datos de formatos comerciales
│   │   ├── Datos Botellas.xlsx     # Catálogo original (Excel)
│   │   └── datos_peso.csv          # Datos capturados para regresión de peso
│   ├── Fotos botellas/             # Fotos de botellas
│   │   ├── Original/               # Fotos tomadas por el equipo
│   │   └── Extraido Roboflow/      # Fotos exportadas de RoboFlow
│   └── Fotos latas/                # Fotos de latas (para escalabilidad futura)
│       ├── Original/               # Fotos tomadas por el equipo
│       └── Extraido Roboflow/      # Fotos exportadas de RoboFlow
│
├── entrenamiento/                  # Pipeline de entrenamiento
│   ├── entrenar.py                 # Script de entrenamiento YOLO
│   ├── split_agrupado.py           # Split por marca (evita data leakage)
│   ├── remapar_2clases.py          # Remapeo de labels a 2 clases
│   ├── remapar_3clases.py          # Remapeo de labels a 3 clases
│   ├── remapar_solo_botellas.py    # Filtro de solo botellas
│   ├── armar_botella_lata.py       # Armador de dataset botella + lata
│   ├── dataset/                    # Dataset listo para entrenar
│   │   ├── data.yaml               # Configuración (2 clases)
│   │   ├── train/                  # 341 imágenes (70%)
│   │   ├── valid/                  # 107 imágenes (20%)
│   │   └── test/                   # 52 imágenes (10%)
│   └── resultados_botellas_v2/     # Resultados del entrenamiento final
│       ├── weights/best.pt         # Mejor modelo
│       ├── results.csv             # Métricas por época
│       ├── confusion_matrix*.png   # Matrices de confusión
│       └── *.png / *.svg           # Curvas de entrenamiento
│
├── Video de prueba.mp4             # Demostración del sistema funcionando
├── requirements.txt                # Dependencias Python
└── README.md
```

## Instalación

```bash
# 1. Clonar el repositorio
git clone https://github.com/stevecab1/Botellas_Refacil.git
cd Botellas_Refacil

# 2. Crear entorno virtual
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # Linux

# 3. Instalar dependencias
pip install -r requirements.txt
```

## Uso

### 1. Calibrar la cámara (primera vez o si cambia la posición)

```bash
cd calibracion
python calibrar_escala.py
```

Se abre la cámara, se hace clic en dos puntos de un objeto de referencia (ej: regla de 20 cm) y se guarda la escala en `escala.json`.

### 2. Cargar el catálogo de formatos (primera vez)

```bash
cd app
python cargar_catalogo.py
```

Carga los 19 formatos comerciales desde `datos/catalogo/Datos Botellas.xlsx` a la base de datos.

### 3. Ejecutar la aplicación

```bash
cd app
streamlit run app_streamlit.py
```

Se abre el dashboard en el navegador con:
- **Detección en vivo**: vista de la cámara con bounding boxes y clasificación
- **Historial**: registro de todas las botellas detectadas
- **Estadísticas**: gráficos de distribución por tipo, formato y peso

## Metodología del dataset

El dataset fue separado con **split agrupado por marca**: todas las fotos de una misma botella física van al mismo split (train, valid o test). Esto evita **data leakage**, ya que fotos de la misma botella en diferentes splits inflarían artificialmente las métricas.

El dataset incluye fotos de latas de aluminio (almacenadas en `datos/Fotos latas/`) para escalabilidad futura del sistema. El modelo actual fue entrenado exclusivamente con botellas PET.

## Stack tecnológico

| Componente | Tecnología |
|------------|------------|
| Detección de objetos | YOLOv11n (Ultralytics) |
| Interfaz web | Streamlit |
| Base de datos | SQLite (WAL mode) |
| Visualización | Altair |
| Estimación de peso | Regresión lineal (scikit-learn) |
| Hardware objetivo | Intel NUC + cámara USB |

## Equipo

- **Stevens Alday** — Desarrollo y captura de datos
- **Daniel Aguilera** — Desarrollo y captura de datos

Proyecto desarrollado para la asignatura Gestión de Proyectos de IA, Universidad Católica del Norte, sede Coquimbo. Docente: Jorge Bekios.

---

*Diciembre 2026*
