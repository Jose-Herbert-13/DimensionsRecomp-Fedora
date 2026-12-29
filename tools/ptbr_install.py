"""Prepare PT-BR on the player's machine, preserving the editable review sheet."""
from pathlib import Path
import argparse
import shutil
import subprocess
import sys
import tempfile
import zipfile

if __package__:
    from . import ptbr_patch_builder as builder
else:
    import ptbr_patch_builder as builder


def translation_input(source, work):
    if source.is_dir():
        return source / builder.CSV_PATH
    if source.suffix.lower() != ".zip":
        return source
    with zipfile.ZipFile(source) as archive:
        expected = builder.CSV_PATH.as_posix().casefold()
        matches = [entry for entry in archive.infolist()
                   if entry.filename.replace(chr(92), "/").casefold().endswith(expected)]
        if len(matches) != 1 or matches[0].file_size > 64 * 1024 * 1024:
            raise ValueError("O ZIP precisa conter um único TEXT.CSV do mod PT-BR.")
        base = work / "base.csv"
        with archive.open(matches[0]) as stream, base.open("xb") as output:
            shutil.copyfileobj(stream, output)
        return base


def interpreter(cache):
    # A dedicated venv keeps the translation dependencies out of the system Python.
    env = cache / "venv"
    python = env / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
    stamp = env / "ptbr-4.9.3-0.2.3"
    if not stamp.is_file() or not python.is_file():
        command = ["py", "-3.12"] if getattr(sys, "frozen", False) else [sys.executable]
        subprocess.run([*command, "-m", "venv", env], check=True)
        subprocess.run([python, "-m", "pip", "install", "--disable-pip-version-check",
                        "--only-binary=:all:", "ctranslate2==4.9.3", "sentencepiece==0.2.3"],
                       check=True)
        stamp.touch()
    return python


def prepare(original, source, review, output, size, cache):
    cache.mkdir(parents=True, exist_ok=True)
    review.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=cache) as tmp:
        work = Path(tmp)
        base = translation_input(source, work)
        inputs = ["--original", str(original), "--base", str(base)]
        if not review.is_file() and builder.main(["scan", *inputs, "--review", str(review)]):
            raise ValueError("Falha ao analisar a tradução.")
        generated = work / "local.csv"
        script = Path(__file__).resolve().with_name("ptbr_revisions.py")
        subprocess.run([interpreter(cache), script, *inputs, "--review", review,
                        "--output", generated, "--cache", cache], check=True)
        if builder.main(["merge", *inputs, "--review", str(generated), "--output-mod", str(output),
                         "--max-bytes", str(size), "--compact-xbox360", "--fit-community"]):
            raise ValueError("Falha ao gerar o complemento PT-BR.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("original", "base", "review", "output", "cache"):
        parser.add_argument("--" + key, type=Path, required=True)
    parser.add_argument("--max-bytes", type=int, required=True)
    args = parser.parse_args()
    prepare(args.original, args.base, args.review, args.output, args.max_bytes, args.cache)
