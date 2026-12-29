#!/usr/bin/env python3
"""Review and merge a local LEGO Dimensions PT-BR CSV using the TU23 layout."""

import argparse
import csv
import hashlib
import io
import json
import os
import re
import sys
import tempfile
import unicodedata
from collections import Counter
from dataclasses import dataclass
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CSV_PATH = Path("datfiles/PATCH/STUFF/TEXT/TEXT.CSV")
DEFAULT_BASE = ROOT / "temp_mod" / "LegoDimensions-PTBR" / CSV_PATH
DEFAULT_REVIEW = ROOT / "temp_mod" / "missing_strings_ptbr.csv"
DEFAULT_MOD = ROOT / "mods" / "LegoDimensions-PTBR-Complemento"
IDENTITY = ("LABEL", "PLATFORM")
REQUIRED_COLUMNS = (*IDENTITY, "TYPE", "ENGLISH", "AMERICAN")
REVIEW_COLUMNS = (
    "franchise", "context", "label", "platform", "type", "reasons", "source_en",
    "previous_source_en", "existing_ptbr", "translation_ptbr", "style_note", "source_sha256",
)

# Keep format arguments, TT markup, tilde markers and explicit line breaks.
# A space after '%' is common in prose, so it is excluded from the flags here.
TOKENS = re.compile(
    r"\[[a-zA-Z/][a-zA-Z0-9_/-]*(?:=[^\]\r\n]+)?\]|\{[^{}\r\n]+\}|"
    r"%(?:%|(?:\d+\$)?[-+#0]*(?:\d+|\*)?(?:\.(?:\d+|\*))?[sdifuxXc])|"
    r"\\[nrt]|~+|\r\n|[\r\n]"
)
SUBTITLE_DASHES = re.compile(rf"(?:{TOKENS.pattern})|[–—]")
ENGLISH_WORDS = frozenset("""the you your yours this that these those with from then when where
    what which why who how have has can could should must will would while into onto before after
    press hold click select choose enter exit continue complete collect return unlock unlocked
    locked level save loading settings new quit play find help want need they them their are was were
    all any is an and or for not more next back please only already also about there never""".split())
PORTUGUESE_WORDS = frozenset("""você vocês seu sua seus suas este esta estes estas esse essa isso
    aquilo que com sem para por pelo pela muito mesmo pode podem deve devem aqui ali agora ainda
    mais então quando onde não sim clique use pressione escolha selecione volte saia jogo jogar
    aberto salve salvar bloqueado desbloqueado desbloqueie conquistas coleta moeda vezes""".split())
PTBR_GLYPHS = frozenset("àáâãçèéêíóôõúüÀÁÂÃÇÈÉÊÍÓÔÕÚÜ")
BROKEN_ACCENTS = tuple(
    ch.encode("utf-8").decode(encoding, errors="replace")
    for ch in PTBR_GLYPHS.union("‘’“”–—…")
    for encoding in ("latin-1", "cp1252")
)
CONTEXTS = (
    (re.compile(r"\b(?:LBM )?BATMAN\b|\bEXCBATMAN\b"), "DC / LEGO Batman",
     "Use frases curtas e ironia seca, com vocabulário de investigação. Mantenha os nomes do glossário DC."),
    (re.compile(r"\bGANDALF\b"), "O Senhor dos Anéis",
     "Use registro sóbrio e solene, com autoridade tranquila. Preserve os termos estabelecidos da Terra-média."),
    (re.compile(r"\b(?:SCOOBY|SHAGGY|VELMA|DAPHNE)\b"), "Scooby-Doo",
     "Combine suspense leve com humor. Mantenha as reações breves e consulte a adaptação brasileira para bordões."),
    (re.compile(r"\b(?:FINN|JAKE|BMO|MARCELINE|BUBBLEGUM|ICE KING)\b"), "Hora de Aventura",
     "Use fala espontânea e leve. Preserve o contraste entre o entusiasmo de Finn e a descontração de Jake."),
    (re.compile(r"\b(?:SONIC|TAILS|KNUCKLES|EGGMAN|SHADOW|AMY ROSE)\b"), "Sonic",
     "Prefira respostas ágeis e humor direto. Use os nomes brasileiros atestados para personagens, fases e itens."),
    (re.compile(r"\b(?:GLADOS|CHELL|WHEATLEY|APERTURE|PORTAL2|PORTAL 2)\b"), "Portal",
     "Mantenha a linguagem técnica natural. Para GLaDOS, use polidez fria, pausas curtas e ironia contida."),
)
STYLE = (
    "Consulte referências oficiais em PT-BR quando disponíveis. Use o glossário do projeto, "
    "preserve tokens e quebras e mantenha o texto natural e conciso."
)


