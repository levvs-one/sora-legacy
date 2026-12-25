"""Fails when a program for Windows 7 needs what Windows 7 SP1 lacks.

    imports.py <YY_Thunks_for_Win7.obj> <directory>...

The object defines an import pointer for each function that system lacks, so its
own symbols are the list to look for.
"""

import pathlib
import struct
import sys

LAST_SUBSYSTEM = (6, 1)

# YY-Thunks also wraps these to add newer behaviour; Windows 7 has them.
WRAPPED = {
    "CloseHandle", "CopyContext", "DWriteCreateFactory", "DuplicateHandle", "GetEnabledXStateFeatures",
    "GetFileInformationByHandleEx", "InitializeContext", "LoadLibraryA", "LoadLibraryExA", "LoadLibraryExW", "LoadLibraryW",
    "LocateXStateFeature", "OpenFileById", "ReadFile", "RegCloseKey", "SetXStateFeaturesMask", "WSASocketA", "WSASocketW",
    "WinHttpCloseHandle", "WinHttpSetStatusCallback", "WriteFile",
}


def imports(data):
    """The minimum system and the imported functions by library, delay-loaded ones too."""
    header = struct.unpack_from("<I", data, 60)[0]
    count, optional_size = struct.unpack_from("<H", data, header + 6)[0], struct.unpack_from("<H", data, header + 20)[0]
    optional = header + 24
    wide = struct.unpack_from("<H", data, optional)[0] == 0x20B
    directories, width, by_number = (optional + 112, 8, 1 << 63) if wide else (optional + 96, 4, 1 << 31)
    sections = [struct.unpack_from("<IIII", data, optional + optional_size + 40 * i + 8) for i in range(count)]

    def offset(address):
        for size, start, raw_size, raw in sections:
            if start <= address < start + max(size, raw_size):
                return address - start + raw
        raise ValueError(f"address {address:#x} is outside the sections")

    def text(at):
        return data[at:data.index(0, at)].decode()

    def names(address):
        at = offset(address)
        while value := int.from_bytes(data[at:at + width], "little"):
            yield f"#{value & 0xFFFF}" if value & by_number else text(offset(value) + 2)
            at += width

    found = {}
    # Directory 1 is the import table, 13 the delay-load table.
    for directory, entry, name_at, functions_at, spare_at in ((1, 20, 12, 0, 16), (13, 32, 4, 16, 16)):
        address = struct.unpack_from("<I", data, directories + 8 * directory)[0]
        if not address:
            continue
        at = offset(address)
        while name := struct.unpack_from("<I", data, at + name_at)[0]:
            functions = struct.unpack_from("<I", data, at + functions_at)[0] or struct.unpack_from("<I", data, at + spare_at)[0]
            found.setdefault(text(offset(name)).lower(), set()).update(names(functions))
            at += entry
    return struct.unpack_from("<HH", data, optional + 48), found


def replaced(thunks):
    """The functions the object defines import pointers for; those it only calls are undefined there."""
    big = struct.unpack_from("<HH", thunks) == (0, 0xFFFF)
    table, count = struct.unpack_from("<II", thunks, 48 if big else 8)
    size, section_format = (20, "<i") if big else (18, "<h")
    strings = table + count * size
    names, index = set(), 0
    while index < count:
        at = table + index * size
        if struct.unpack_from(section_format, thunks, at + 12)[0] > 0:
            start = at
            limit = at + 8
            if not struct.unpack_from("<I", thunks, at)[0]:
                start = strings + struct.unpack_from("<I", thunks, at + 4)[0]
                limit = len(thunks)
            end = thunks.find(0, start, limit)
            name = thunks[start:limit if end < 0 else end].decode()
            if name.startswith("__imp_"):
                names.add(name.removeprefix("__imp_"))
        index += 1 + thunks[at + size - 1]
    return names


def missing(data, unknown, shipped):
    """What the image asks for that neither Windows 7 nor the package has."""
    subsystem, found = imports(data)
    problems = [f"needs Windows {subsystem[0]}.{subsystem[1]}"] if subsystem > LAST_SUBSYSTEM else []
    for library, functions in sorted(found.items()):
        if library in shipped:
            continue
        if library.startswith(("api-ms-", "ext-ms-")):
            problems.append(library)
        problems += [f"{library}!{name}" for name in sorted(functions & unknown)]
    return problems


def main(thunks, *directories):
    unknown = replaced(pathlib.Path(thunks).read_bytes()) - WRAPPED
    if not unknown:
        raise SystemExit("no functions found in the YY-Thunks object")
    files = [f for d in directories for f in sorted(pathlib.Path(d).rglob("*")) if f.suffix.lower() in (".exe", ".dll")]
    if not files:
        raise SystemExit("no programs to check")
    shipped = {f.name.lower() for f in files}
    failed = False
    for file in files:
        problems = missing(file.read_bytes(), unknown, shipped)
        failed |= bool(problems)
        print(f"{file}: {'; '.join(problems) or 'ok'}")
    return failed


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
