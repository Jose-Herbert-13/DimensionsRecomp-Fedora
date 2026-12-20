"""Keyboard-friendly client for ReXGlue's local Toy Pad listener."""

import argparse
import hashlib
import os
import socket
import struct


FIGURES = (
    ("batman", "Batman", 1),
    ("gandalf", "Gandalf", 2),
    ("wyldstyle", "Wyldstyle", 3),
    ("batmobile", "Batmóvel", 1006),
    ("blank", "Disco vazio", 0),
)
PADS = {"left": 2, "center": 1, "right": 3}
PAD_LABELS = {2: "Esquerda", 1: "Centro", 3: "Direita"}
MASK32 = 0xFFFFFFFF


def make_tag(figure_id):
    # Use a stable synthetic UID for each figure. No NFC dumps are required.
    uid = b"\x04" + hashlib.blake2s(str(figure_id).encode(), digest_size=6).digest()
    tag = bytearray(180)
    tag[:3] = uid[:3]
    tag[3] = 0x88 ^ uid[0] ^ uid[1] ^ uid[2]
    tag[4:8] = uid[3:]
    tag[8] = uid[3] ^ uid[4] ^ uid[5] ^ uid[6]
    tag[9:16] = bytes.fromhex("480000e1101200")
    if figure_id >= 1000:
        struct.pack_into("<I", tag, 0x90, figure_id)
        tag[0x99] = 1
    elif figure_id:
        # Match ReXGlue's GenerateFigureKey/Encrypt implementation for virtual tags.
        key_words = []
        for count in range(3, 7):
            material = bytearray(uid + bytes.fromhex("b7d5d7e6e7ba3ca8d8754768cf23e9feaa"))
            material[count * 4 - 1] = 0xAA
            word = 0
            for (part,) in struct.iter_unpack("<I", material[:count * 4]):
                rotated25 = (word >> 25) | ((word << 7) & MASK32)
                rotated10 = (word >> 10) | ((word << 22) & MASK32)
                word = (part + rotated25 + rotated10 - word) & MASK32
            key_words.append(word)
        a, b, c, d = key_words
        left = right = figure_id
        total = 0
        for _ in range(32):
            total = (total + 0x9E3779B9) & MASK32
            left = (left + (((right << 4) + a) ^ (right + total) ^ ((right >> 5) + b))) & MASK32
            right = (right + (((left << 4) + c) ^ (left + total) ^ ((left >> 5) + d))) & MASK32
        struct.pack_into("<II", tag, 0x90, left, right)
    return bytes(tag)


def connect(timeout):
    port = 9191
    for name in ("REXGLUE_TOYPAD_PORT", "XENIA_TOYPAD_PORT"):
        value = os.environ.get(name, "")
        if value.isdecimal() and 1 <= int(value) <= 65535:
            port = int(value)
            break
    return socket.create_connection(("127.0.0.1", port), timeout=timeout)


def send(packet):
    with connect(1.5) as connection:
        connection.sendall(packet)
        while connection.recv(16):
            pass


def read_lights():
    with connect(0.15) as connection:
        connection.sendall(bytes((4, 0, 0, 0, 0)))
        with connection.makefile("rb") as stream:
            response = stream.read(40)
    if len(response) != 40 or response[0] != ord("L") or response[2:4] != bytes((2, 3)):
        raise OSError("Invalid Toy Pad LED response")
    return {response[offset]: tuple(response[offset + 2:offset + 5])
            for offset in range(4, 40, 12)}


def load_tag(index, pad, figure_id):
    send(bytes((1, pad, index, 0, 0)) + make_tag(figure_id) + b"\0\0")


def place(index, pad):
    load_tag(index, pad, FIGURES[index][2])


def show():
    if __package__:
        from .fedora_toypad_window import run
    else:
        from fedora_toypad_window import run
    return run(FIGURES, PAD_LABELS, load_tag, send, read_lights)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--place", choices=[row[0] for row in FIGURES])
    parser.add_argument("--pad", choices=PADS, default="left")
    args = parser.parse_args()
    if args.place is None:
        return show()
    index = next(i for i, row in enumerate(FIGURES) if row[0] == args.place)
    place(index, PADS[args.pad])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
