# -*- coding: utf-8 -*-
"""
armar_botella_lata.py
=====================
Arma un dataset de 2 clases: botella (0) y lata (1).

- Botellas: del dataset_original (clases 0,1 → ambas clase 0 "botella")
- Latas: de la carpeta latas/ (cualquier clase → clase 1 "lata"), con split agrupado

Uso:  python3 armar_botella_lata.py
"""
import os
import shutil
import random
import pathlib

BASE = pathlib.Path(__file__).parent
DATASET_BOTELLAS = BASE / "dataset_original"
LATAS_DIR        = BASE / "latas"
SALIDA           = BASE / "dataset_botella_lata"

PROP_TRAIN, PROP_VAL, PROP_TEST = 0.70, 0.15, 0.15
SEMILLA = 42


def copiar_botellas():
    total = 0
    for split in ["train", "val", "test"]:
        img_dir = DATASET_BOTELLAS / split / "images"
        lbl_dir = DATASET_BOTELLAS / split / "labels"
        if not img_dir.exists():
            continue
        out_img = SALIDA / split / "images"
        out_lbl = SALIDA / split / "labels"
        out_img.mkdir(parents=True, exist_ok=True)
        out_lbl.mkdir(parents=True, exist_ok=True)

        for img_file in sorted(img_dir.iterdir()):
            if img_file.suffix.lower() not in (".jpg", ".jpeg", ".png"):
                continue
            lbl_file = lbl_dir / (img_file.stem + ".txt")
            if not lbl_file.exists():
                continue
            lineas = []
            for linea in lbl_file.read_text().strip().splitlines():
                partes = linea.split()
                if len(partes) >= 5:
                    partes[0] = "0"
                    lineas.append(" ".join(partes))
            if lineas:
                shutil.copy2(img_file, out_img / img_file.name)
                (out_lbl / lbl_file.name).write_text("\n".join(lineas) + "\n")
                total += 1
    print(f"  Botellas copiadas: {total} (clase 0)")


def extraer_formato(nombre):
    partes = nombre.rsplit(".", 1)[0].split("_")
    for i, p in enumerate(partes):
        try:
            val = float(p.replace("-", "."))
            if val >= 100:
                return "_".join(partes[:i+1])
        except ValueError:
            continue
    return "_".join(partes[:3])


def recolectar_latas():
    latas = {}
    for split_name in ["train", "valid", "test"]:
        img_dir = LATAS_DIR / split_name / "images"
        lbl_dir = LATAS_DIR / split_name / "labels"
        if not img_dir.exists():
            continue
        for img_file in sorted(img_dir.iterdir()):
            if img_file.suffix.lower() not in (".jpg", ".jpeg", ".png"):
                continue
            lbl_file = lbl_dir / (img_file.stem + ".txt")
            if not lbl_file.exists():
                continue
            fmt = extraer_formato(img_file.name)
            latas.setdefault(fmt, []).append((img_file, lbl_file))
    return latas


def split_agrupado(latas):
    formatos = list(latas.keys())
    random.seed(SEMILLA)
    random.shuffle(formatos)
    total = sum(len(v) for v in latas.values())
    obj_train = int(total * PROP_TRAIN)
    obj_val   = int(total * PROP_VAL)
    reparto = {}
    acum_train = acum_val = 0
    for fmt in formatos:
        n = len(latas[fmt])
        if acum_train < obj_train:
            reparto[fmt] = "train"
            acum_train += n
        elif acum_val < obj_val:
            reparto[fmt] = "val"
            acum_val += n
        else:
            reparto[fmt] = "test"
    return reparto


def copiar_latas(latas, reparto):
    total = 0
    for fmt, archivos in latas.items():
        split = reparto[fmt]
        out_img = SALIDA / split / "images"
        out_lbl = SALIDA / split / "labels"
        out_img.mkdir(parents=True, exist_ok=True)
        out_lbl.mkdir(parents=True, exist_ok=True)
        for img_file, lbl_file in archivos:
            lineas = []
            for linea in lbl_file.read_text().strip().splitlines():
                partes = linea.split()
                if len(partes) >= 5:
                    partes[0] = "1"
                    lineas.append(" ".join(partes))
            if lineas:
                shutil.copy2(img_file, out_img / img_file.name)
                (out_lbl / lbl_file.name).write_text("\n".join(lineas) + "\n")
                total += 1
    print(f"  Latas copiadas: {total} (clase 1)")


def escribir_yaml():
    ruta = SALIDA.resolve()
    (SALIDA / "data.yaml").write_text(
        f"train: {ruta}/train/images\n"
        f"val: {ruta}/val/images\n"
        f"test: {ruta}/test/images\n"
        f"nc: 2\n"
        f"names: ['botella', 'lata']\n"
    )
    print(f"  data.yaml creado")


def resumen():
    print("\n  === RESUMEN ===")
    for split in ["train", "val", "test"]:
        lbl_dir = SALIDA / split / "labels"
        if not lbl_dir.exists():
            continue
        c = {"0": 0, "1": 0}
        for f in lbl_dir.iterdir():
            for linea in f.read_text().strip().splitlines():
                cl = linea.split()[0]
                c[cl] = c.get(cl, 0) + 1
        n = len(list((SALIDA / split / "images").iterdir()))
        print(f"  {split:5s}: {n} imgs — botella={c.get('0',0)}, lata={c.get('1',0)}")


def main():
    print("=" * 50)
    print("ARMANDO DATASET BOTELLA + LATA")
    print("=" * 50)
    if SALIDA.exists():
        shutil.rmtree(SALIDA)

    print("\n1. Copiando botellas...")
    copiar_botellas()

    print("\n2. Recolectando latas...")
    latas = recolectar_latas()
    if not latas:
        print("  No se encontraron latas en", LATAS_DIR)
        return
    print(f"  {len(latas)} formatos:")
    for fmt, imgs in sorted(latas.items()):
        print(f"    {fmt}: {len(imgs)} fotos")

    print("\n3. Split agrupado...")
    reparto = split_agrupado(latas)
    for fmt, s in sorted(reparto.items()):
        print(f"    {fmt} -> {s}")

    print("\n4. Copiando latas...")
    copiar_latas(latas, reparto)

    print("\n5. data.yaml...")
    escribir_yaml()
    resumen()
    print("\n Listo:", SALIDA)


if __name__ == "__main__":
    main()
