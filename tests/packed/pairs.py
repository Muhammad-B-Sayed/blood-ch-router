"""Freeze independent query inputs. Inputs are external vertex IDs."""
import hashlib
import struct


def uniform(n, label):
    limit = (2**32 // n) * n
    i = 0
    while True:
        data = hashlib.sha256(label.encode('ascii') + struct.pack('<Q', i)).digest()
        i += 1
        for word, in struct.iter_unpack('<I', data):
            if word < limit:
                yield word % n


def take_pairs(n, region, kind, count, excluded):
    values = uniform(n, f'router-v1/{region}/{kind}')
    pairs = []
    while len(pairs) < count:
        pair = next(values), next(values)
        if pair[0] == pair[1] or pair in excluded:
            continue
        excluded.add(pair)
        pairs.append(pair)
    return pairs


if __name__ == '__main__':
    for region, n in [('NY', 264346), ('BAY', 321270)]:
        used = set()
        for kind, size in [('warm',1024), ('tune',2048), ('final',10000)]:
            pairs = take_pairs(n, region, kind, size, used)
            digest = hashlib.sha256(b''.join(struct.pack('<II', *pair) for pair in pairs))
            print(region, kind, len(pairs), len(set(u for u,v in pairs)), digest.hexdigest())
