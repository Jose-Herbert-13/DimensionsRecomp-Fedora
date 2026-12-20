"""Prepare Toy Pad portraits from a local Xbox 360 Dimensions installation."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
import json
from pathlib import Path
import re
import struct
import subprocess
import tempfile


ATLAS = "icons/characters/charactericontpage_nxg.tsh"
COLLECTION = "chars/collection.txt"
TXSH = b".CC4HSXTHSXT"
RECT = struct.Struct(">4f4I4s4iI")
MODEL = re.compile(r'^\s*collect\s+(?:"([^"]+)"|([^"\s]+))[^\r\n]*\bportal_model_id\s+(\d+)',
                   re.IGNORECASE | re.MULTILINE)
NAME_LINE = re.compile(r'^\s*\d+\s+@0x[0-9a-fA-F]+\s+z=\d+\s+s=\d+\s+(.+)$')


def archive_paths(disc, update, saves):
    candidates = (
        *(update / name for name in ("PATCH.DAT", "PATCH0.DAT", "PATCH1.DAT", "PATCH2.DAT", "DLC8.DAT")),
        *sorted(saves.glob("*/5752084B/00000002/*/*.DAT2")),
        *(disc / name for name in ("GAME.DAT", "GAME0.DAT", "GAME1.DAT", "GAME2.DAT")),
    )
    return [path for path in candidates if path.is_file() and header_path(path).is_file()]


def header_path(path):
    return path.with_suffix(".HDR2" if path.suffix == ".DAT2" else ".HDR")


def archive_signature(archives):
    files = []
    for path in archives:
        for source in (path, header_path(path)):
            stat = source.stat()
            files.append([str(source), stat.st_size, stat.st_mtime_ns])
    return {"version": 2, "files": files}


def icon_hash(name):
    result = 0x811C9DC5
    for byte in name.upper().encode("ascii"):
        result = ((result * 0x01000193) ^ byte) & 0xFFFFFFFF
    return result


def list_assets(cli, archive):
    assets = []
    singles = {}
    with subprocess.Popen([cli, "names", archive], text=True, encoding="utf-8", errors="replace",
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as process:
        for line in process.stdout:
            match = NAME_LINE.match(line)
            if not match:
                continue
            name = match[1]
            path = name.replace("\\", "/").lower()
            if (path == COLLECTION or path.endswith("/" + COLLECTION) or
                    path == ATLAS or path.endswith("/" + ATLAS)):
                assets.append((name, path.endswith(".tsh")))
            else:
                match = re.search(r"(?:^|/)icons/characters/([^/]+)_nxg\.tex$", path)
                if match and match[1].isascii():
                    singles[icon_hash(match[1])] = (archive, name)
        if process.wait():
            raise ValueError(f"Não foi possível ler o índice de {archive.name}.")
    return assets, singles


def extract_entry(cli, archive, name, destination):
    proc = subprocess.run([cli, "extract", archive, name, destination], capture_output=True)
    if proc.returncode:
        raise ValueError(f"Não foi possível extrair {name} de {archive.name}.")


def extract_assets(cli, archive, scratch):
    files = []
    assets, singles = list_assets(cli, archive)
    for index, (name, atlas) in enumerate(assets):
        destination = scratch / f"{index}.{'tsh' if atlas else 'txt'}"
        extract_entry(cli, archive, name, destination)
        files.append((destination, atlas))
    return files, singles


def atlas_rectangles(data):
    # Xbox 360 Dimensions puts a linear DDS after its big-endian NV texture sheet.
    for header in re.finditer(re.escape(TXSH), data):
        start = header.end()
        if start + 12 > len(data):
            continue
        version = struct.unpack_from(">I", data, start)[0]
        if version not in (4, 5) or data[start + 4:start + 8] not in (b"ROTV", b"\0" * 4):
            continue
        count = struct.unpack_from(">I", data, start + 8)[0]
        header_end = start + 12
        dds = header_end + count * RECT.size
        if 0 < count <= 4096 and data[dds:dds + 4] == b"DDS ":
            break
    else:
        raise ValueError("Atlas NXG sem DDS reconhecido.")
    from PIL import Image
    with Image.open(BytesIO(data[dds:])) as source:
        if source.width > 4096 or source.height > 4096:
            raise ValueError("Dimensões inesperadas no atlas NXG.")
        image = source.convert("RGBA")
    rectangles = {}
    for index in range(count):
        _, _, _, _, x, y, full_width, full_height, _, top, bottom, right, left, hashed = (
            RECT.unpack_from(data, header_end + index * RECT.size))
        w = full_width - left - right
        h = full_height - top - bottom
        if (0 < w <= 256 and 0 < h <= 256 and x + w <= image.width and y + h <= image.height):
            rectangles[hashed] = (x, y, x + w, y + h)
    return image, rectangles


def prepare_icons(cli, disc, update, saves, output):
    archives = archive_paths(disc, update, saves)
    if not archives:
        raise ValueError("Arquivos do jogo ausentes para preparar os ícones do Toy Pad.")
    signature = archive_signature(archives)
    manifest = output / "icons.json"
    try:
        cached = json.loads(manifest.read_text())
        if isinstance(cached, dict) and cached.get("source") == signature:
            models = cached.get("models")
            if isinstance(models, list) and models and all(
                    type(model) is int and (output / f"{model}.png").is_file() for model in models):
                return 0
    except (OSError, ValueError, KeyError, TypeError):
        pass

    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".importacao-", dir=output) as temp:
        scratch = Path(temp)
        folders = [scratch / str(i) for i in range(len(archives))]
        with ThreadPoolExecutor(max_workers=3) as workers:
            tasks = [workers.submit(extract_assets, cli, path, folder)
                     for path, folder in zip(archives, folders)]
            results = [task.result() for task in tasks]
        files = [item for entries, _ in results for item in entries]
        singles = {}
        for _, textures in results:
            for key, entry in textures.items():
                singles.setdefault(key, entry)
        models = {}
        for file, atlas in files:
            if not atlas:
                text = file.read_text(encoding="utf-8", errors="replace")
                for quoted, bare, model in MODEL.findall(text):
                    name = quoted or bare
                    if name.isascii():
                        models.setdefault(icon_hash(name), set()).add(int(model))

        written = set()
        for file, atlas in files:
            if not atlas:
                continue
            image, crops = atlas_rectangles(file.read_bytes())
            for key in crops.keys() & models.keys():
                for model in models[key] - written:
                    image.crop(crops[key]).save(scratch / f"{model}.png")
                    written.add(model)
        # A few downloadable models have an individual DDS instead of a cell.
        from PIL import Image
        for key in models.keys() & singles.keys():
            remaining = models[key] - written
            if not remaining:
                continue
            archive, name = singles[key]
            texture = scratch / "portrait.tex"
            extract_entry(cli, archive, name, texture)
            data = texture.read_bytes()
            if not data.startswith(b"DDS "):
                continue
            with Image.open(BytesIO(data)) as source:
                if source.width > 256 or source.height > 256:
                    continue
                image = source.convert("RGBA")
            crop = image.getbbox()
            if crop:
                image = image.crop(crop)
                for model in remaining:
                    image.save(scratch / f"{model}.png")
                written.update(remaining)
        if not written:
            raise ValueError("Nenhum ícone do atlas correspondeu aos IDs do portal.")

        for model in written:
            (scratch / f"{model}.png").replace(output / f"{model}.png")
        current = scratch / manifest.name
        current.write_text(json.dumps({"source": signature, "models": sorted(written)}, indent=2))
        current.replace(manifest)
        return len(written)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("modcli", "disc", "update", "saves", "output"):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    print(prepare_icons(args.modcli, args.disc, args.update, args.saves, args.output))
