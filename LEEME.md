# Cámara nueva — espacio de trabajo

Carpeta nueva para rehacer el sistema con la cámara 4K y la pala grande
(40,5 × 15,5 cm). La carpeta vieja `Fotos y Entrenamiento` **no se toca**:
queda como está, funcionando, por si hay que volver atrás.

## Cómo queda organizado

```
Camara Nueva 4K\
├── 1_DIAGNOSTICO\    saber qué puede hacer la cámara   <- EMPEZAR AQUÍ
├── 2_CALIBRACION\    corregir la distorsión del lente
├── 3_CAPTURA\        tomar las fotos nuevas
├── 4_ETIQUETADO\     lo que vaya a Roboflow
├── 5_PROGRAMA\       el detector adaptado
└── LEEME.md          este archivo
```

Las carpetas 2 a 5 están vacías por ahora. Se van llenando a medida que
avancemos, en ese orden.

---

## Paso 1 — Diagnóstico (lo que toca ahora)

### Antes de correrlo

1. Conecta la cámara nueva.
2. **Cierra Teams, Zoom, Discord** y cualquier pestaña del navegador que
   pueda estar usándola. Si otro programa la tiene tomada, el diagnóstico
   falla o da datos falsos.
3. Pon la **pala con una botella encima** delante de la cámara, en la
   posición de trabajo, y no la muevas mientras corre.

### Correrlo

Doble clic en **`1_DIAGNOSTICO\DIAGNOSTICO.bat`**. Demora un par de minutos.

### Qué averigua

**1. Qué resoluciones acepta de verdad.** Las webcams baratas dicen que sí a
casi cualquier orden y después entregan otra cosa. El script pide una
resolución y mide el cuadro que llegó realmente.

**2. Cuánto se ve en cada una.** Esto es lo importante para el problema que
tienes ahora. Muchas webcams **recortan el centro del sensor** en las
resoluciones bajas: a 640×480 no ves lo mismo más pequeño, ves *un pedazo*.
Por eso la botella no cabía con el programa viejo y sí cabe con la cámara a
máxima resolución.

El script guarda una foto por cada resolución en la carpeta `muestras`, con
el tamaño escrito encima. Al compararlas se ve al tiro si hay recorte.

**3. Cuántos FPS da realmente.** El número del vendedor casi nunca es el
real, sobre todo si la cámara entrega el video sin comprimir.

**4. Si deja fijar el foco y la exposición.** Esto decide si el proyecto
puede medir en centímetros con confianza:

- Si el **foco** se mueve solo, cambia levemente el aumento y la escala
  baila entre foto y foto.
- Si la **exposición** se mueve sola, el amarillo de la pala cambia de
  brillo y el programa deja de encontrarla (`sin_pala`).

**5. Qué backend conviene en Windows.** DirectShow y Media Foundation no dan
los mismos controles. El script prueba los dos y dice cuál deja fijar más
cosas.

### Qué hacer con el resultado

Al terminar quedan dos cosas:

| archivo | para qué |
|---|---|
| `1_DIAGNOSTICO\informe_camara.json` | todos los datos en crudo |
| `1_DIAGNOSTICO\muestras\*.jpg` | una foto por resolución |

Mándame los dos y definimos la configuración de captura.

**Lo que hay que buscar en las muestras**: la resolución **más chica** en la
que todavía se vea la **pala entera con aire a los lados**. Esa es la que
conviene, porque da el campo de visión completo sin gastar de más.

---

## Por qué no conviene trabajar en 4K

Aunque la cámara lo permita:

- **La resolución no es el cuello de botella.** A 1080p la pala ocuparía unos
  1500 píxeles de largo, o sea ~0,27 mm por píxel. El margen de error actual
  del sistema es de 2–3%, muchísimo más grande que eso.
- **4K cuadruplica el trabajo del detector**, y el plan es que esto termine
  corriendo en una Raspberry Pi con ROS. Ahí cada milisegundo cuenta.
- **El truco es capturar ancho y procesar chico**: se le pide a la cámara la
  resolución que da el campo de visión completo, y antes de pasarle la imagen
  al detector se achica por software. Se gana el cuadro entero sin pagar la
  velocidad.

Lo que necesitamos no es más detalle, es **estabilidad**: foco fijo,
exposición fija, lente calibrado.

---

## Lo que viene después (orden previsto)

**Paso 2 — Calibrar el lente.** La cámara declara 79° de campo visual, que es
bastante angular. Con la pala ocupando casi todo el cuadro a 50–60 cm, los
extremos caen donde el lente curva las líneas rectas. Eso significa que *la
misma botella mide distinto al centro que en la punta de la pala*. Se corrige
fotografiando un tablero de ajedrez desde varios ángulos; OpenCV calcula la
deformación y después se endereza cada foto antes de medir. Se hace una sola
vez.

**Paso 3 — Capturar las fotos nuevas**, ya con foco y exposición fijos.

**Paso 4 — Etiquetar** en Roboflow, aprovechando que el detector actual puede
pre-anotar y solo habría que corregir.

**Paso 5 — Adaptar el programa.** Los valores que quedan obsoletos con la
pala y la cámara nuevas:

| valor actual | por qué cambia |
|---|---|
| `PALA_ANCHO_CM = 15.0` | ahora son 15,5 |
| `RAZON_PALA = 2.216` (33/15) | ahora 40,5/15,5 = **2,61** |
| `ASPECTO_OK = (1.75, 2.70)` | 2,61 queda pegado al límite |
| `LADO_CORTO_OK = (160, 210)` px | depende de la cámara y la distancia |
| `LIENZO = (480, 640)` | la pala nueva no cabe al enderezar |

Ninguno es complicado, pero si no se ajustan el programa simplemente no
encuentra la pala.

---

## Pendiente de confirmar

Los **40,5 cm** de la pala: ¿se midieron de punta a punta incluyendo la parte
curva del extremo, o solo el cajón recto? Según cuál sea, el número que va en
el programa cambia.

En la foto de prueba el lado largo ocupaba ~1065 píxeles y el corto ~460, o
sea una razón de 2,3, cuando físicamente debería dar 2,61. Esa diferencia
puede venir de la inclinación de la cámara, de la distorsión del angular, o
de que los 40,5 cm incluyan la curva.
