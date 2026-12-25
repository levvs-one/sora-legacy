"""Fail when a DLL imports a function YY-Thunks knows to be missing on Windows 7."""
import re
import struct
import sys


def imports(path):
    data = open(path, "rb").read()
    pe = struct.unpack_from("<I", data, 60)[0]
    count, optional_size = struct.unpack_from("<H", data, pe + 6)[0], struct.unpack_from("<H", data, pe + 20)[0]
    optional = pe + 24
    if struct.unpack_from("<H", data, optional)[0] != 0x20B:
        raise SystemExit("expected a 64-bit image")
    sections = [struct.unpack_from("<IIII", data, optional + optional_size + 40 * i + 8) for i in range(count)]

    def offset(rva):
        for size, start, raw_size, raw in sections:
            if start <= rva < start + max(size, raw_size):
                return rva - start + raw
        raise ValueError(rva)

    def text(at):
        return data[at:data.index(0, at)].decode()

    def names(rva):
        at = offset(rva)
        while value := struct.unpack_from("<Q", data, at)[0]:
            yield f"#{value & 0xFFFF}" if value >> 63 else text(offset(value) + 2)
            at += 8

    found = {}
    # Directory 1 is the import table, 13 the delay-load table.
    for directory, entry, name_at, thunks_at in ((1, 20, 12, 0), (13, 32, 4, 16)):
        rva = struct.unpack_from("<I", data, optional + 112 + 8 * directory)[0]
        if not rva:
            continue
        at = offset(rva)
        while name := struct.unpack_from("<I", data, at + name_at)[0]:
            library = text(offset(name)).lower()
            found.setdefault(library, set()).update(names(struct.unpack_from("<I", data, at + thunks_at)[0]))
            at += entry
    return struct.unpack_from("<HH", data, optional + 48), found


subsystem, found = imports(sys.argv[1])
# The object for Windows 7 defines an import pointer for each function that system lacks.
known = {name.decode() for name in re.findall(rb"__imp_(\w+)", open(sys.argv[2], "rb").read())}
if not known:
    raise SystemExit("no functions found in the YY-Thunks object")
print("subsystem %d.%d" % subsystem)
bad = []
for library, functions in sorted(found.items()):
    print(library, " ".join(sorted(functions)))
    if library.startswith(("api-ms-", "ext-ms-")):
        bad.append(library)
    bad += [f"{library}!{name}" for name in functions & known]
if subsystem > (6, 1):
    bad.append("subsystem")
print("to review:", " ".join(sorted(bad)) or "nothing")
sys.exit(bool(bad))
