# -*- coding: utf-8 -*-
"""
deteccion.py  -  la parte que MIRA y DECIDE  (sin pantalla)

Esta es la pieza reutilizable. El programa de pantalla (tiempo_real.py) la
usa ahora, y la ROS la va a usar despues IGUAL: le pasa un frame y recibe la
deteccion, sin tener que reescribir nada.

Tiene dos cosas:
  Detector        -> le das una imagen, te dice que botellas hay y donde.
  SeguidorBotella -> junta varios frames y entrega UN veredicto por botella
                     (no uno por frame), que es lo que la ROS necesita.
"""
from collections import deque


# ----------------------------------------------------- MIRAR
class Detector:
    """Carga el modelo una vez y detecta en cada frame."""

    def __init__(self, modelo_pt, imgsz=480, conf=0.4, device="cpu"):
        from ultralytics import YOLO
        self.modelo = YOLO(modelo_pt)
        self.imgsz = imgsz
        self.conf = conf
        self.device = device
        # el modelo trae sus nombres (botella_con_tapa / botella_sin_tapa);
        # los pasamos a algo corto para mostrar
        self.nombres = {i: ("CON TAPA" if "con" in n.lower() else "SIN TAPA")
                        for i, n in self.modelo.names.items()}

    def detectar(self, frame):
        """Devuelve una lista de detecciones. Cada una es un dict con:
        clase (0/1), etiqueta ('CON TAPA'/'SIN TAPA'), conf, y la caja en
        pixeles (x1,y1,x2,y2) y su ancho/alto en pixeles."""
        r = self.modelo.predict(frame, imgsz=self.imgsz, conf=self.conf,
                                device=self.device, verbose=False)[0]
        salida = []
        for b in r.boxes:
            x1, y1, x2, y2 = [int(v) for v in b.xyxy[0]]
            k = int(b.cls[0])
            salida.append(dict(clase=k, etiqueta=self.nombres.get(k, "?"),
                               conf=float(b.conf[0]),
                               caja=(x1, y1, x2, y2),
                               ancho_px=x2 - x1, alto_px=y2 - y1))
        salida.sort(key=lambda d: d["conf"], reverse=True)
        return salida

    def mejor(self, frame):
        """La deteccion mas segura, o None si no hay botella."""
        d = self.detectar(frame)
        return d[0] if d else None


# ----------------------------------------------------- DECIDIR
class SeguidorBotella:
    """Junta los ultimos frames y entrega UN veredicto por botella.

    Por que: el modelo mira ~8 veces por segundo. Si avisaramos en cada
    frame seria un veredicto por segundo repetido. En vez de eso esperamos a
    que la botella se vea ESTABLE unos cuantos frames seguidos, avisamos UNA
    vez, y no volvemos a avisar hasta que la botella se va y llega otra.

    Asi tambien decide por MAYORIA: si en 8 frames 7 dicen 'sin tapa' y 1
    'con tapa', gana 'sin tapa'. Un parpadeo suelto no cambia el veredicto.
    """

    # Coeficientes de regresion lineal para estimar peso (gramos)
    # a partir de area aparente (alto_cm * ancho_cm) y presencia de tapa.
    # Entrenado con 58 botellas PET reales (R2=0.68, error medio ~6 g).
    PESO_A = 0.1379     # gramos por cm2 de area
    PESO_T = 2.3848     # gramos extra si tiene tapa
    PESO_B = 5.6381     # intercepto

    def __init__(self, ventana=8, minimo=6, cm_por_px=None, factor_correccion=1.0):
        self.hist = deque(maxlen=ventana)   # (clase, conf) o None por frame
        self.minimo = minimo                # cuantos de la ventana deben coincidir
        self.cm_por_px = cm_por_px
        self.factor = factor_correccion     # compensa margen de caja YOLO
        self.emitido = False                # ya avise de la botella actual?

    def feed(self, deteccion):
        """Se llama una vez por frame con la mejor deteccion (o None).
        Devuelve un dict-veredicto la PRIMERA vez que la botella es estable,
        y None el resto del tiempo."""
        self.hist.append((deteccion["clase"], deteccion["conf"],
                          deteccion["ancho_px"], deteccion["alto_px"])
                         if deteccion else None)

        presentes = [h for h in self.hist if h is not None]
        vacios = [h for h in self.hist if h is None]

        # se fue la botella -> listo para la proxima
        if len(vacios) >= self.minimo:
            self.emitido = False
            return None

        if self.emitido or len(presentes) < self.minimo:
            return None

        # clase por mayoria
        clases = [h[0] for h in presentes]
        clase = max(set(clases), key=clases.count)
        iguales = [h for h in presentes if h[0] == clase]
        if len(iguales) < self.minimo:
            return None

        self.emitido = True
        conf = sum(h[1] for h in iguales) / len(iguales)
        largo_px = max(max(h[2], h[3]) for h in iguales)   # el lado mas largo
        ancho_px = max(min(h[2], h[3]) for h in iguales)   # el lado mas corto
        if self.cm_por_px:
            largo_cm = round(largo_px * self.cm_por_px * self.factor, 1)
            ancho_cm = round(ancho_px * self.cm_por_px * self.factor, 1)
            area_cm2 = largo_cm * ancho_cm
            tapa = 1 if clase == 0 else 0
            peso_g = round(self.PESO_A * area_cm2 + self.PESO_T * tapa + self.PESO_B, 1)
            peso_g = max(peso_g, 5.0)   # minimo fisico razonable
        else:
            largo_cm = None
            ancho_cm = None
            peso_g = None
        return dict(clase=clase,
                    etiqueta="CON TAPA" if clase == 0 else "SIN TAPA",
                    confianza=round(conf, 2),
                    largo_cm=largo_cm,
                    ancho_cm=ancho_cm,
                    peso_g=peso_g)
