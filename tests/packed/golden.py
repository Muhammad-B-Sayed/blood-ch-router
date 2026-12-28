"""Independent hand fixtures. Compare with frozen bytes, never with router output."""
import hashlib
import json
from pathlib import Path
import struct
import zlib

PIN = Path(__file__).with_name("bytes.json")
MAX = 2**32 - 1


def words(*values):
    return struct.pack("<" + "I" * len(values), *values)


# Fields and section positions were derived by hand. The chain fixture
# contracts 1 and 2 on 0->1->2->3. Each direction includes a shortcut.
CASES = {
    "empty": (
        (0, 0, 0, 0, 0), 208, (192, 192, 192, 200, 208, 208, 208, 208),
        (b"", b"", words(0), words(0), b"", b"", b"", b""),
    ),
    "singleton": (
        (1, 0, 0, 0, 0), 224, (192, 200, 208, 216, 224, 224, 224, 224),
        (words(0), words(0), words(0, 0), words(0, 0), b"", b"", b"", b""),
    ),
    "arc": (
        (2, 1, 1, 1, 0), 272, (192, 200, 208, 224, 240, 256, 256, 272),
        (words(0, 1), words(0, 1), words(0, 1, 1), words(0, 0, 0),
         struct.pack("<IIQ", 1, 0, 7), b"", words(0, 1, 7), b""),
    ),
    # Contract 1 before 0 and 2. Shortcut 3 replaces the costlier ID 1.
    "replacement": (
        (3, 3, 4, 2, 1), 376, (192, 208, 224, 240, 256, 288, 304, 344),
        (words(1, 0, 2), words(1, 0, 2), words(0, 1, 2, 2), words(0, 1, 1, 1),
         struct.pack("<IIQIIQ", 2, 2, 1, 2, 3, 2),
         struct.pack("<IIQ", 1, 0, 1),
         words(0, 1, 1, 0, 2, 5, 1, 2, 1),
         struct.pack("<Q6I", 2, 0, 2, 1, 0, 2, 0)),
    ),
    # Force 1,3,0,2. ID 6 supersedes shortcut 4. The first forward
    # row visits external 3 before 2 because their ranks are 1 and 3.
    "nested": (
        (4, 4, 7, 4, 2), 512, (192, 208, 224, 248, 272, 336, 368, 416),
        (words(2, 0, 3, 1), words(1, 3, 0, 2), words(0, 2, 3, 4, 4), words(0, 1, 2, 2, 2),
         struct.pack("<IIQIIQIIQIIQ", 1, 2, 1, 3, 1, 5, 3, 3, 1, 3, 6, 3),
         struct.pack("<IIQIIQ", 2, 0, 1, 2, 5, 2),
         words(0, 1, 1, 1, 2, 5, 1, 3, 1, 3, 2, 1),
         struct.pack("<Q6IQ6IQ6I", 6, 0, 2, 1, 0, 1, 0, 2, 0, 3, 1, 0, 2, 0, 3, 0, 2, 3, 5, 3, 0)),
    ),
    "chain": (
        (4, 3, 5, 3, 2), 456, (192, 208, 224, 248, 272, 320, 352, 392),
        (words(2, 0, 1, 3), words(1, 2, 0, 3), words(0, 1, 2, 3, 3), words(0, 1, 2, 2, 2),
         struct.pack("<IIQIIQIIQ", 1, 1, MAX, 3, 2, 1, 3, 4, 2*MAX+1),
         struct.pack("<IIQIIQ", 2, 0, MAX, 2, 3, 2*MAX),
         words(0, 1, MAX, 1, 2, MAX, 2, 3, 1),
         struct.pack("<Q6IQ6I", 2*MAX, 0, 2, 1, 0, 1, 0, 2*MAX+1, 0, 3, 2, 3, 2, 0)),
    ),
}


def files():
    for name, (counts, size, starts, sections) in CASES.items():
        n, m = counts[:2]
        coords = b"".join(struct.pack("<ii", -74000000+i, 40900000-i) for i in range(n))
        for flag in (0, 1):
            coord_digest = hashlib.sha256(coords).digest() if flag else bytes(32)
            identity = hashlib.sha256(b"CH01DATA" + words(n, m, flag, 0) + coord_digest + sections[6]).digest()
            data = bytearray(size)
            struct.pack_into("<4sHH6I9Q", data, 0, b"CH01", 1, 192, flag, *counts, size, *starts)
            data[104:136], data[136:168] = identity, coord_digest
            for start, section, end in zip(starts, sections, starts[1:] + (size,), strict=True):
                assert start % 8 == 0 and 0 <= end - start - len(section) < 8
                data[start:start+len(section)] = section
            struct.pack_into("<I", data, 168, zlib.crc32(data))
            if flag:
                yield name + ".co01", b"CO01" + struct.pack("<HHII", 1, 48, n, 0) + identity + coords
            yield name + (".ch01" if flag else "-bare.ch01"), bytes(data)


if __name__ == "__main__":
    assert zlib.crc32(b"123456789") == 0xCBF43926
    expected = json.loads(PIN.read_text())
    actual = {name: data.hex() for name, data in files()}
    if expected != actual:
        raise SystemExit("independent file fixtures differ from the frozen bytes")
    print(f"{len(actual)} frozen files match the hand-specified fields")
