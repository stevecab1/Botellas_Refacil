# Ficha técnica del montaje — ReFácil A05

Registro de todo lo medido sobre la cámara nueva y el cajón prototipo.
Última actualización: 23 de noviembre de 2026.

Todo lo que está aquí está **medido**, no sacado de fichas de fabricante,
salvo donde se dice lo contrario.

---

## 1. El montaje

| | |
|---|---|
| Cajón | dos cajas de cartón apiladas y unidas con cinta |
| Entrada | embudo circular impreso en 3D, verde, en la cara frontal izquierda |
| Cámara | pegada con cinta sobre la tapa superior, apuntando hacia abajo |
| Pala | canal en U amarillo, **40 cm de largo × 15,5 cm de ancho** |
| Profundidad del canal | **~8,8 cm** (deducida, ver §5) |
| Distancia cámara → fondo de la pala | **44 cm ± 2** |
| Iluminación | luz natural que entra por los agujeros del cartón. **Sin control.** |

La pala sobresale unos 3 cm por el lado derecho del cajón.

Las medidas de la pala son las que tomó el equipo con regla. El archivo
`Datos Botellas.xlsx` llegó a tener una hoja «Pala» que decía 15,0 × 21,0 cm;
estaba equivocada y se eliminó.

---

## 2. La cámara

Vendida como "Cámara Web PC02 4K 60FPS". Aparece bajo varias marcas con el
mismo hardware: AurPai, Belug, Campark, NewEye.

### Lo que dice el fabricante

| | |
|---|---|
| Campo de visión | 79° |
| Distancia focal | ~4,27 mm |
| Apertura | f/1,8 |
| Enfoque | autofocus PDAF/CDAF |
| Conexión | USB-A |
| Resolución | "4K 60 fps" |

### Lo que se midió

**El "4K 60 fps" es falso.** El tope real es 15 fps en todo lo que supere
1280×960:

| resolución | forma | fps reales |
|---|---|---|
| 640×480 | 4:3 | 15 |
| 800×600 | 4:3 | 10 |
| 1280×720 | 16:9 | 10 |
| 1280×960 | 4:3 | **22** |
| **1920×1080** | 16:9 | **15** ← elegida |
| 2560×1440 | 16:9 | 15 |
| 3840×2160 | 16:9 | 15 |

**Los modos 4:3 recortan el sensor a lo ancho.** Se ve menos escena, no la
misma escena más pequeña. Por eso la botella no cabía con la configuración
antigua.

1080p y 4K dan los mismos 15 fps, lo que indica que el 1080p es el 4K
reducido: mismo flujo, menos datos que mover.

**Campo de visión real**, calculado desde la escala medida y los 44 cm:

| | medido | declarado |
|---|---|---|
| horizontal | 65,8° | — |
| vertical | 40,0° | — |
| diagonal | **73,2°** | 79° |

Los 79° están exagerados. La otra posibilidad es que la distancia real sea
39,6 cm en vez de 44.

### Controles que responden

Probado escribiendo un valor y volviéndolo a leer, no fiándose del `set()`.

| control | ¿se puede fijar? |
|---|---|
| enfoque automático (apagarlo) | **sí** |
| foco manual | **sí** |
| exposición automática | no (devuelve −1) |
| exposición manual | **sí** |
| balance de blancos automático | **sí** |
| ganancia | sí |
| temperatura de color | no |
| brillo, contraste, saturación | no |
| zoom | no |

Que el foco y la exposición se puedan clavar es lo que hace viable medir
con esta cámara.

### Configuración de trabajo

```
backend      DirectShow          (Media Foundation revienta con este modelo)
formato      MJPG                (hay que FORZARLO, no viene por defecto)
resolución   1920 x 1080
fps          15
cámara       índice 0
foco         100 (clavado, autofoco apagado)
```

Media Foundation produce un error interno de OpenCV
(`_step >= minstep` en `cv::Mat::Mat`) al leer un cuadro. Es un fallo
conocido del backend, no de la cámara.

---

## 3. La escala

Medida con una regla metálica de 30 cm apoyada en el fondo de la pala.

| | |
|---|---|
| **1 píxel** | **0,029484 cm** |
| **1 cm** | **33,92 píxeles** |
| El cuadro abarca | **56,6 × 31,8 cm** |

Medida el 24 de noviembre, después de volver a fijar la cámara. Verificada:
los dos puntos marcados cayeron exactamente sobre el 0 y el 20 de la regla.

**Es la segunda calibración independiente y coincide con la primera dentro
del 0,7%** (33,70 contra 33,92 px/cm), con otra regla, otro día y la cámara
vuelta a montar. Eso confirma las dos.

Archivo: `2_CALIBRACION/escala.json`

**Esta escala vale en el fondo de la pala.** Cualquier cosa más alta se ve
más grande (ver §5).

### Qué cabe

- Botella más larga del catálogo: ~36 cm, en un cuadro de 57 cm
- Botella más gruesa: 11 cm, en un cuadro de 32 cm

