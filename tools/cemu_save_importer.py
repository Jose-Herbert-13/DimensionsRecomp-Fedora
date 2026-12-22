#!/usr/bin/env python3
"""Stage a complete Cemu LEGO Dimensions slot for an existing Recompiled slot."""

import argparse
from pathlib import Path
import re
import shutil
import struct
import tempfile


# Format reference: https://github.com/NeverCookFirst/DimensionsSaveConverter
# The outer header is big-endian on both consoles. The progress records use
# little-endian words and already share the same PowerPC 64-bit word order.
HEADER = struct.Struct(">6I")
WORD = struct.Struct("<I")
MAGIC = 0x502C3F10
CHUNK_MAGIC = 0x4DEE7E53
RECORD_END = 123456789
MAIN_ANCHOR = 0xD02558B0
NATIVE_COUNTERS = 0x5081EB33
DLC_INDICES = tuple(index for index in range(31) if index != 14)


def read_blob(path, revision, size):
    with path.open("rb") as stream:
        header = stream.read(HEADER.size)
        if len(header) != HEADER.size:
            raise ValueError(f"{path.name}: incomplete save header")
        version, signature, reserved, magic, checksum, length = HEADER.unpack(header)
        if (version, signature, reserved, magic, length) != (revision, MAGIC + revision, 0, MAGIC, size):
            raise ValueError(f"{path.name}: unexpected save revision, signature or length")
        payload = stream.read(size + 1)
    if len(payload) != size:
        raise ValueError(f"{path.name}: unexpected file size")
    return checksum, payload


def inspect_records(payload, chunk_offset):
    magic, count, _, index_size = struct.unpack_from("<4I", payload, chunk_offset)
    cursor = chunk_offset + 20 + index_size
    if magic != CHUNK_MAGIC or not 1 <= count <= (len(payload) - cursor + 8) // 12:
        raise ValueError("invalid save chunk header")
    records = []
    for _ in range(count - 1):
        if cursor + 12 > len(payload):
            raise ValueError("truncated progress record")
        key, size = struct.unpack_from("<II", payload, cursor)
        terminator = cursor + 8 + size
        if terminator + 4 > len(payload) or WORD.unpack_from(payload, terminator)[0] != key:
            raise ValueError("invalid progress record length or terminator")
        cursor = terminator + 4
        records.append((key, cursor))
    if cursor + 4 > len(payload) or WORD.unpack_from(payload, cursor)[0] != RECORD_END:
        raise ValueError("missing end-of-records marker")
    if any(payload[cursor + 4:]):
        raise ValueError("unexpected data after the end-of-records marker")
    return records


def pack_native(payload, checksum):
    # The PowerPC loader accepts the original checksum word. Preserve it, as
    # the upstream converter does, including in the legacy prefix.
    return HEADER.pack(13, MAGIC + 13, 0, MAGIC, checksum, len(payload)) + payload


def convert_progress(source):
    checksum, main = read_blob(source / "V2GAME0", 12, 308809)
    legacy_checksum, legacy = read_blob(source / "GAME0", 12, 100381)
    if legacy_checksum != checksum or legacy != main[:len(legacy)]:
        raise ValueError("GAME0 is not the legacy prefix of V2GAME0")

    records = inspect_records(main, 1080)
    anchors = [end for key, end in records if key == MAIN_ANCHOR]
    if len(anchors) != 1 or any(key == NATIVE_COUNTERS for key, _ in records):
        raise ValueError("unexpected Wii U main record layout")
    anchor = anchors[0]
    counter_record = struct.pack("<II24xI", NATIVE_COUNTERS, 24, NATIVE_COUNTERS)
    native = bytearray(main[:anchor] + counter_record + main[anchor:])
    WORD.pack_into(native, 1084, len(records) + 2)
    if any(native[308045:]):
        raise ValueError("the native size would truncate main progress")
    native = bytes(native[:308045])
    inspect_records(native, 1080)
    files = {
        "V2GAME01": pack_native(native, checksum),
        "GAME01": pack_native(native[:100417], checksum),
    }
    # Wii U is zero-based. The unused Wii U index 14 maps to Xbox slot 15.
    expected = {f"DLC{index}" for index in DLC_INDICES}
    received = {path.name for path in source.iterdir() if re.fullmatch(r"DLC[0-9]+", path.name)}
    if received != expected:
        raise ValueError(f"unexpected DLC set (missing: {sorted(expected - received)}, "
                         f"extra: {sorted(received - expected)})")
    for index in DLC_INDICES:
        dlc_checksum, payload = read_blob(source / f"DLC{index}", 12, 234805)
        inspect_records(payload, 8)
        files[f"DLC{index + 1:02}"] = pack_native(payload + bytes(12), dlc_checksum)
    return files


def stage_slot(source, template, output):
    if template.parent.name != "00000001" or not re.fullmatch(r"savegame_[123]", template.name):
        raise ValueError("template must be a Recompiled 00000001/savegame_[1-3] folder")
    if output.exists() or output.is_symlink():
        raise FileExistsError(f"output already exists: {output}")
    read_blob(template / "V2GAME01", 13, 308045)
    header = template.parent.parent / "Headers" / "00000001" / f"{template.name}.header"
    content = header.read_bytes()
    if (len(content) != 0x148 or struct.unpack_from(">II", content) != (1, 1)
            or content[0x108:0x132].rstrip(b"\x00") != template.name.encode("ascii")
            or struct.unpack_from(">I", content, 0x140)[0] != 0x5752084B):
        raise ValueError("template has an invalid Recompiled save header")
    options = [path for path in template.iterdir()
               if path.is_file() and re.fullmatch(r"(?:OPTS|OPTSC|FEOPTS|GLOBAL)[0-9]{2}", path.name)]
    if not any(path.name == "OPTS01" for path in options):
        raise ValueError("template lacks game-created OPTS01")
    files = convert_progress(source)
    with tempfile.TemporaryDirectory(prefix=".cemu-import-", dir=output.parent) as temporary:
        staged = Path(temporary) / "slot"
        slot = staged / "00000001" / template.name
        slot.mkdir(parents=True)
        headers = staged / "Headers" / "00000001"
        headers.mkdir(parents=True)
        (headers / header.name).write_bytes(content)
        for path in options:
            shutil.copy2(path, slot / path.name)
        for name, data in files.items():
            (slot / name).write_bytes(data)
        staged.rename(output)
    return len(files)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cemu_slot", type=Path, help="extracted Cemu Slot folder containing V2GAME0")
    parser.add_argument("template", type=Path, help="existing Recompiled 00000001/savegame_N folder")
    parser.add_argument("output", type=Path, help="new staging folder for the slot and its metadata")
    args = parser.parse_args()
    try:
        count = stage_slot(args.cemu_slot, args.template, args.output)
    except (OSError, ValueError, struct.error) as error:
        parser.exit(1, f"Import failed: {error}\n")
    print(f"Staged {count} progress files in {args.output}. The original slots were left in place.")


if __name__ == "__main__":
    main()
