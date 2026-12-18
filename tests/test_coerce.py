import unittest

from signalops.coerce import as_float, as_int


class CoerceTests(unittest.TestCase):
    def test_integers_and_integral_values(self) -> None:
        self.assertEqual(as_int(3), 3)
        self.assertEqual(as_int("42"), 42)
        self.assertEqual(as_int(5.0), 5)
        self.assertEqual(as_int(True), 1)

    def test_rejects_truncation_and_wrong_types(self) -> None:
        with self.assertRaises(ValueError):
            as_int(2.5)
        with self.assertRaises(TypeError):
            as_int(None)
        with self.assertRaises(TypeError):
            as_float([1])

    def test_floats(self) -> None:
        self.assertEqual(as_float("1.5"), 1.5)
        self.assertEqual(as_float(2), 2.0)
