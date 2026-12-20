"""Read the game partition of an Xbox XDVDFS image, without mounting it."""

import os
import shutil
import struct

SECTOR = 2048
MAGIC = b"MICROSOFT*XBOX*MEDIA"
PARTITIONS = (0, 0x0FD90000, 0x02080000, 0x18300000)
ENTRY = struct.Struct("<HHIIBB")


class MediaError(ValueError):
    pass


def xex_identity(source, offset, size):
    # The execution-info optional header holds the disc and title identities.
    source.seek(offset)
    header = source.read(min(size, 24))
    if len(header) != 24 or header[:4] != b"XEX2":
        return None
    header_size = int.from_bytes(header[8:12], "big")
    count = int.from_bytes(header[20:24], "big")
    table_end = 24 + 8 * count
    if count > 4096 or not table_end <= header_size <= size:
        return None
    for key, pointer in struct.iter_unpack(">II", source.read(8 * count)):
        if key == 0x40006 and table_end <= pointer <= header_size - 16:
            source.seek(offset + pointer)
            media, _, _, title = struct.unpack(">IIII", source.read(16))
            return title, media
    return None


class DiscImage:
    """Follow bounded directory trees and stream only validated file extents."""

    def __init__(self, source):
        self.source = source
        self.size = os.fstat(source.fileno()).st_size
        self.files = {}
        self.directories = []
        self.directory_tables = set()
        self.entry_count = 0
        for offset in PARTITIONS:
            source.seek(offset + 32 * SECTOR)
            descriptor = source.read(SECTOR)
            if descriptor.startswith(MAGIC) and descriptor.endswith(MAGIC):
                self.base = offset
                sector, length = struct.unpack_from("<II", descriptor, len(MAGIC))
                self.read_directory((), sector, length)
                return
        raise MediaError("A imagem não contém uma partição Xbox XDVDFS reconhecida.")

    def extent(self, sector, length):
        offset = self.base + sector * SECTOR
        if length and (sector < 33 or offset + length > self.size):
            raise MediaError("A imagem Xbox contém um arquivo truncado ou uma posição inválida.")
        return offset

    def read_directory(self, parent, sector, size):
        if not size:
            return
        if len(parent) > 64 or sector in self.directory_tables or size > 256 * 1024:
            raise MediaError("A imagem Xbox contém uma tabela de diretório inválida.")
        self.directory_tables.add(sector)
        self.source.seek(self.extent(sector, size))
        table = self.source.read(size)
        pending, visited, names = [0], set(), set()
        while pending:
            node = pending.pop()
            if node in visited or node + ENTRY.size > len(table) or self.entry_count >= 100_000:
                raise MediaError("A imagem Xbox contém uma árvore de arquivos inválida.")
            visited.add(node)
            self.entry_count += 1
            left, right, start, length, attributes, name_length = ENTRY.unpack_from(table, node)
            begin, end = node + ENTRY.size, node + ENTRY.size + name_length
            if end > len(table):
                raise MediaError("A imagem Xbox contém um nome de arquivo truncado.")
            raw_name = table[begin:end]
            try:
                name = raw_name.decode("utf-8")
            except UnicodeDecodeError:
                name = raw_name.decode("cp1252", errors="replace")
            key = name.casefold()
            if (key in names or name in ("", ".", "..")
                    or any(char < " " or char in "/\\:" for char in name)):
                raise MediaError("A imagem Xbox contém um nome de caminho inválido ou duplicado.")
            names.add(key)
            pending.extend(child * 4 for child in (left, right) if child)
            if not parent and key == "$systemupdate":
                continue
            path = (*parent, name)
            if attributes & 0x10:
                self.directories.append(path)
                self.read_directory(path, start, length)
            else:
                self.files[path] = (self.extent(start, length), length)

    def extract(self, destination, required, identity, report):
        roots = {path[0].casefold(): info for path, info in self.files.items() if len(path) == 1}
        missing = [name for name in required if name.casefold() not in roots]
        if missing:
            raise MediaError(f"Faltam arquivos do disco na ISO: {', '.join(missing)}.")
        if xex_identity(self.source, *roots["default.xex"]) != identity:
            raise MediaError("A ISO não contém o disco Xbox 360 com Media ID 72B1DD2A.")
        total = sum(length for _, length in self.files.values())
        if total > self.size or total > shutil.disk_usage(destination).free:
            raise MediaError("A ISO tem tamanhos inválidos ou falta espaço para extrair o disco.")
        for path in self.directories:
            destination.joinpath(*path).mkdir()
        for path, (offset, length) in self.files.items():
            report(f"Extraindo ISO • {'/'.join(path)}")
            self.source.seek(offset)
            with destination.joinpath(*path).open("xb") as output:
                remaining = length
                while remaining:
                    data = self.source.read(min(remaining, 2 * 1024 * 1024))
                    if not data:
                        raise MediaError("A leitura da ISO terminou antes do fim do arquivo.")
                    output.write(data)
                    remaining -= len(data)
