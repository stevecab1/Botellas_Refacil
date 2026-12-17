"""
remapar_3clases.py — Convierte el dataset de 4 clases a 3 clases.

Mapeo:
  0 (botella_con_tapa)  → 0 (botella_con_tapa)
  1 (botella_sin_tapa)  → 1 (botella_sin_tapa)
  2 (lata_deformada)    → 2 (lata)
  3 (lata_normal)       → 2 (lata)

Si ya se ejecutó remapar_2clases.py antes, restaura desde el respaldo
de 4 clases primero.
"""

import pathlib
import shutil

DATASET = pathlib.Path(__file__).parent / "dataset"
BACKUP  = DATASET / "backup_4clases"

MAPEO = {0: 0, 1: 1, 2: 2, 3: 2}

def restaurar_backup():
    """Si existe backup de 4 clases, restaurar las etiquetas originales."""
    if not BACKUP.exists():
        return
    print("↩  Restaurando etiquetas originales desde backup_4clases/ ...")
    for split in ("train", "valid", "test"):
        src = BACKUP / split / "labels"
        dst = DATASET / split / "labels"
        if src.exists():
            shutil.rmtree(dst)
            shutil.copytree(src, dst)
    print("   Restaurado.")

def remapar():
    # ── Restaurar si es necesario ──
    restaurar_backup()

    # ── Crear respaldo si no existe ──
    if not BACKUP.exists():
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
        "nc: 3\n"
        "names: ['botella_con_tapa', 'botella_sin_tapa', 'lata']\n"
    )
    yaml_path.write_text(nuevo_yaml, encoding="utf-8")
    print(f"✅ data.yaml actualizado a 3 clases")

    print(f"\n✅ Listo — {total} archivos remapados a 3 clases.")
    print("   Ahora ejecuta:  python entrenar.py")

if __name__ == "__main__":
    remapar()
