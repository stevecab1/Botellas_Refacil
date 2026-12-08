# 6 — Detección en tiempo real

Detecta botellas **en vivo** con la cámara y da un **veredicto** por botella
(con tapa / sin tapa, confianza y largo en cm).

Esta es la demo en tu PC. Es el puente hacia la Raspberry y la ROS.

---

## Cómo se usa

Doble clic en **`TIEMPO_REAL.bat`** (o desde VS Code: `& $py tiempo_real.py`).

1. Se abre una ventana con el video de la cámara.
2. Pones una botella en el cajón. Cuando el programa la ve **estable** unos
   instantes, arriba aparece el **VEREDICTO** y se guarda en `veredictos.csv`.
3. Sacas la botella y pones otra → da un veredicto nuevo.
4. Tecla **Q** sobre el video para salir.

Necesita que ya existan:
- `2_CALIBRACION\escala.json` (de ahí saca el foco y cuál cámara usar)
- `5_PROGRAMA\trabajo\final\detector_final.pt` (el modelo entrenado)

---

## Por qué "veredicto por botella" y no por imagen

El modelo mira unas 7–9 veces por segundo. Si avisara en cada imagen, sería
el mismo veredicto repetido muchas veces. En vez de eso, el programa espera a
que la botella se vea **estable** y decide por **mayoría**: si en 8 imágenes
7 dicen "sin tapa" y 1 "con tapa", gana "sin tapa". Un parpadeo suelto no
cambia el resultado. Avisa **una sola vez** por botella.

Esto es justo lo que la ROS va a necesitar: **un mensaje por botella**, no uno
por imagen.

---

## Los dos archivos (y por qué están separados)

| archivo | qué hace |
|---|---|
| `deteccion.py` | **mira y decide**: carga el modelo, detecta, y arma el veredicto. Sin pantalla. |
| `camara.py` | abre la cámara igual que el programa de captura (mismo foco, resolución y color) |
| `tiempo_real.py` | **muestra**: abre la cámara, dibuja las cajas sobre el video y usa los dos de arriba |

Están separados a propósito. Cuando llegue el momento de la **ROS**, ella va
a usar `deteccion.py` **tal cual** (le pasa la imagen, recibe el veredicto),
sin tocar nada de la parte de pantalla. Así no hay que reescribir el modelo.

---

## Lo que deja

```
6_TIEMPO_REAL\
└── veredictos.csv    fecha, hora, veredicto, confianza, largo_cm
```

Una línea por botella detectada, por si quieres revisarlas después o mostrar
que el sistema funcionó.

---

## La velocidad

En tu PC, cada imagen tarda ~110–150 ms → unas **7 a 9 imágenes por
segundo**. No es video fluido de 30, pero para una botella que llega al cajón
y se queda un momento, sobra: alcanza a verla varias veces antes de decidir.

En la **Raspberry será más lento**. Cuando llegues ahí, el paso es exportar
el modelo a **NCNN** (un formato liviano que corre mucho más rápido en ese
hardware). Eso lo medimos cuando tengas la Pi.

---

## Si algo falla

- **Se abre con la cámara del notebook** → prueba `TIEMPO_REAL.bat --camara 1`
  (o el número que sea). La cámara buena en la calibración quedó como la 0.
- **"Otro programa usa la cámara"** → cierra Teams, Zoom y el navegador.
- **Dice que falta el modelo** → todavía no corriste el paso 5
  (`entrenar_final.py`) en `5_PROGRAMA`.
- **Marca "con tapa" una botella sin tapa que nunca vio** → es el punto débil
  conocido del modelo en botellas totalmente nuevas. En las del catálogo
  anda al 96%.
