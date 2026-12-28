"""Replay the same typed arrays and query sequence through the native cdylib."""
import ctypes as c
import json
import sys

lib = c.CDLL(sys.argv[1])
pair = [c.c_void_p, c.c_size_t]
lib.ch_validate.argtypes = [c.c_uint32] + pair * 6
lib.ch_route.argtypes = lib.ch_validate.argtypes + [c.c_uint32] * 2 + pair * 11
for fn in (lib.ch_layout_ok, lib.ch_validate, lib.ch_route):
    fn.restype = c.c_uint32


def call(fn, *args):
    status = fn(*args)
    if lib.blood_last_trap_code() or status == 0:
        raise RuntimeError(f"native trap in {fn.__name__}")
    return status


def replay(case):
    buf = c.create_string_buffer(bytes.fromhex(case["bytes"]))
    if c.addressof(buf) % 8:
        raise RuntimeError("native replay requires an eight-byte aligned arena")
    slices = case["ranges"]

    def address(name):
        return c.addressof(buf) + slices[name]["ptr"] - case["base"]

    def arguments(names, limits):
        for name in names:
            yield address(name)
            yield limits.get(name, slices[name]["count"])

    names = list(slices)
    graph = [case["originalCount"], *arguments(names[:6], {})]
    if call(lib.ch_validate, *graph) != case["validation"]:
        raise AssertionError("native validation mismatch")
    for src, dst, limits, expected in case["queries"]:
        work = arguments(names[6:], limits)
        status = call(lib.ch_route, *graph, src, dst, *work)
        actual = [status]
        for name, data in zip(("header", "nodes", "edges"), expected[1:], strict=True):
            actual.append(c.string_at(address(name), len(bytes.fromhex(data))).hex())
        if actual != expected:
            raise AssertionError(f"native {src}->{dst} {limits}: {actual} != wasm {expected}")


if sys.byteorder != "little" or call(lib.ch_layout_ok) != 1:
    raise RuntimeError("incompatible host record layout")
for case in json.load(sys.stdin):
    replay(case)
