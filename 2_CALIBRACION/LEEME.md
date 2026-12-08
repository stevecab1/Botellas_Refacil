# 2 — Calibración de la escala

## Para qué sirve, en dos frases

La cámara solo ve **píxeles**. No sabe qué es un centímetro.

Si le mostramos una regla, cuyo tamaño real conocemos, puede calcular que
"cada píxel vale 0,024 cm" y de ahí en adelante traducir cualquier medida a
centímetros.

Como la cámara está fija en el cajón, esto se hace **una sola vez**.

## Qué hacer

**1. Apoya una regla a lo largo de la pala, dentro del cajón.**

Cualquier regla sirve, una de plástico común está bien. Lo importante es que
quede **plana y apoyada en la pala**, a la misma altura a la que van a quedar
las botellas. Si la dejas en el aire o más arriba, la escala sale mal: lo que
está más cerca de la cámara se ve más grande.

**2. Doble clic en `CALIBRAR.bat`.**

**3. Sigue los pasos en pantalla:**

| paso | qué hacer |
|---|---|
| Elegir cámara | `S` = es esta, `N` = siguiente |
| Congelar | `ESPACIO` cuando veas bien la regla |
| Marcar | Clic en **dos marcas de la regla**, bien separadas (el 0 y el 15, por ejemplo) |
| Medir | `M` y escribes cuántos cm hay entre esos dos puntos |
| Guardar | `S` |

Hay una **lupa** abajo a la derecha para que puedas clicar con precisión.
Mientras más separados los dos puntos, más exacta sale la medida.

Otras teclas: `R` vuelve al video en vivo, `C` borra los puntos, `Q` sale.

## Qué deja

| archivo | para qué |
|---|---|
| `foto_calibracion.jpg` | la foto, por si hay que revisarla |
| `escala.json` | el resultado, que usarán los demás programas |

## Un detalle que hace el programa solo

Además de la escala, **clava el foco**. Lo hace así: primero deja que el
autofoco enfoque la pala, luego lee a qué valor llegó, y lo fija ahí. Así
queda enfocado y quieto.

Ese valor se guarda en `escala.json`, porque el programa de captura tiene que
usar exactamente el mismo. Si el foco cambia, el aumento cambia, y la escala
deja de valer.

## Hasta cuándo vale

Mientras no se muevan la cámara ni la pala, y se capture a la misma
resolución (1920×1080) con el mismo foco.

Un movimiento de milímetros no importa: 1 mm de desplazamiento son 0,45% de
error en el área, y el programa tolera 15%. Recién a partir de un par de
centímetros habría que recalibrar.

## Lo que queda pendiente en esta carpeta

La corrección de la distorsión del lente. La cámara declara 79° de campo
visual, pero con la distancia de 44 cm los números no cuadran — salen más
bien 55°. Con la foto de calibración se puede comprobar cuál es el real.

`hoja_calibracion.pdf` quedó aquí por si alguna vez se necesita, pero no hace
falta para esto: sirve cualquier regla.