class PatchError(ValueError):
    """An input cannot be safely interpreted or installed."""


@dataclass
class GameCsv:
    header: list[str]
    columns: dict[str, int]
    rows: list[list[str]]
    records: dict[tuple[str, str], list[str]]
    encoding: str
    newline: str
    trailing_newline: bool

    def field(self, row: list[str], name: str) -> str:
        return row[self.columns[name]]

    def key(self, row: list[str]) -> tuple[str, str]:
        return self.field(row, "LABEL"), self.field(row, "PLATFORM")

    def source(self, row: list[str]) -> str:
        # A vanilla AMERICAN entry is the source for the slot we replace.
        american = self.field(row, "AMERICAN")
        return american if american.strip() else self.field(row, "ENGLISH")


def read_game_csv(path: Path) -> GameCsv:
    raw = path.read_bytes()
    encoding = "utf-8-sig" if raw.startswith(b"\xef\xbb\xbf") else "utf-8"
    try:
        contents = raw.decode(encoding)
    except UnicodeDecodeError as error:
        raise PatchError(f"{path}: expected UTF-8 (optionally with BOM)") from error
    if "\0" in contents:
        raise PatchError(f"{path}: unexpected NUL in TEXT.CSV")
    reader = csv.reader(io.StringIO(contents, newline=""), strict=True)
    header = next(reader, [])
    columns = {name.strip().upper(): index for index, name in enumerate(header)}
    if len(columns) != len(header) or not all(name in columns for name in REQUIRED_COLUMNS):
        raise PatchError(f"{path}: missing required columns or duplicate header names")
    eol = re.search(r"\r\n|[\r\n]", contents)
    document = GameCsv(header, columns, [], {}, encoding, eol[0] if eol else "\n",
                       contents.endswith(("\r", "\n")))
    for row in reader:
        if row and len(row) != len(header):
            raise PatchError(f"{path}:{reader.line_num}: expected {len(header)} columns")
        if any(row):
            key = document.key(row)
            if not all(key):
                raise PatchError(f"{path}:{reader.line_num}: missing LABEL or PLATFORM")
            if key in document.records:
                raise PatchError(f"{path}:{reader.line_num}: duplicate LABEL/PLATFORM {key!r}")
            document.records[key] = row
        document.rows.append(row)
    return document


def normalized(text: str) -> str:
    return unicodedata.normalize("NFC", text).replace("\r\n", "\n").replace("\r", "\n")


def tokens(text: str) -> list[str]:
    return TOKENS.findall(normalized(text))


def subtitle_punctuation(text: str) -> str:
    # The Xbox 360 subtitle renderer displays typographic dashes as question marks.
    return SUBTITLE_DASHES.sub(lambda match: "-" if match[0] in {"–", "—"} else match[0], text)


def broken_text(text: str) -> bool:
    return "\ufffd" in text or "\0" in text or any(marker in text for marker in BROKEN_ACCENTS)


def looks_english(plain_text: str) -> bool:
    words = set(re.findall(r"[^\W\d_]+", plain_text.casefold()))
    return (len(words & ENGLISH_WORDS) >= 2 and not words & PORTUGUESE_WORDS
            and not PTBR_GLYPHS.intersection(plain_text))


def review_context(label: str, kind: str) -> tuple[str, str, str]:
    label_words = re.sub(r"[^A-Z0-9]+", " ", label.upper())
    for pattern, franchise, note in CONTEXTS:
        if match := pattern.search(label_words):
            identifier = match[0]
            context = {"EXCBATMAN": "Batman", "LBM BATMAN": "Batman",
                       "GLADOS": "GLaDOS", "SCOOBY": "Scooby-Doo"}.get(identifier, identifier.title())
            return franchise, f"{context} / {kind}", f"{note} {STYLE}"
    prefix = label_words.partition(" ")[0]
    return "Geral", f"{kind} / {prefix}", STYLE


def source_digest(document: GameCsv, row: list[str]) -> str:
    fields = [normalized(document.field(row, name)) for name in REQUIRED_COLUMNS]
    return hashlib.sha256(json.dumps(fields, ensure_ascii=False).encode("utf-8")).hexdigest()


