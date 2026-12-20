"""Import the supplemental update files shipped with the upstream installer."""

import hashlib
from pathlib import Path
import shutil
import struct
import tempfile
from urllib.request import urlopen
from zipfile import ZipFile


RELEASE_URL = (
    "https://github.com/NeverCookFirst/DimensionsRecomp/releases/download/"
    "v0.1.38/DimensionsRecompiled-Setup.exe"
)
INSTALLER_HASH = "e9c23cd75ffce9b90e90bdc411d6b0084155cda398548baed36a0a2bf7f16d9c"
INSTALLER_SIZE = 322021827
ARCHIVES = {
    "PATCH3.DAT": (9861027, "e2584d8a7bde29c025201cf28c3115ab27c0d860c59a889acd5c0879a2746e49"),
    "PATCH3.HDR": (66979, "8629cb4a10e603911cfd1914de23a11fa27b9bf0098eea97b6ac8634c80ed9a8"),
}


def matches(path, size, expected):
    if not path.is_file() or path.stat().st_size != size:
        return False
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest() == expected


def complete(folder):
    return all(matches(folder / name, *expected) for name, expected in ARCHIVES.items())


def extract_archives(installer, destination):
    if not matches(installer, INSTALLER_SIZE, INSTALLER_HASH):
        raise ValueError("O instalador oficial 0.1.38 falhou na verificação SHA-256.")
    # The appended ZIP uses offsets relative to its payload and ends at RXPAYLD1.
    # zipfile handles both the prepended PE image and the 16-byte footer.
    with installer.open("rb") as stream:
        stream.seek(-16, 2)
        signature, length = struct.unpack("<8sQ", stream.read(16))
    if signature != b"RXPAYLD1" or not 0 < length < INSTALLER_SIZE - 16:
        raise ValueError("O instalador oficial não contém o pacote de atualização esperado.")
    with ZipFile(installer) as archive:
        entries = {entry.filename.replace("\\", "/"): entry for entry in archive.infolist()}
        for name, (size, _) in ARCHIVES.items():
            entry = entries.get(f"update/{name}")
            if entry is None or entry.file_size != size:
                raise ValueError(f"{name} está ausente ou incompleto no instalador oficial.")
            with archive.open(entry) as stream, (destination / name).open("xb") as output:
                shutil.copyfileobj(stream, output)
    if not complete(destination):
        raise ValueError("Os arquivos extras falharam na verificação SHA-256.")


def copy_archives(source, destination):
    with tempfile.TemporaryDirectory(dir=destination, prefix=".patch3-") as temporary:
        work = Path(temporary)
        for name in ARCHIVES:
            shutil.copyfile(source / name, work / name)
        for name in ARCHIVES:
            (work / name).replace(destination / name)


def ensure_official_update(cache, base, modded, announce, installer=None):
    # Stage beside the base update. Never change the input ISO or TU23.
    if not complete(base):
        cache.mkdir(parents=True, exist_ok=True)
        if not complete(cache):
            with tempfile.TemporaryDirectory(dir=cache, prefix=".official-") as temporary:
                work = Path(temporary)
                if installer is None:
                    announce("Baixando o instalador oficial para obter os arquivos extras do Recomp.")
                    installer = work / "DimensionsRecompiled-Setup.exe"
                    with urlopen(RELEASE_URL, timeout=45) as response, installer.open("xb") as output:
                        remaining = INSTALLER_SIZE + 1
                        while remaining and (block := response.read(min(remaining, 1024 * 1024))):
                            output.write(block)
                            remaining -= len(block)
                extract_archives(installer, work)
                copy_archives(work, cache)
        copy_archives(cache, base)
    # Keep a complete override pair already installed by a mod.
    if modded != base and not all((modded / name).is_file() for name in ARCHIVES):
        copy_archives(base, modded)
