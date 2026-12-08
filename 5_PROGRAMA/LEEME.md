# 5 — Programa del detector

Entrena el detector de botellas (con tapa / sin tapa) en **6 pasos**. Cada
paso es un archivo y se corre por separado desde la terminal de VS Code, así
puedes revisar el resultado de uno antes de pasar al siguiente.

```
preparar.py          1. ordena los datos                        segundos
entrenar_puente.py   2. entrena el detector puente               ~30-60 min
propagar.py          3. el puente etiqueta las fotos que faltan  ~2 min
split.py             4. reparte train / val / test por formatos  segundos
entrenar_final.py    5. entrena el detector final                1-3 horas
validar.py           6. la nota de verdad (test + control)       ~2 min
```

Los otros archivos no se corren, los usan los pasos:

| archivo | qué tiene |
|---|---|
| `config.py` | **todo lo ajustable**: rutas, épocas, tamaño, augmentation, proporciones del split |
| `datos.py` | leer los exports de Roboflow, copiar fotos, dibujar cajas, entrenar |
| `nombres.py` | leer el nombre de archivo (formato, peso, tapa…) |

---

## Antes de empezar (una sola vez)

1. Corre **`3_CAPTURA\RENOMBRAR.bat`** (corrige el nombre de la sanluis _025).
2. Abre la carpeta `5_PROGRAMA` en VS Code y abre la terminal
   (**Terminal → New Terminal**). Debe decir que estás en `...\5_PROGRAMA>`.
3. Prueba que Python y la librería estén:

```powershell
& "..\..\Fotos y Entrenamiento\.venv\Scripts\python.exe" -c "import ultralytics; print(ultralytics.__version__)"
```

Debe imprimir un número (8.4.x). Esa línea larga es "usa el Python del
entorno donde ya está todo instalado". Para no escribirla cada vez:

```powershell
$py = "..\..\Fotos y Entrenamiento\.venv\Scripts\python.exe"
```

Desde ahí, cada paso es `& $py <archivo>.py`. (Si cierras la terminal hay
que volver a definir `$py`.)

---

## Los pasos

### 1 · Preparar
```powershell
& $py preparar.py
```
Revisa la tabla: cuántas a mano y cuántas faltan por formato. Si dice
**OJO**, para y avísame.

### 2 · Detector puente
```powershell
& $py entrenar_puente.py --epocas 3
```
Primero esto, **3 épocas** (un par de minutos): es solo para confirmar que
todo corre en tu PC. La nota va a salir mala, es normal. Si no hubo errores:

```powershell
& $py entrenar_puente.py
```
Esta es la de verdad. Debería quedar **mAP50 sobre 0.9**.

### 3 · Propagar
```powershell
& $py propagar.py
```
**Abre `trabajo\3_hoja_propagadas.jpg`** y recórrela entera: cada caja tiene
que envolver justo la botella. Mira también la carpeta `trabajo\revisar`
(las que el programa no se atrevió a aceptar). Esas quedan fuera.

### 4 · Split
```powershell
& $py split.py
```
Te muestra qué formatos quedaron en validación y en prueba. Siempre sale el
mismo reparto (semilla fija).

### 5 · Detector final
```powershell
& $py entrenar_final.py
```
El largo. Puedes dejarlo corriendo; para solo si en 30 épocas no mejora.

### 6 · Validar
```powershell
& $py validar.py
```
Imprime la tabla de resultados y deja las hojas `trabajo\6_hoja_test.jpg` y
`trabajo\6_hoja_control.jpg` (borde rojo = falló).

---

## Qué mide cada número

| número | qué significa |
|---|---|
| **detecta** | % de fotos donde encontró la botella con la caja bien puesta (se superpone ≥50% con la real) |
| **tapa** | % de fotos donde además acertó con tapa / sin tapa. **Es la nota principal** |
| **IoU** | qué tan justa es la caja: 1 = idéntica a la dibujada a mano |
| **mAP50** | la métrica estándar de YOLO, para el informe |
| **ms/foto** | cuánto tarda en este PC. La Raspberry será más lenta |

**TEST** = formatos del catálogo que el modelo no vio.
**CONTROL** = las 3 botellas nuevas. Es lo más parecido a la realidad
(la mayoría de las botellas en producción serán desconocidas).

---

## Lo que queda en `trabajo\`

```
trabajo\
├── a_mano\            las etiquetadas a mano, con su nombre original
├── faltan\            las sin etiqueta
├── propagadas\        las que etiquetó el puente y pasaron la guardia
├── revisar\           las dudosas, con la caja dibujada
├── control\           las 28 de control en formato YOLO
├── dataset_final\     train / val / test + data.yaml
├── puente\            puente.pt y sus gráficos
├── final\             detector_final.pt  ← EL MODELO
└── 1_..6_*.json       el resumen de cada paso
```

Se puede borrar `trabajo\` entero y volver a empezar desde el paso 1: nada
de lo original (fotos, exports) se toca.

---

## Si algo falla

- **"No module named ultralytics"** → no estás usando el Python del
  entorno: usa `& $py ...` y no `python ...`.
- **Se queda pegado al empezar a entrenar** o error de memoria → en
  `config.py` baja `WORKERS = 0` y/o `BATCH = 4`.
- **La primera vez descarga `yolo11n.pt`** (5 MB) de internet. Es normal.
- Cualquier otra cosa: copia el error y me lo pasas.