def review_reasons(original: GameCsv, row: list[str], base: GameCsv,
                   prior: list[str] | None) -> tuple[str, ...]:
    source = original.source(row)
    if prior is None:
        return ("missing_in_base",) if source.strip() else ()
    existing = base.field(prior, "AMERICAN")
    reasons = []
    if original.field(row, "TYPE") != base.field(prior, "TYPE"):
        reasons.append("type_changed")
    if normalized(original.field(row, "ENGLISH")) != normalized(base.field(prior, "ENGLISH")):
        reasons.append("english_source_changed")
    if source.strip() and not existing.strip():
        reasons.append("empty_ptbr")
    if original.key(row)[0].startswith("CS_"):
        source_speaker, source_colon, source_dialogue = source.partition(":")
        existing_speaker, existing_colon, existing_dialogue = existing.partition(":")
        if (source_colon and source_speaker.strip() and source_dialogue.strip()
                and existing_colon and existing_speaker.strip() and not existing_dialogue.strip()):
            reasons.append("missing_spoken_text")
    if broken_text(existing):
        reasons.append("broken_encoding")
    if existing.strip() and tokens(source) != tokens(existing):
        reasons.append("control_tokens_changed")
    plain = TOKENS.sub(" ", normalized(existing))
    reference = {normalized(original.field(row, name)).strip() for name in ("ENGLISH", "AMERICAN")}
    if any(char.isalpha() for char in plain):
        if normalized(existing).strip() in reference:
            reasons.append("same_as_english")
        elif looks_english(plain):
            reasons.append("possible_english")
    return tuple(reasons)


def write_atomic(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix=f".{path.name}.", delete=False) as file:
            temporary = Path(file.name)
            file.write(data)
        temporary.replace(path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def scan(args: argparse.Namespace, original: GameCsv, base: GameCsv) -> None:
    if args.review.exists() and not args.overwrite_review:
        raise PatchError(f"review already exists: {args.review}; use another path or --overwrite-review")
    review_rows = []
    counts: Counter[str] = Counter()
    for key, row in original.records.items():
        prior = base.records.get(key)
        reasons = review_reasons(original, row, base, prior)
        if not reasons:
            continue
        counts.update(reasons)
        kind = original.field(row, "TYPE")
        franchise, context, note = review_context(key[0], kind)
        review_rows.append((franchise, context, *key, kind, ";".join(reasons), original.source(row),
                            base.field(prior, "ENGLISH") if prior else "",
                            base.field(prior, "AMERICAN") if prior else "", "", note,
                            source_digest(original, row)))

    output = io.StringIO(newline="")
    writer = csv.writer(output, quoting=csv.QUOTE_ALL, lineterminator="\r\n")
    writer.writerow(REVIEW_COLUMNS)
    writer.writerows(sorted(review_rows, key=lambda row: tuple(col.casefold() for col in row[:5])))
    # The review file is for editors. Its BOM helps spreadsheet applications
    # identify the encoding; it is independent of the game's output dialect.
    write_atomic(args.review, output.getvalue().encode("utf-8-sig"))
    print(f"{len(review_rows)} review rows -> {args.review}")
    for reason, count in sorted(counts.items()):
        print(f"  {reason}: {count}")
    print(f"  Base rows absent from TU23: {len(base.records.keys() - original.records.keys())}")


def load_edits(path: Path, original: GameCsv) -> dict[tuple[str, str], str]:
    edits = {}
    seen = set()
    with path.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file, strict=True)
        required = {"label", "platform", "translation_ptbr", "source_sha256"}
        if reader.fieldnames is None or not required.issubset(reader.fieldnames) or (
            len(set(reader.fieldnames)) != len(reader.fieldnames)
        ):
            raise PatchError(f"{path}: expected the review CSV header from 'scan'")
        for record in reader:
            if None in record or any(record[key] is None for key in required):
                raise PatchError(f"{path}:{reader.line_num}: invalid review row")
            key = record["label"], record["platform"]
            if key in seen:
                raise PatchError(f"{path}:{reader.line_num}: duplicate review key {key!r}")
            seen.add(key)
            translated = normalized(record["translation_ptbr"])
            if not translated.strip():
                continue
            row = original.records.get(key)
            if row is None or record["source_sha256"] != source_digest(original, row):
                raise PatchError(f"{path}:{reader.line_num}: source for {key!r} changed; rescan TU23")
            if broken_text(translated) or tokens(translated) != tokens(original.source(row)):
                raise PatchError(f"{path}:{reader.line_num}: {key!r} has broken encoding or changed tokens")
            edits[key] = translated
    return edits


