"""
entrenar.py — Entrena YOLO11n para ReFácil.
Uso: python entrenar.py
Lee las clases desde data.yaml (2 o 4 clases).
"""

from ultralytics import YOLO
import pathlib
import torch

# ── Configuración ──────────────────────────────────────────
MODELO_BASE   = "runs/detect/runs/refacil_3clases/weights/last.pt"          # nano, ligero para CPU/NUC
DATA_YAML     = (pathlib.Path(__file__).parent / "dataset" / "data.yaml").resolve()
DATASET_DIR   = DATA_YAML.parent.resolve()

# Escribir ruta absoluta en data.yaml para que YOLO encuentre las imágenes
_lineas = DATA_YAML.read_text(encoding="utf-8").splitlines()
_nuevas = []
_tiene_path = False
for _l in _lineas:
    if _l.startswith("path:"):
        _tiene_path = True
        _nuevas.append(f"path: {DATASET_DIR.as_posix()}")
    else:
        _nuevas.append(_l)
if not _tiene_path:
    _nuevas.insert(0, f"path: {DATASET_DIR.as_posix()}")
DATA_YAML.write_text("\n".join(_nuevas) + "\n", encoding="utf-8")
print(f"Dataset: {DATASET_DIR}")
EPOCHS        = 150
IMGSZ         = 640                    # mayor que 480 → mejor detección
BATCH         = 8                      # ajustar si hay poca RAM/VRAM
PATIENCE      = 30                     # early stopping
PROJECT       = "runs"
NAME          = "refacil_3clases"

# ── Dispositivo ────────────────────────────────────────────
device = "0" if torch.cuda.is_available() else "cpu"
print(f"Dispositivo: {'GPU — ' + torch.cuda.get_device_name(0) if device == '0' else 'CPU'}")
if device == "cpu":
    print("⚠  Entrenando en CPU — será lento (~2-4 h). Si tienes GPU NVIDIA, instala PyTorch con CUDA.")

# ── Entrenamiento ──────────────────────────────────────────
model = YOLO(MODELO_BASE)

results = model.train(
    data        = str(DATA_YAML),
    epochs      = EPOCHS,
    imgsz       = IMGSZ,
    batch       = BATCH,
    patience    = PATIENCE,
    project     = PROJECT,
    name        = NAME,
    device      = device,
    # Augmentación (conservadora — cámara fija en cajón)
    hsv_h       = 0.01,
    hsv_s       = 0.5,
    hsv_v       = 0.3,
    degrees     = 5.0,
    translate   = 0.08,
    scale       = 0.35,
    fliplr      = 0.5,
    flipud      = 0.0,       # no voltear verticalmente (botellas tienen orientación)
    mosaic      = 0.0,       # apagado — cámara fija, mosaico crea imágenes irreales
    mixup       = 0.0,       # apagado — misma razón
    cache       = True,      # cachea imágenes en RAM → más rápido
    # Guardado
    save        = True,
    save_period  = 25,        # checkpoint cada 25 epochs
    plots       = True,
    verbose     = True,
)

# ── Resultado ──────────────────────────────────────────────
mejor = pathlib.Path(PROJECT) / NAME / "weights" / "best.pt"
print(f"\n✅ Entrenamiento completo.")
print(f"   Mejor modelo: {mejor}")
print(f"   Copia este archivo a  app/modelo/  para usarlo en la aplicación.")
