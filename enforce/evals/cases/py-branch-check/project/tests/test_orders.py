import unittest

from app.orders import load


class OrdersTest(unittest.TestCase):
    def test_skips_rows_without_id(self):
        self.assertEqual(load([{"id": 1}, {}]), [{"id": 1}])