def encode_rows(original: GameCsv, rows: list[list[str]]) -> bytes:
    output = io.StringIO(newline="")
    writer = csv.writer(output, quoting=csv.QUOTE_ALL, lineterminator=original.newline)
    writer.writerow(original.header)
    writer.writerows(rows)
    contents = output.getvalue()
    if not original.trailing_newline:
        contents = contents.removesuffix(original.newline)
    return contents.encode(original.encoding)


def quoted_size(text: str) -> int:
    # The outer quotes are constant; embedded quotes are escaped by doubling.
    return len(text.encode("utf-8")) + text.count('"')


def fit_xbox360_languages(original: GameCsv, rows: list[list[str]], excess: int) -> int:
    """Reclaim space from foreign-language cells on explicitly excluded platforms."""
    other_platforms = {"ps3", "ps4", "xboxone", "wiiu", "steam", "pc", "durango", "nx", "switch"}
    other_languages = ("DANISH", "FRENCH CANADIAN", "DUTCH", "FRENCH",
                       "GERMAN", "SPANISH", "ITALIAN", "MEXICAN")
    platform = original.columns["PLATFORM"]
    unused_rows = [row for row in rows if row and row[platform].casefold() in other_platforms]
    trimmed = 0
    for name in other_languages:
        if name not in original.columns:
            continue
        column = original.columns[name]
        for row in unused_rows:
            if not row[column]:
                continue
            excess -= quoted_size(row[column])
            row[column] = ""
            trimmed += 1
            if excess <= 0:
                return trimmed
    return trimmed


def fit_community_rows(original: GameCsv, rows: list[list[str]], candidates: list[tuple[int, int]],
                       excess: int) -> int:
    """Recover space with the fewest reversions of unreviewed community rows."""
    deferred = 0
    for increase, index in sorted(candidates, reverse=True):
        rows[index] = original.rows[index]
        deferred += 1
        excess -= increase
        if excess <= 0:
            break
    return deferred


