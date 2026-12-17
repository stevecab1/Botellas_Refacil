"""
split_agrupado.py — Separa el dataset de RoboFlow en train/valid/test
agrupando por objeto físico (misma botella o lata → mismo split).

Uso:
    python split_agrupado.py --src roboflow_export/train --dst dataset
"""

import re, shutil, pathlib, argparse, collections, random

# ── Patrón de nombres de archivo ──────────────────────────────────────────
# botella_cocacola_1500_42-45_1_1_003_jpg.rf.HASH.jpg
# ^tipo   ^marca  ^ml  ^med  ^1 ^t ^seq        ^hash
PAT = re.compile(
    r"botella_"           # prefijo (todas dicen "botella", incluso latas)
    r"(?P<marca>[^_]+)_"
    r"(?P<ml>\d+)_"
    r"(?P<medida>[\d\-]+)_"
    r"1_"                 # siempre 1
    r"(?P<tapa>[01])_"    # botellas: 1=con_tapa, 0=sin_tapa / latas: 1=normal, 0=deformada
    r"(?P<seq>\d+)"
    r"_jpg\.rf\.[a-f0-9]+\.jpg$"
)


def leer_clase_label(label_path):
    """Lee la primera clase del archivo de label YOLO."""
    with open(label_path) as f:
        primera = f.readline().strip()
        if primera:
            return int(primera.split()[0])
    return -1


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--src", default="roboflow_export/train",
                        help="Carpeta con images/ y labels/ de RoboFlow")
    parser.add_argument("--dst", default="dataset",
                        help="Carpeta destino con train/valid/test")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    src = pathlib.Path(args.src)
    dst = pathlib.Path(args.dst)
    random.seed(args.seed)

    # ── 1. Leer todos los archivos y extraer identidades ──────────────────
    entradas = []  # (img_path, lbl_path, grupo, clase_yolo, nombre_limpio)

    for img in sorted((src / "images").glob("*.jpg")):
        lbl = src / "labels" / (img.stem + ".txt")
        if not lbl.exists():
            print(f"⚠ Sin label: {img.name}")
            continue

        m = PAT.match(img.name)
        if not m:
            print(f"⚠ Nombre no reconocido: {img.name}")
            continue

        marca = m.group("marca")
        ml = m.group("ml")
        medida = m.group("medida")
        tapa = m.group("tapa")
        seq = m.group("seq")
        clase_yolo = leer_clase_label(lbl)

        # Grupo = identidad física (marca + ml). Todas las fotos de la misma
        # botella/lata física van al mismo split.
        grupo = f"{marca}_{ml}"

        # Nombre limpio: corregir "botella_" → "lata_" si es lata (clase 2 o 3)
        if clase_yolo in (2, 3):
            prefijo = "lata"
        else:
            prefijo = "botella"
        nombre_limpio = f"{prefijo}_{marca}_{ml}_{medida}_1_{tapa}_{seq}.jpg"

        entradas.append((img, lbl, grupo, clase_yolo, nombre_limpio))

    print(f"\n✓ {len(entradas)} imágenes procesadas")

    # ── 2. Separar grupos en train/valid/test (70/20/10) ──────────────────
    # Clasificar cada grupo como "botella", "lata" o "mixto" según sus clases
    grupo_tipo = collections.defaultdict(set)
    for _, _, grupo, clase_yolo, _ in entradas:
        grupo_tipo[grupo].add(clase_yolo)

    grupos_lata_def = []  # grupos con lata_deformada (clase 2) — los más escasos
    grupos_lata_solo_norm = []  # grupos con lata_normal pero sin deformada
    grupos_botella = []  # grupos solo con botellas

    for g in sorted(grupo_tipo.keys()):
        clases = grupo_tipo[g]
        if 2 in clases:
            grupos_lata_def.append(g)
        elif 3 in clases:
            grupos_lata_solo_norm.append(g)
        else:
            grupos_botella.append(g)

    random.shuffle(grupos_lata_def)
    random.shuffle(grupos_lata_solo_norm)
    random.shuffle(grupos_botella)

    asignacion = {}

    # Latas deformadas (6 grupos): 4 train, 1 valid, 1 test
    for i, g in enumerate(grupos_lata_def):
        if i == 0:
            asignacion[g] = "test"
        elif i == 1:
            asignacion[g] = "valid"
        else:
            asignacion[g] = "train"

    # Latas solo normales (6 grupos): 4 train, 1 valid, 1 test
    for i, g in enumerate(grupos_lata_solo_norm):
        if i == 0:
            asignacion[g] = "test"
        elif i == 1:
            asignacion[g] = "valid"
        else:
            asignacion[g] = "train"

    # Botellas (31 grupos): ~70/20/10
    n_bot = len(grupos_botella)
    n_test_bot = max(1, round(n_bot * 0.10))
    n_valid_bot = max(1, round(n_bot * 0.20))
    for i, g in enumerate(grupos_botella):
        if i < n_test_bot:
            asignacion[g] = "test"
        elif i < n_test_bot + n_valid_bot:
            asignacion[g] = "valid"
        else:
            asignacion[g] = "train"

    # ── 3. Copiar archivos a la estructura YOLO ───────────────────────────
    conteo = collections.Counter()
    conteo_clase = collections.defaultdict(lambda: collections.Counter())

    for img, lbl, grupo, clase_yolo, nombre_limpio in entradas:
        split = asignacion[grupo]
        nombre_lbl = pathlib.Path(nombre_limpio).stem + ".txt"

        # Crear carpetas
        (dst / split / "images").mkdir(parents=True, exist_ok=True)
        (dst / split / "labels").mkdir(parents=True, exist_ok=True)

        # Copiar imagen con nombre limpio
        shutil.copy2(img, dst / split / "images" / nombre_limpio)
        shutil.copy2(lbl, dst / split / "labels" / nombre_lbl)

        conteo[split] += 1
        nombres_clase = {0: "botella_con_tapa", 1: "botella_sin_tapa",
                         2: "lata_deformada", 3: "lata_normal"}
        conteo_clase[split][nombres_clase.get(clase_yolo, "?")] += 1

    # ── 4. Crear data.yaml ────────────────────────────────────────────────
    yaml_content = f"""train: {dst.resolve()}/train/images
val: {dst.resolve()}/valid/images
test: {dst.resolve()}/test/images

nc: 4
names: ['botella_con_tapa', 'botella_sin_tapa', 'lata_deformada', 'lata_normal']
"""
    (dst / "data.yaml").write_text(yaml_content)

    # ── 5. Verificación anti-fuga ─────────────────────────────────────────
    por_grupo = collections.defaultdict(set)
    for _, _, grupo, _, _ in entradas:
        por_grupo[grupo].add(asignacion[grupo])
    fugas = {g: s for g, s in por_grupo.items() if len(s) > 1}

    print("\n" + "=" * 50)
    print("RESULTADO DEL SPLIT AGRUPADO")
    print("=" * 50)

    if fugas:
        print(f"\n❌ FUGA DE DATOS: {fugas}")
    else:
        print("\n✓ Sin fuga: cada objeto físico está en UN solo split")

    print(f"\n{'Split':<8} {'Total':>6}  Detalle")
    print("-" * 50)
    for split in ("train", "valid", "test"):
        detalle = ", ".join(f"{c}: {n}" for c, n in sorted(conteo_clase[split].items()))
        print(f"{split:<8} {conteo[split]:>6}  {detalle}")

    print(f"\n{'TOTAL':<8} {sum(conteo.values()):>6}")

    # Mostrar grupos por split
    print(f"\nGrupos por split:")
    for split in ("train", "valid", "test"):
        gs = sorted(g for g, s in asignacion.items() if s == split)
        print(f"  {split}: {len(gs)} grupos → {', '.join(gs)}")

    print(f"\n✓ data.yaml creado en {dst / 'data.yaml'}")
    print(f"✓ Dataset listo en {dst.resolve()}")


if __name__ == "__main__":
    main()