Sobra espacio. Incluso las de 2,5 L y 3 L entrarían.

Como consecuencia, **la botella ocupa como mucho el 60% del ancho y el 34%
del alto**. Hay mucho píxel desperdiciado: recortar el cuadro antes de
pasarlo al modelo ahorra trabajo sin perder nada.

---

## 4. La inclinación de la pala (resuelta)

Con el montaje anterior había un desnivel que sí importaba. Al volver a
fijar la cámara el 24 de noviembre se redujo a algo despreciable. Queda el
registro de las dos mediciones.

### Montaje anterior (23 de noviembre)

Medido por dos caminos independientes.

**Con la regla**, en tres posiciones (`2_CALIBRACION/distorsion.json`):

| posición | centro en x | largo medido |
|---|---|---|
| izquierda | 729 | 1026,0 px |
| centro | 848 | 1012,0 px |
| derecha | 972 | 1002,0 px |

**Con el ancho aparente de la pala**, a lo largo de toda la foto:

```
en x=300   ->  739 px  (22,0 cm)
en x=1600  ->  670 px  (19,9 cm)
```

La pala se ve **10,3% más ancha en la izquierda**, midiendo lo mismo en
ambos sitios.

**Conclusión:** el extremo izquierdo está unos 4,5 cm más cerca de la
cámara que el derecho. Son unos **7° de desnivel**.

### Al volver a fijar la cámara (24 de noviembre) dejó de importar

Se repitió la prueba de la regla con el montaje nuevo:

| posición | centro en x | largo medido |
|---|---|---|
| izquierda | 702 | 673,71 px |
| centro | 1064 | 676,54 px |
| derecha | 1347 | 684,32 px |

```
                        montaje viejo   montaje nuevo
recorrido cubierto         7,2 cm         19,0 cm
variación medida           2,37 %          1,56 %
gradiente             0,00975 %/px    0,00243 %/px
sentido               izquierda mayor  derecha mayor
```

**El gradiente es 4 veces menor.** Además el sentido se invirtió, lo que
confirma que el desnivel es del montaje y no del lente.

La prueba nueva también es más confiable: las tres posiciones cubrieron 19 cm
en vez de 7,2, porque una regla de 20 cm tiene espacio para moverse dentro de
una pala de 40 y una de 30 cm no lo tenía.

### Conclusión: no hace falta corregir

Llevado a la zona donde caen las botellas (~800 px de recorrido):

| | montaje viejo | montaje nuevo |
|---|---|---|
| variación de escala | 7,8 % | **1,9 %** |
| presupuesto del programa | ±15 % | ±15 % |

Con 1,9% sobre un margen de 15%, **el gradiente deja de ser un problema**. Se
descarta la corrección por posición: una escala única sirve.

Un problema menos en el programa, que además es un problema menos para la
Raspberry.

La corrección por posición que se había ajustado para el montaje anterior
(`0,02992547 + 0,0000028787·(x−960)`) queda **descartada**: ya no aplica y ya
no hace falta.

Se trabaja con **una sola escala** para todo el cuadro:

```
cm_por_px = 0,029484     (cámara 0, 1920x1080, foco 100)
```

---

## 5. La altura infla las medidas

La escala vale en el fondo de la pala. La botella está acostada, así que su
parte más ancha queda a medio diámetro de altura, más cerca de la cámara, y
se ve más grande.

| botella | diámetro aparente | real | error |
|---|---|---|---|
| Pepsi 250 | 6,79 cm | 6,30 | +7,7% |
| Vital 600 | 8,20 cm | 7,50 | +9,3% |
| Gatorade 1000 | 10,40 cm | 9,30 | +11,8% |
| Coca-Cola 1500 | 12,18 cm | 10,70 | +13,8% |
| Whatts 1500 | 12,57 cm | 11,00 | +14,3% |

En área eso es entre **+16% y +31%**.

### Corrección exacta

```
D_real = 44 · W_aparente / (44 + W_aparente / 2)
L_real = L_aparente · (44 − D_real / 2) / 44
```

Se despeja sin medir nada más. Verificada con valores sintéticos: devuelve
el valor exacto.

Este mismo efecto explica por qué la pala, que mide 40 cm, aparenta 50 en
la foto: su borde superior está más alto que el fondo donde se apoyó la
regla. De ahí sale la profundidad del canal: **8,8 cm**, coherente con una
pala que recibe botellas de hasta 11 cm.

**Para el catálogo da igual**, porque se cancela: todo se mide con la misma
geometría. **Para el informe sí importa**, porque si no se corrige dirías
que una Coca-Cola 1,5 L mide 12,2 cm de diámetro cuando mide 10,7.

---

## 6. Problemas conocidos

### La detección de la pala por color ya no funciona

El programa anterior encontraba la pala filtrando amarillo
(`h 16-40, s≥80, v≥60`). En el cajón **marca el 65% de la imagen** y la
"pala" detectada es el cuadro entero.

Dos causas, medidas sobre la foto:

| zona | H | S | V |
|---|---|---|---|
| Pala, centro | 33 | **42** | 188 |
| Pala, bordes | 27–36 | 90–129 | 196 |
| Cartón | **26** | 65 | 94 |

El centro de la pala tiene saturación 42, por debajo del mínimo de 80: la
luz la quema y la deja casi blanca. Y el cartón tiene tono 26, dentro del
rango del amarillo.

No hay umbral de saturación que los separe. Se probaron ocho.

**Decisión tomada:** detectar la botella directamente, sin usar la pala
como referencia. La cámara está fija, así que la escala es una constante y
no hace falta recalcularla en cada foto.

### La iluminación no está controlada

Luz natural entrando por los agujeros del cartón, junto a ventanales
grandes. Cambia con la hora y con el clima.

Es el riesgo principal del proyecto: si el dataset se captura en una sola
sesión, el clasificador aprende esa luz y falla con otra.

### El catálogo antiguo no sirve

Las áreas del catálogo de las 779 fotos están medidas a 75 cm de
distancia. A 44 cm la perspectiva infla entre 16% y 31% según el tamaño de
la botella, y la diferencia entre la más chica y la más grande pasó de
6,9% a 12,6%. No es transferible: hay que rehacerlo completo.

### El montaje es provisorio

La cámara va pegada con cinta y el hardware final queda fuera del alcance
del equipo. Un movimiento de milímetros no afecta (1 mm = 0,45% de error en
área, contra un margen de ±15%); a partir de un par de centímetros habría
que recalibrar.

---

## 7. Decisiones tomadas

| decisión | por qué |
|---|---|
| Nomenclatura igual que antes | `botella_<marca>_<ml>_<gramos>_<limpia>_<tapa>_<num>` ya está rodada y los programas la leen |
| El programa arma los nombres, no la persona | en el dataset anterior dos grupos quedaron mal rotulados por escribirlos a mano |
| Capturar también botellas **sucias** | el dataset anterior no tenía ninguna; sin ellas el sistema solo puede pesar la suciedad, no verla |
| Capturar a 1920×1080 | es la resolución más chica que da el campo de visión completo |
| Procesar el modelo a 480 px | el detector está entrenado ahí; a 1920 el mismo cálculo cuesta 14× más |
| Detectar la botella directamente | la detección de la pala por color ya no funciona, y con cámara fija no hace falta |
| Trabajar en píxeles | el guardia de ±15% y la fórmula de respaldo funcionan igual; los cm son solo para el informe |
| Corregir inclinación y altura por software | el montaje no se puede arreglar y va a cambiar igual |
| DirectShow + MJPG forzado | el otro backend revienta y el formato por defecto es más lento |

---

## 8. Pendiente

| | bloqueado por |
|---|---|
| Luces | esperando conseguirlas |
| Captura del dataset | las luces |
| Test de repetibilidad | las luces (hay que repetirlo si cambia la iluminación) |
| Coeficiente fino de inclinación | nada — se puede medir ya con un objeto corto |
| Corrección de distorsión del lente | sin medir; la prueba de la regla no alcanzó a separarla de la inclinación |

Los pesos **ya están tomados**: `Datos Botellas.xlsx` tiene los 29 formatos
con balanza, con y sin tapa. No hay que pesar nada más, salvo las botellas
sucias, que hay que pesar una por una al fotografiarlas.

---

## 9. Dónde está cada cosa

```
Camara Nueva 4K\
├── FICHA_TECNICA.md          este archivo
├── Datos Botellas.xlsx       pesos de balanza, 29 formatos  <- la fuente
├── 1_DIAGNOSTICO\
│   ├── informe_camara.json   resoluciones, fps y controles medidos
│   └── muestras\             una foto por resolución
├── 2_CALIBRACION\
│   ├── escala.json           0,029484 cm/px, foco 100, cámara 0
│   ├── distorsion.json       las tres medidas de la regla
│   ├── foto_calibracion.jpg
│   └── distorsion_*.jpg
├── 3_CAPTURA\
│   ├── tomar_fotos.py        captura del dataset
│   ├── botellas.json         los 29 formatos, generado desde el Excel
│   └── sesion_*\             las fotos, cuando se capturen
├── 4_ETIQUETADO\             vacío
└── 5_PROGRAMA\               vacío
```

### Los dos catálogos

Conviene no confundirlos, porque la palabra «catálogo» se usa para dos cosas:

| | qué es | ¿cambia con la cámara? |
|---|---|---|
| **Pesos** | marca → gramos de la botella vacía, con balanza | **no**, es física |
| **Medidas** | marca → tamaño en píxeles visto por esta cámara | **sí**, hay que rehacerlo |

El de pesos es `Datos Botellas.xlsx` y ya está. El de medidas se construirá a
partir de las fotos nuevas.

Al reconocer una botella se usan los dos: el de medidas comprueba que el
tamaño calce (±15%) antes de fiarse del formato, y el de pesos da el número
contra el que se compara la balanza.

El sistema anterior, que funciona, sigue intacto en
`Fotos y Entrenamiento\1_PROGRAMA\`.
