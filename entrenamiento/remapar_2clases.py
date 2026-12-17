"""
remapar_2clases.py — Convierte el dataset de 4 clases a 2 clases.

Mapeo:
  0 (botella_con_tapa)  → 0 (botella)
  1 (botella_sin_tapa)  → 0 (botella)
  2 (lata_deformada)    → 1 (lata)
  3 (lata_normal)       → 1 (lata)

Modifica los archivos .txt de labels en train/valid/test.
Guarda respaldo de los originales en dataset/backup_4clases/.
"""

import pathlib
import shutil

DATASET = pathlib.Path(__file__).parent / "dataset"
BACKUP  = DATASET / "backup_4clases"

MAPEO = {0: 0, 1: 0, 2: 1, 3: 1}

def remapar():
    # ── Respaldo ──
    if BACKUP.exists():
        print(f"⚠  Ya existe backup en {BACKUP.name}/, se omite el respaldo.")
    else:
        BACKUP.mkdir()
        for split in ("train", "valid", "test"):
            src = DATASET / split / "labels"
            if src.exists():
                dst = BACKUP / split / "labels"
                shutil.copytree(src, dst)
        print(f"✅ Respaldo guardado en {BACKUP.name}/")

    # ── Remapar ──
    total = 0
    for split in ("train", "valid", "test"):
        labels_dir = DATASET / split / "labels"
        if not labels_dir.exists():
            continue
        for txt in sorted(labels_dir.glob("*.txt")):
            lineas = txt.read_text().strip().splitlines()
            nuevas = []
            for linea in lineas:
                partes = linea.split()
                clase_orig = int(partes[0])
                partes[0] = str(MAPEO[clase_orig])
                nuevas.append(" ".join(partes))
            txt.write_text("\n".join(nuevas) + "\n")
            total += 1
        print(f"   {split}: {len(list(labels_dir.glob('*.txt')))} archivos remapados")

    # ── Actualizar data.yaml ──
    yaml_path = DATASET / "data.yaml"
    nuevo_yaml = (
        "train: train/images\n"
        "val: valid/images\n"
        "test: test/images\n"
        "\n"
        "nc: 2\n"
        "names: ['botella', 'lata']\n"
    )
    yaml_path.write_text(nuevo_yaml, encoding="utf-8")
    print(f"✅ data.yaml actualizado a 2 clases")

    print(f"\n✅ Listo — {total} archivos de etiquetas remapados.")
    print("   Ahora ejecuta:  python entrenar.py")

if __name__ == "__main__":
    remapar()