def merge(args: argparse.Namespace, original: GameCsv, base: GameCsv) -> None:
    edits = load_edits(args.review, original)
    rows = []
    candidates = []
    american = original.columns["AMERICAN"]
    kept = 0
    unresolved = 0
    for index, row in enumerate(original.rows):
        result = list(row)
        if any(row):
            from_base = False
            key = original.key(row)
            prior = base.records.get(key)
            reasons = review_reasons(original, row, base, prior)
            translation = edits.get(key)
            if translation is None:
                unresolved += bool(reasons)
                if prior is not None and set(reasons) <= {"same_as_english", "possible_english"}:
                    translation = base.field(prior, "AMERICAN")
                    kept += 1
                    from_base = True
            if translation is not None and original.field(row, "TYPE").casefold() == "subtitle":
                translation = subtitle_punctuation(translation)
            if translation is None and not original.field(row, "AMERICAN").strip():
                translation = original.source(row)
            if translation is not None:
                result[american] = normalized(translation).replace("\n", original.newline)
                increase = quoted_size(result[american]) - quoted_size(row[american])
                if from_base and increase > 0:
                    candidates.append((increase, index))
        rows.append(result)
    if args.require_complete and unresolved:
        raise PatchError(f"{unresolved} review rows are unresolved; fill translation_ptbr or merge without --require-complete")

    data = encode_rows(original, rows)
    trimmed = 0
    if len(data) > args.max_bytes and args.compact_xbox360:
        trimmed = fit_xbox360_languages(original, rows, len(data) - args.max_bytes)
        data = encode_rows(original, rows)
    deferred = 0
    if len(data) > args.max_bytes and args.fit_community and not args.require_complete:
        deferred = fit_community_rows(original, rows, candidates, len(data) - args.max_bytes)
        data = encode_rows(original, rows)
    if len(data) > args.max_bytes:
        raise PatchError(f"TEXT.CSV requires {len(data)} bytes; PATCH.DAT slot allows {args.max_bytes}. "
                         "Shorten the translations and try again.")

    manifest_path = args.output_mod / "mod.json"
    target = args.output_mod / CSV_PATH
    input_paths = {path.resolve() for path in (args.original, args.base, args.review)}
    if target.resolve() in input_paths:
        raise PatchError("the output would overwrite an input file")
    manifest = {
        "name": "LEGO Dimensions PT-BR (complemento local)",
        "author": "TheDoctorDev and local translators",
        "version": "1.0.0",
        "platform": "x360",
        "description": "Brazilian Portuguese text with local TU23 updates",
        "generated_by": "ptbr_patch_builder",
    }
    if args.output_mod.exists() and any(args.output_mod.iterdir()):
        existing_manifest = (json.loads(manifest_path.read_text(encoding="utf-8"))
                             if manifest_path.is_file() else {})
        if not isinstance(existing_manifest, dict) or (
            existing_manifest.get("generated_by") != manifest["generated_by"]
        ):
            raise PatchError(f"output directory belongs to another mod: {args.output_mod}")
    write_atomic(target, data)
    if not manifest_path.exists():
        write_atomic(manifest_path, (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    print(f"PT-BR mod -> {args.output_mod} ({len(data)}/{args.max_bytes} bytes)")
    print(f"  {len(edits)} reviewed translations, {kept - deferred} retained from the base, "
          f"{unresolved} still flagged")
    if deferred:
        print(f"  {deferred} unreviewed rows use the original text to fit the archive slot")
    if trimmed:
        print(f"  {trimmed} foreign-language cells omitted on rows exclusive to other platforms")


def positive_bytes(value: str) -> int:
    try:
        size = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError("expected the decimal slot size in bytes") from None
    if size <= 0:
        raise argparse.ArgumentTypeError("expected a positive slot size in bytes")
    return size


def check_font(font: Path, text: Path | None) -> int:
    # FT2tools exports a list of glyph records with a decoded `char` field.
    content = json.loads(font.read_text(encoding="utf-8-sig"))
    if not isinstance(content, dict) or not isinstance(content.get("chars"), list):
        raise PatchError(f"{font}: expected an FT2tools JSON export with a chars list")
    required = set(PTBR_GLYPHS)
    if text:
        game_csv = read_game_csv(text)
        for row in game_csv.records.values():
            if game_csv.field(row, "PLATFORM").casefold() not in {"all", "x360"}:
                continue
            dialogue = TOKENS.sub("", normalized(game_csv.field(row, "AMERICAN")))
            required.update(ch for ch in dialogue if unicodedata.name(ch, "").startswith("LATIN ")
                            and not ch.isascii())
    visible = {entry["char"] for entry in content["chars"] if isinstance(entry, dict)
               and isinstance(entry.get("char"), str) and "special" not in entry
               and all(axis in entry for axis in ("x", "y", "width"))}
    missing = sorted(required - visible)
    if missing:
        print("Missing visible glyphs: " + " ".join(f"{char} (U+{ord(char):04X})" for char in missing))
        return 1
    print(f"{len(required)} required Latin glyphs found in {font}")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    analyze = commands.add_parser("scan", help="create the grouped review CSV")
    build = commands.add_parser("merge", help="write a single Xbox 360 mod directory")
    font = commands.add_parser("check-font", help="check the glyph map of a locally exported TT font")
    font.add_argument("--font-json", type=Path, required=True, help="FT2tools JSON export")
    font.add_argument("--text", type=Path, help="also check accented Latin glyphs used in this TEXT.CSV")
    for subcommand in (analyze, build):
        subcommand.add_argument("--original", type=Path, required=True, help="vanilla TU23 TEXT.CSV")
        subcommand.add_argument("--base", type=Path, default=DEFAULT_BASE, help="community PT-BR TEXT.CSV")
        subcommand.add_argument("--review", type=Path, default=DEFAULT_REVIEW, help="local review CSV")
    analyze.add_argument("--overwrite-review", action="store_true", help="replace an existing review file")
    build.add_argument("--output-mod", type=Path, default=DEFAULT_MOD, help="destination mod directory")
    build.add_argument("--max-bytes", type=positive_bytes, required=True,
                       help="original PATCH.DAT entry's stored size (z= from modcli extract)")
    build.add_argument("--require-complete", action="store_true", help="reject any unresolved review rows")
    build.add_argument("--fit-community", action="store_true",
                       help="keep reviewed translations and defer the largest unreviewed rows if needed")
    build.add_argument("--compact-xbox360", action="store_true",
                       help="fit the runtime slot by trimming unused languages on non-Xbox-360 rows")
    args = parser.parse_args(argv)
    try:
        if args.command == "check-font":
            return check_font(args.font_json, args.text)
        if args.original.resolve() == args.base.resolve():
            raise PatchError("give separate vanilla TU23 and community translation inputs")
        original = read_game_csv(args.original)
        base = read_game_csv(args.base)
        if args.command == "scan":
            if args.review.resolve() in {args.original.resolve(), args.base.resolve()}:
                raise PatchError("the review would overwrite an input file")
            scan(args, original, base)
        else:
            merge(args, original, base)
    except (OSError, csv.Error, ValueError) as error:
        print(f"ptbr_patch_builder: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
