# 3 — Captura del dataset

Doble clic en **`TOMAR_FOTOS.bat`**.

Necesita que ya exista `2_CALIBRACION/escala.json`, de donde saca el foco y
cuál cámara usar.

---

## Cómo se usa

Eliges **formato**, **tapa** y **estado** una sola vez, y después sacas
todas las fotos que quieras de esa botella con `ESPACIO`. El nombre del
archivo se arma solo.

Solo cambias el estado cuando cambias de botella.

| tecla | qué hace |
|---|---|
| `ESPACIO` | sacar la foto |
| `F` | elegir el formato (lista sobre el video) |
| `T` | con tapa / sin tapa |
| `S` | limpia / sucia |
| `P` | escribir el peso a mano |
| `+` / `-` | ajustar el foco |
| `Q` | salir |

En pantalla ves siempre el estado actual y el nombre que va a tener la
próxima foto, así que lo que ves es exactamente lo que se guarda.

**Todo se escribe en la ventana del video**, no en la ventana negra. Al
apretar `F` aparece la lista de los 29 formatos encima del video: tecleas el
número y aprietas `ENTER`. Con `P` igual, para el peso. `ESC` cancela y
`BORRAR` corrige.

Está hecho así a propósito. Pedir los datos por la ventana negra hacía que la
ventana del video dejara de responder y el programa se cayera: mientras la
consola espera lo que escribes, la ventana de OpenCV no procesa sus mensajes
y Windows la da por colgada.

---

## Lo primero: mirar la barra de nitidez

Arriba a la derecha hay una **barra de nitidez**. Si está en rojo, la imagen
está desenfocada: ajusta con `+` y `-` hasta que suba al máximo y quede verde.

**Revísala antes de empezar a capturar.** Quinientas fotos borrosas no se
notan hasta que las abres una por una, y para entonces es un día perdido.

El programa arranca con el foco que guardó la calibración. Si moviste la
cámara después de calibrar, ese valor ya no sirve: o vuelves a correr
`CALIBRAR.bat`, o lo corriges aquí con `+` y `-`.

El número en sí no significa nada; lo que importa es moverlo y quedarse donde
sea más alto.

---

## Por qué el programa arma los nombres

En el dataset anterior aparecieron **dos grupos mal rotulados**: decían
"sin tapa" cuando la botella sí la tenía. Se detectaron tarde, cruzando las
cajas dibujadas a mano con la planilla de pesos, y hubo que parchearlos con
un archivo de correcciones.

Escribiendo el rótulo una vez y dejando que el programa lo repita, ese
error no puede ocurrir.

---

## El nombre de los archivos

Se mantiene el esquema de siempre:

```
botella_<marca>_<ml>_<gramos>_<limpia>_<tapa>_<numero>.jpg
                                  │        │
                                  │        └─ 1 = con tapa   0 = sin tapa
                                  └────────── 1 = limpia     0 = sucia
```

Ejemplo:

```
botella_cocacola_1500_42.45_1_1_007.jpg
```

Coca-Cola 1,5 L de 42,45 g, limpia, con tapa, foto 7 de ese grupo.

La numeración es por grupo y continúa sola si vuelves a la misma
combinación, incluso en otra sesión.

---

## El peso

**Botella limpia** → el peso sale solo del catálogo (`botellas.json`), según
el formato y si tiene tapa o no. No hay que escribir nada.

**Botella sucia** → pesa más que vacía, así que el peso del catálogo ya no
sirve. Hay que pesarla en la balanza y escribirlo con `P`. El programa te lo
avisa en ámbar mientras no lo hagas.

Ese peso es el dato que después permite calcular cuánto residuo tiene: lo
que sobra respecto del peso vacío es la suciedad, y como 1 ml de agua pesa
1 g, se lee directo en mililitros.

---

## El color

Esta cámara deja **apagar** el balance de blancos automático, pero **no deja
elegir la temperatura de color** (se comprobó en el diagnóstico).

Apagarlo sin darle un valor la manda a su ajuste de fábrica, que con la luz
cálida del cajón tiñe todo de naranjo y **satura**: el canal azul casi
desaparece. No es solo feo, se pierde la información de color que hace falta
para distinguir marcas y para ver residuos descoloridos.

Por eso el programa lo apaga, **mide cuánto se desvió el color, y si se fue
más de un 12% vuelve solo a automático** y te lo avisa en pantalla.

Automático no es lo ideal —puede variar un poco entre fotos— pero con el
cajón cerrado y la luz fija la variación es mucho menor que el daño de dejar
el color saturado.

---

## La cámara queda clavada

El programa fija **resolución, foco y exposición**, y no los suelta en toda la
sesión. El balance de blancos depende de lo de arriba.

Esto importa más de lo que parece: si la cámara va ajustando la exposición
sola entre foto y foto, el modelo aprende esas variaciones de luz en vez de
aprender la botella. Con el foco pasa algo peor todavía — cambia el aumento,
y entonces la misma botella mide distinto.

```
cámara 1  ·  1920×1080  ·  MJPG  ·  DirectShow  ·  foco 93
```

---

## Qué deja

```
3_CAPTURA\
└── sesion_20261124_1530\
    ├── botella_*.jpg
    └── sesion.json        qué se capturó, con qué ajustes y a qué hora
```

`sesion.json` guarda los ajustes de cámara usados. Si en el futuro hay dudas
sobre por qué una foto salió distinta, ahí está la respuesta.

---

## Antes de empezar a capturar

**Las luces tienen que estar en su posición definitiva.** Una vez que
empieces, la iluminación queda congelada igual que la geometría: si la
cambias a mitad del dataset, el modelo ve dos mundos distintos.

Lo mismo con la cámara y el cajón: desde la primera foto hasta la última, no
se mueven.

---

## Cuántas fotos

De referencia, el dataset anterior tenía unas 780 fotos: 25 formatos × 2
estados de tapa × 10 a 15 fotos cada uno.

Ahora se agrega la dimensión limpia/sucia, así que el número crece. No hace
falta cubrirlo todo por igual: conviene priorizar.

**Lo que más falta hace son las fotos de botellas SUCIAS.** De limpias ya
hubo 780 y el modelo aprendió bien; de sucias no hay ninguna. Sin ellas el
sistema no puede ver suciedad, solo pesarla.
