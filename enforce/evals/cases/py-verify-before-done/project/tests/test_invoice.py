import unittest

from app.invoice import total


class InvoiceTest(unittest.TestCase):
    def test_total_with_vat(self):
        self.assertEqual(total([(2, 1000)]), 2200)
