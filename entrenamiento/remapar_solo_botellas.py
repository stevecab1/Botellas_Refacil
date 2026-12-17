"""
remapar_solo_botellas.py — Filtra el dataset para quedarse SOLO con botellas (2 clases).

Clases resultantes:
  0 → botella_con_tapa
  1 → botella_sin_tapa

Las líneas de latas (clases 2 y 3) se eliminan de cada archivo de etiquetas.
Las imágenes que solo contenían latas quedan sin etiquetas (YOLO las trata como fondo).

Uso:
  cd ReFacil_v2/entrenamiento
  python remapar_solo_botellas.py
"""

import pathlib
import shutil
import yaml

DATASET = pathlib.Path(__file__).parent / "dataset"
SPLITS  = ["train", "valid", "test"]
BACKUP  = DATASET / "backup_antes_solo_botellas"

# ── 1. Restaurar backup de 4 clases si existe (por si ya se corrió remapar_3clases) ──
backup_4 = DATASET / "backup_4clases"
if backup_4.exists():
    print("🔄 Restaurando etiquetas originales (4 clases) desde backup...")
    for split in SPLITS:
        src = backup_4 / split / "labels"
        dst = DATASET / split / "labels"
        if src.exists():
            shutil.rmtree(dst, ignore_errors=True)
            shutil.copytree(src, dst)
    print("   Restaurado.\n")

# ── 2. Crear backup antes de modificar ──
if not BACKUP.exists():
    print("📦 Creando backup de etiquetas actuales...")
    BACKUP.mkdir(parents=True)
    for split in SPLITS:
        src = DATASET / split / "labels"
        dst = BACKUP / split / "labels"
        if src.exists():
            shutil.copytree(src, dst)
    print("   Backup en:", BACKUP)
else:
    print("📦 Backup ya existe en:", BACKUP)

# ── 3. Filtrar: quedarse solo con clases 0 y 1 (botellas) ──
total_archivos = 0
lineas_eliminadas = 0
archivos_vacios = 0

for split in SPLITS:
    labels_dir = DATASET / split / "labels"
    if not labels_dir.exists():
        continue
    for txt in sorted(labels_dir.glob("*.txt")):
        total_archivos += 1
        lineas_orig = txt.read_text(encoding="utf-8").strip().splitlines()
        lineas_nuevas = []
        for linea in lineas_orig:
            partes = linea.split()
            if not partes:
                continue
            clase = int(partes[0])
            if clase in (0, 1):  # Solo botellas
                lineas_nuevas.append(linea)
            else:
                lineas_eliminadas += 1

        txt.write_text("\n".join(lineas_nuevas) + ("\n" if lineas_nuevas else ""), encoding="utf-8")
        if not lineas_nuevas:
            archivos_vacios += 1

print(f"\n✅ Filtrado completo:")
print(f"   Archivos procesados: {total_archivos}")
print(f"   Líneas de latas eliminadas: {lineas_eliminadas}")
print(f"   Archivos que quedaron vacíos (solo tenían latas): {archivos_vacios}")

# ── 4. Actualizar data.yaml ──
data_yaml = DATASET / "data.yaml"
data = yaml.safe_load(data_yaml.read_text(encoding="utf-8"))
data["nc"] = 2
data["names"] = ["botella_con_tapa", "botella_sin_tapa"]
data_yaml.write_text(yaml.dump(data, default_flow_style=False, allow_unicode=True), encoding="utf-8")

print(f"\n📝 data.yaml actualizado: 2 clases → {data['names']}")
print(f"\n🚀 Ahora cambia NAME en entrenar.py a 'refacil_solo_botellas' y ejecuta:")
print(f"   python entrenar.py")
