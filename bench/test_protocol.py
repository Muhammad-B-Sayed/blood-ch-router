"""Run under the Blood profile. All timing inputs here are synthetic."""

from collections import Counter
import gzip
import struct
import tempfile
from pathlib import Path
import unittest
from audit import records
from measure import rotation, summary, Trace
from qualify import index_hash
from tune import evaluate, decision, orders


class Protocol(unittest.TestCase):
    def test_nearest_rank(self):
        stats = summary(range(1, 10001))
        self.assertEqual(stats, {"mean": 5000.5, "median": 5000, "p95": 9500, "p99": 9900})
        self.assertNotIn("p99", summary(range(1, 257)))
        self.assertEqual(summary(range(1, 129))["p95"], 122)

    def test_balanced(self):
        for k in range(1, 21):
            engines = list(range(k))
            rows = list(rotation(engines))
            self.assertEqual(rows[k], engines[::-1])
            self.assertEqual(len(rows), 2 * k)
            for col in zip(*rows):
                self.assertEqual(Counter(col), Counter(engines * 2))
        for col in zip(*orders()):
            self.assertEqual(Counter(col), Counter("ABC" * 3))

    def test_decision(self):
        def trial(v, b=100, n=9):
            return evaluate([dict(A=100, B=b, C=v if i < n else 110) for i in range(9)])

        self.assertTrue(trial(97, n=8)["accept"])
        self.assertFalse(trial(97, n=7)["accept"])
        self.assertFalse(trial(98)["accept"])
        self.assertFalse(trial(96, 98)["accept"])
        self.assertFalse(decision(dict(a=trial(95), b=trial(100), c=trial(100), d=trial(103))))
        self.assertTrue(decision(dict(a=trial(95), b=trial(100), c=trial(100), d=trial(102))))

    def test_damaged_log(self):
        with tempfile.TemporaryDirectory() as folder:
            trace = Trace(Path(folder) / "test")
            samples = [1] * 2048
            with trace.write() as emit:
                emit(dict(group="tune", count=len(samples), wall=2048, **summary(samples)), samples)
            self.assertEqual(len(list(records(trace.folder))), 1)
            with gzip.open(trace.folder / "samples.bin.gz", "ab") as f:
                f.write(b"!")
            with self.assertRaisesRegex(ValueError, "unaccounted"):
                list(records(trace.folder))

    def test_serialization_padding(self):
        with tempfile.TemporaryDirectory() as folder:
            f = Path(folder) / "rk"
            data = bytearray(struct.pack("<Q", 0x436F6E7448696572) + bytes(24))
            f.write_bytes(data)
            original = index_hash("rk", f)
            for pos in range(8, len(data)):
                other = data.copy()
                other[pos] ^= 1
                f.write_bytes(other)
                self.assertEqual(original == index_hash("rk", f), 20 <= pos < 24)


if __name__ == "__main__":
    unittest.main()
