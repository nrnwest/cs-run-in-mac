"""Перевірити підрахунок кутів на штучних послідовностях."""
import struct
import unittest

from hl32_models import axis, count_pairs


class ModelStats(unittest.TestCase):
    def test_runs_and_constant_axis(self):
        data = bytearray(24)
        struct.pack_into('<H', data, 6, 12)
        struct.pack_into('<BBhhBBh', data, 12, 2, 4, -7, 8, 1, 2, 9)
        self.assertEqual(axis(data, 0, 0, 6), [-7, 8, 8, 8, 9, 9])
        self.assertEqual(axis(data, 0, 1, 6), [0]*6)

    def test_invalid_span(self):
        for valid, total in ((0, 0), (3, 2), (1, 0)):
            data = bytearray(20)
            struct.pack_into('<H', data, 6, 12)
            struct.pack_into('BB', data, 12, valid, total)
            with self.assertRaises(ValueError):
                axis(data, 0, 0, 3)

    def test_counts(self):
        counts = count_pairs([(0, 0, 0), (0, 0, 0), (0.25, 0, 0)])
        self.assertEqual(counts['pairs'], 9)
        self.assertEqual(counts['zero'], 8)
        self.assertEqual(counts['acos'], 1)
