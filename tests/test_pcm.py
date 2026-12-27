from array import array
import math
import unittest

from pcm import compare


class AudioSamples(unittest.TestCase):
    def test_equal(self):
        data = array('f', [.25]) * 176400
        self.assertEqual(compare(data, data, 44100), (0, 0))

    def test_bad_audio(self):
        data = array('f', [.25]) * 176400
        for other in (data[:-2], data[:-1] + array('f', [math.nan]), data * 2,
                      data[:-1] + array('f', [math.inf]), data[:50], data[:-1] + array('f', [1.01])):
            with self.assertRaises(ValueError):
                compare(data, other, 44100)
