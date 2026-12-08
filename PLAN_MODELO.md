# Plan del modelo nuevo — ReFácil A05

Escrito el 23 de noviembre de 2026, para la captura del 24.

Punto de partida: **no hay modelo**. Todo se rehace con la cámara nueva, el
cajón y las luces. Lo anterior sirve como experiencia, no como código.

---

## 0. La prueba que hay que hacer ANTES de capturar nada

**Quince minutos que pueden ahorrar un día entero.**

Ensucia cinco botellas de formas distintas, mételas al cajón, fotografíalas
con `TOMAR_FOTOS.bat` y después **mira las fotos en el computador**.

La pregunta es una sola:

> ¿Se nota que están sucias mirando solo la foto?

Si tú no distingues una botella sucia de una limpia en la foto, **el modelo
tampoco va a poder**. No hay entrenamiento que arregle información que no
está en la imagen.

Si la respuesta es no, hay que arreglar el montaje antes de capturar —
probablemente la luz (ver §7) — no seguir adelante y descubrirlo después de
mil fotos.

Esto es lo primero de mañana, antes que cualquier otra cosa.

---

## 1. Qué significa «sucia»

Ahora mismo está sin definir, y es la decisión que más condiciona todo lo
demás. «Sucia» no es una cosa, son varias:

| tipo | ejemplo |
|---|---|
| líquido con color | resto de bebida, jugo |
| líquido transparente | agua, restos de lavado |
| residuo seco | película azucarada pegada, manchas |
| sólidos | arena, tierra, papeles, colillas |
| biológico | moho, hongos |
| ajeno al envase | etiqueta rota, envoltorio dentro |

**Esto lo tiene que definir Javier, no el equipo.** La pregunta concreta
para él: *¿qué hace que ReFácil rechace un envase?* Lo que él rechace es lo
que el modelo tiene que aprender a ver. Si el equipo lo decide por su cuenta,
el modelo puede terminar entrenado para detectar algo que a la empresa no le
importa.

Mientras llega esa respuesta, conviene capturar **variedad**: los seis tipos
de arriba. Es más fácil descartar después que volver a fotografiar.

---

## 2. Por qué hacen falta los dos criterios

Cada uno ve cosas que el otro no puede:

| suciedad | la ve la cámara | la ve la balanza |
|---|---|---|
| líquido transparente | difícil | **sí** |
| líquido con color | **sí** | sí |
| residuo seco pegado | **sí** | no (no pesa) |
| arena, tierra | sí | sí |
| mancha, película | **sí** | no |
| moho | **sí** | casi no |

La balanza atrapa lo que pesa aunque no se vea. La cámara atrapa lo que se ve
aunque no pese. Por eso el multicriterio tiene sentido: **no son dos opiniones
sobre lo mismo, son dos sentidos distintos.**

Hay una tercera razón, menos obvia: **la balanza necesita saber qué botella
es.** Para saber si pesa de más hay que conocer su peso vacío, y eso depende
de reconocer el formato. Si el formato se reconoce mal, el criterio del peso
queda inservible. La visión, en cambio, mira la botella y opina sin importar
si la reconoce. **Cubre el caso en que el formato es desconocido**, que en la
realidad va a ser la mayoría.

### Cómo se combinan

**Regla propuesta: si cualquiera de los dos dice sucia, es sucia.** Un OR, no
un AND.

Es lo correcto porque son complementarios: pedir que los dos coincidan haría
que una mancha seca (que no pesa) pase como limpia.

El costo es que las falsas alarmas se suman. Si la visión se equivoca un 3% y
el peso un 2%, el conjunto se equivoca cerca de un 5%.

**Esto hay que preguntárselo a Javier también:** ¿qué es peor, mandar a lavar
una botella que estaba limpia, o dejar pasar una sucia al lote de reciclaje?
Si lo segundo es peor, el OR es correcto. Si molesta más lo primero, habría
que exigir que los dos coincidan y aceptar que se escapan las manchas secas.

Y el programa tiene que **decir cuál de los dos criterios disparó**. Si manda
a rechazo, el operador necesita saber si fue por peso o por vista.

---

## 3. Cuántos modelos, y por qué

### Lo que se propone

| modelo | qué hace | clases |
|---|---|---|
| **Detector** | encuentra la botella, dice si tiene tapa **y si se ve sucia** | 4 |
| **Clasificador de formato** | cuál de los 29 formatos es | 29 |

Dos modelos, no tres.

Las cuatro clases del detector son las combinaciones:
`con_tapa_limpia`, `con_tapa_sucia`, `sin_tapa_limpia`, `sin_tapa_sucia`.

