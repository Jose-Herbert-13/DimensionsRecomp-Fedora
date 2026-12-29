"""Generate the local PT-BR complement without distributing game text or a mod."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile

import ptbr_patch_builder as builder

MODEL_URL = "https://argos-net.com/v1/translate-en_pb-1_9.argosmodel"
MODEL_SHA256 = "1d1cd5e9540c6b38c258bed002a42d3b311b8a189acb74feaa311ef30d175c5b"
MODEL_NAME = "translate-en_pb-1_9"
PROTECTED = re.compile(r"~~+|~[0-9A-Za-z]+|<[^<>\n]{1,100}>|\\[nrt]|[\x01-\x1f]|" +
                       builder.TOKENS.pattern)
WORD = re.compile(r"[^\W\d_]")
KINDS = set("Subtitle Dialogue Game Framework LegoAPI Hint TRC Level Char Marketing Rich_Pr "
            "Ach_Desc Ach_Name Patch Live Demo Legal None".split())
PRIORITIES = {"Hint": 0, "Game": 1, "Framework": 1, "LegoAPI": 1, "TRC": 1, "Live": 1,
              "Level": 2, "Char": 2, "Dialogue": 3, "Subtitle": 4}
INVALID_BASE = {"broken_encoding", "control_tokens_changed", "type_changed",
                "english_source_changed", "empty_ptbr"}


def model_path(cache):
    target = cache / MODEL_NAME
    if (target / "model/model.bin").is_file() and (target / "sentencepiece.model").is_file():
        return target
    cache.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=cache) as tmp:
        archive = Path(tmp) / "model.zip"
        request = urllib.request.Request(MODEL_URL, headers={"User-Agent": "DimensionsRecomp/1.0"})
        with urllib.request.urlopen(request, timeout=90) as response, archive.open("wb") as out:
            shutil.copyfileobj(response, out)
        with archive.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != MODEL_SHA256:
                raise ValueError("O modelo de tradução não passou na verificação SHA-256.")
        with zipfile.ZipFile(archive) as package:
            package.extractall(tmp)
        (Path(tmp) / MODEL_NAME).rename(target)
    return target


def translate_segments(segments, model):
    import ctranslate2
    import sentencepiece

    tokenizer = sentencepiece.SentencePieceProcessor(model_file=str(model / "sentencepiece.model"))
    engine = ctranslate2.Translator(str(model / "model"), device="cpu", compute_type="int8",
                                    inter_threads=1, intra_threads=3)
    translations = {}
    for start in range(0, len(segments), 96):
        batch = segments[start:start + 96]
        results = engine.translate_batch([tokenizer.encode(s, out_type=str) for s in batch],
                                         beam_size=2, max_batch_size=700, batch_type="tokens",
                                         max_decoding_length=300, repetition_penalty=1.08)
        for text, result in zip(batch, results, strict=True):
            value = builder.normalized(tokenizer.decode(result.hypotheses[0])).strip()
            if value and not builder.broken_text(value) and "\n" not in value and not PROTECTED.search(value):
                translations[text] = value
    return translations


def parts(text):
    start = 0
    for match in PROTECTED.finditer(text):
        yield False, text[start:match.start()]
        yield True, match[0]
        start = match.end()
    yield False, text[start:]


def names(label, value):
    # Apply terminology only in the relevant character or franchise contexts.
    if label in {"BADCOP", "PPG_STRIPE", "SLOTH", "SLOTH_SUPERMAN", "TI_GREMLINCAMERA_3"}:
        for before, after in (("Mau Policial", "Bad Cop"), ("Listra", "Stripe"),
                              ("Bicho-Preguiça", "Sloth"), ("Listrado", "Stripe")):
            value = value.replace(before, after)
    if label == "TI_GREMLINCAMERA_3":
        value = value.replace("Trono Stripe", "Trono do Stripe").replace("Stripedo", "Stripe")
    if "RAVEN" in label:
        value = value.replace("Ravenaa", "Ravena")
    if "LUMPYSPACE" in label or "LSP" in label or label.startswith(("BULLETIN_50_", "CS_FINN_")):
        for name in ("Lumpy Space Princess", "Princesa do Espaço Fofoqueira"):
            value = value.replace(name, "Princesa Caroço")
        if label.startswith(("DX_LSP_", "BULLETIN_50_")):
            value = re.sub(r"\bLSP\b", "Princesa Caroço", value)
        value = value.replace("Bubblegum", "Princesa Jujuba")
    if label in {"BULLETIN_38_HEAD", "CAPTION_STAYPUFT"}:
        value = value.replace("Fique Puft.", "Stay Puft")
    return value


def generate(original, base, edits, model):
    manual = json.loads(Path(__file__).with_name("ptbr_ui.json").read_text(encoding="utf-8"))
    pending, segments = {}, {}
    for key, row in sorted(original.records.items(),
                           key=lambda item: PRIORITIES.get(original.field(item[1], "TYPE"), 5)):
        if key in edits:
            continue
        source = builder.normalized(original.source(row))
        kind = original.field(row, "TYPE")
        prior = base.records.get(key)
        reasons = set(builder.review_reasons(original, row, base, prior))
        existing = base.field(prior, "AMERICAN") if prior else ""
        exact = manual.get("|".join(key), manual.get(key[0]))
        if key[0] in {"BULLETIN_38_HEAD", "CAPTION_STAYPUFT"}:
            exact = "Stay Puft"
        if key[0] in {"BADCOP", "PPG_STRIPE", "SLOTH"}:
            exact = names(key[0], existing)
        if key[0] in {"CS_KINGKONG_ROARS_ENG", "CS_LORDVORTECH_IWILLHAVETHEMALL_B"}:
            speaker = existing.split(":")[0].replace("Lord", "Senhor")
            if speaker:
                sound = "(ruge)" if key[0].startswith("CS_KINGKONG") else "Aaah!"
                exact = f"{speaker}: {sound}"
        if exact is None and existing and not reasons.intersection(INVALID_BASE):
            corrected = names(key[0], existing)
            if corrected != existing:
                exact = corrected
        if exact is None:
            if key[1].casefold() not in {"all", "x360"} or kind not in KINDS or not WORD.search(source):
                continue
            if prior and not reasons.intersection(INVALID_BASE | {"same_as_english", "possible_english"}):
                continue
            if kind == "Char" and len(source.split()) < 3:
                continue
            for protected, chunk in parts(source):
                item = chunk.strip()
                if not protected and len(item) >= 2 and WORD.search(item):
                    segments[item] = None
        pending[key] = (source, exact)
    translations = translate_segments(list(segments), model) if segments else {}
    for key, (source, exact) in pending.items():
        if exact is None:
            chunks = []
            for protected, chunk in parts(source):
                item = chunk.strip()
                if not protected and item in translations:
                    replacement = translations[item].replace("▁", " ").strip()
                    chunk = chunk.replace(item, replacement, 1)
                chunks.append(chunk)
            exact = "".join(chunks)
        value = builder.normalized(names(key[0], exact))
        if not value.strip() or builder.broken_text(value):
            continue
        if value == source and key[0] not in {"BADCOP", "PPG_STRIPE", "SLOTH",
                                              "BULLETIN_38_HEAD", "CAPTION_STAYPUFT"}:
            continue
        if builder.tokens(value) != builder.tokens(source):
            continue
        if [t for flag, t in parts(value) if flag] != [t for flag, t in parts(source) if flag]:
            continue
        edits[key] = value
    return edits


def main():
    parser = argparse.ArgumentParser()
    for key in ("original", "base", "review", "output", "cache"):
        parser.add_argument("--" + key, required=True, type=Path)
    args = parser.parse_args()
    original = builder.read_game_csv(args.original)
    base = builder.read_game_csv(args.base)
    edits = builder.load_edits(args.review, original)
    generate(original, base, edits, model_path(args.cache))
    with args.output.open("x", encoding="utf-8-sig", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(("label", "platform", "translation_ptbr", "source_sha256"))
        for key, value in edits.items():
            writer.writerow((*key, value, builder.source_digest(original, original.records[key])))
    print(f"PT-BR: {len(edits)} revisões locais.")


if __name__ == "__main__":
    main()