**Pasar de 2 a 4 clases en el detector no cuesta absolutamente nada.** Es el
mismo modelo, el mismo tamaño y el mismo tiempo: YOLO ya predice una clase por
caja. Es la forma más barata de agregar la visión de suciedad.

### El tercer modelo, solo si hace falta

Hay un riesgo real: el detector trabaja sobre la imagen reducida a 480 px de
ancho. Ahí la botella ocupa unos 250×90 píxeles, y una mancha de unos
milímetros queda en dos o tres píxeles. **Puede que no la vea.**

Si pasa eso, la solución es un clasificador aparte que trabaje sobre el
**recorte de la botella a resolución completa**, donde la mancha sí se ve.

Pero eso se decide **con datos, no antes**: primero se entrena el detector de
4 clases, se mide cuánto acierta en suciedad, y solo si falla se agrega el
tercer modelo. No construir lo que quizá no haga falta.

---

## 4. Plan de captura

### El error que no hay que repetir

En el dataset anterior se fotografió **una sola botella física por formato**.
Las fotos de prueba eran de la *misma* botella en otra posición. El 94,8% de
acierto medía que el modelo reconocía esa botella otra vez, no que reconocería
otra Coca-Cola 1,5 L distinta.

**Con la suciedad ese error sería mucho peor.** Si se ensucia una botella de
una forma y se le sacan quince fotos, el modelo aprende *esa mancha en esa
botella*, y no sirve para nada más.

> **Para la suciedad, la variedad importa más que la cantidad.**
> Mejor 5 fotos de 20 suciedades distintas que 50 fotos de una.

### Orden y cantidades

**Fase 0 — la prueba de §0.** 5 botellas sucias, mirar las fotos. 15 min.

**Fase 1 — limpias.** 29 formatos × 2 estados de tapa × 8 fotos ≈ **460 fotos**.

Entre foto y foto, mover un poco la botella: rodarla, correrla a lo largo de
la pala, cambiarla de punta. Eso es lo que enseña al detector a encontrarla
caiga donde caiga, y de paso cubre el gradiente de inclinación.

**Fase 2 — sucias.** Lo importante del día.

No hace falta cubrir los 29 formatos. Con 10 o 12 formatos basta, siempre que
la **suciedad** varíe:

| variar | cómo |
|---|---|
| tipo | líquido de color, líquido claro, residuo seco, arena, mezcla |
| cantidad | un resto mínimo, medio dedo, bastante |
| posición | en el fondo, pegado a la pared, repartido |
| botella | no repetir siempre la misma |

Unas 12 combinaciones × 8 fotos ≈ **100 fotos**, más si da el tiempo.

### Tiempo estimado

Unos 2,5 minutos por grupo contando armar la botella y cerrar el cajón. Las
fases 1 y 2 juntas son **4 a 5 horas**. Si el día no da, recortar la fase 1
(bajar a 6 fotos por grupo) antes que la fase 2.

### Lo que NO hay que cambiar durante la captura

Desde la primera foto hasta la última: **cámara, cajón, pala y luces
quietos**. Si se mueven a mitad, el dataset queda partido en dos mundos y
hay que recapturar.

---

## 5. El etiquetado

Para el **detector** hacen falta cajas dibujadas a mano, como la vez anterior.

La buena noticia: no hay que dibujar las 560. Se repite el truco que funcionó:
se etiquetan a mano unas **150** (bien repartidas entre formatos, estados de
tapa y limpia/sucia), se entrena un detector puente con esas, y ese detector
propaga las cajas a las demás. La vez pasada propagó 621 fotos sin fallar
ninguna.

Son unos 25 minutos de trabajo en Roboflow.

**La suciedad no agrega trabajo de etiquetado**: va en el nombre del archivo,
que el programa de captura ya escribe solo.

Y conviene aprovechar que Roboflow puede **pre-anotar** con un modelo ya
entrenado: en vez de dibujar desde cero, corregir lo que salga mal.

---

## 6. La Raspberry

Medido en este contenedor (2 CPU). La Raspberry será 2 a 4 veces más lenta:

| paso | aquí | estimado en Pi |
|---|---|---|
| detector a 320 px | 17 ms | 35–70 ms |
| detector a 416 px | 24 ms | 50–95 ms |
| **detector a 480 px** | **30 ms** | **60–120 ms** |
| detector a 640 px | 60 ms | 120–240 ms |
| clasificador de formato (128 px) | 9 ms | 20–35 ms |
| un clasificador más (224 px) | 8 ms | 20–35 ms |

Total con dos modelos a 480 px: **80 a 155 ms por botella** en la Pi. Para un
contenedor que recibe un envase cada varios segundos, sobra.

Tamaños actuales, de referencia:

```
detector      yolo11n        2,61 M parámetros    5,5 MB
clasificador  yolo11n-cls    1,56 M parámetros    3,2 MB
```

**Tres cosas que dan velocidad gratis:**

1. **Recortar antes de procesar.** La botella ocupa como mucho el 60% del
   ancho del cuadro y el 34% del alto. Recortando a la zona útil se procesa
   bastante menos sin perder nada.
2. **Exportar a NCNN.** Ultralytics lo soporta y es el formato recomendado
   para Raspberry; es bastante más rápido que PyTorch directo.
3. **Bajar a 416 o 320 px** si hace falta. Cuesta algo de precisión, pero con
   el cajón cerrado y la botella siempre en el mismo sitio, probablemente
   poco. Hay que medirlo, no suponerlo.

El detector se queda en `yolo11n`, que es el más chico de la familia. No hay
razón para subir: el problema es fácil (una botella, fondo fijo, luz fija).

---

## 7. La luz, pensando en la suciedad

Lo de siempre —difusa, de dos lados, rebotada, sin reflejos en el PET— sigue
valiendo. Pero hay algo específico para ver suciedad:

**La luz que mejor revela residuo dentro de plástico transparente es la que
viene de abajo o de atrás**, no de arriba. Es el efecto de mirar una botella
contra la ventana: lo que está dentro se ve recortado.

Con la pala amarilla opaca eso no se puede hacer directamente. Dos ideas
baratas que vale la pena probar en la fase 0:

- Luz rasante, muy de costado, casi al ras de la pala. Hace que el relieve y
  los restos proyecten sombra.
- Un trozo de acrílico o papel translúcido en el fondo de la pala, con luz
  por debajo.

**No hace falta decidirlo ahora.** La prueba de §0 va a decir si la luz de
arriba basta. Si no basta, se prueba esto antes de capturar.

---

## 8. Cómo se evalúa sin engañarse

El 94,8% anterior estaba inflado. Para que el número nuevo sea creíble:

**Separar por botella física, no por foto.** Si hay dos botellas del mismo
formato, una va a entrenamiento y la otra a prueba. Si solo hay una, decirlo
en el informe.

**Separar por evento de suciedad.** Si se ensucia una botella, se fotografía,
se lava y se vuelve a ensuciar de otra forma, esos son dos eventos distintos.
Las fotos de un mismo evento **no se reparten** entre entrenamiento y prueba:
van todas al mismo lado. Si no, el modelo ve la misma mancha en los dos sitios
y el resultado miente.

**Medir lo que importa, no solo el acierto.** Para ReFácil hay dos errores
distintos:

| error | qué pasa |
|---|---|
| falso rechazo | una botella limpia va a lavado — se pierde tiempo |
| falso aceptado | una sucia entra al lote — se contamina |

Hay que reportar los dos por separado. Un «92% de acierto» no dice cuál de los
dos está fallando.

**Decidir la división antes de capturar**, no después. Si se decide al final,
siempre se termina eligiendo la que da mejor número.

---

## 9. Resumen del día

| | qué | tiempo |
|---|---|---|
| 1 | **Prueba de §0**: 5 sucias, mirar las fotos | 15 min |
| 2 | Si no se ve la suciedad → ajustar la luz y repetir | — |
| 3 | Fase 1: limpias, 29 formatos × 2 tapas × 8 | ~3 h |
| 4 | Fase 2: sucias, variedad antes que cantidad | ~1,5 h |
| 5 | Etiquetar ~150 en Roboflow | ~25 min |
| 6 | Entrenar detector de 4 clases y clasificador | — |
| 7 | Medir, y recién ahí decidir si falta un tercer modelo | — |

---

## 10. Lo que hay que preguntar a Javier

Tres preguntas, y las tres cambian el plan:

1. **¿Qué hace que ReFácil rechace un envase?** Define qué es «sucia».
2. **¿Qué es peor: rechazar una limpia o aceptar una sucia?** Define cómo se
   combinan los dos criterios.
3. **¿Con qué llegan los envases en la realidad?** Si llegan aplastados, sin
   etiqueta o con tapa, eso también hay que fotografiarlo.

---

## 11. Riesgos conocidos

| riesgo | qué hacer |
|---|---|
| La cámara no alcanza a ver la suciedad | la prueba de §0, antes de capturar |
| El dataset aprende una mancha en vez de «suciedad» | variedad de suciedades y de botellas |
| La luz cambia a mitad de la captura | dejarla fija y capturar todo seguido |
| El formato se reconoce mal y el peso queda inservible | la visión cubre ese caso; además el guardia de ±15% |
| El montaje se mueve | el catálogo de medidas se rehace; los pesos no se tocan |
| No alcanza el tiempo | recortar fotos de limpias antes que de sucias |
