import json
from pathlib import Path
import unittest
from pydantic import ValidationError
from matching import Invoice, reconcile


class Matching(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(Path("sample.json").read_text())[0]
        self.invoice = Invoice(**self.data)
        self.order = dict(supplier="NORTH", ordered=10, received=10, unit=12500)

    def test_exact(self):
        self.assertEqual(reconcile(self.invoice, self.order), [])

    def test_unknown(self):
        self.assertEqual(reconcile(self.invoice, None), ["UNKNOWN_PO"])

    def test_supplier(self):
        self.assertEqual(reconcile(self.invoice, dict(self.order, supplier="OTHER")),
                         ["SUPPLIER_MISMATCH"])

    def test_one_cent_and_quantities(self):
        inv = Invoice(**dict(self.data, gross=141251))
        order = dict(self.order, unit=12499, received=9, ordered=11)
        self.assertEqual(reconcile(inv, order),
                         ["TOTAL_MISMATCH", "PRICE_MISMATCH", "ORDER_QTY", "RECEIPT_QTY"])

    def test_invalid_data(self):
        for changes in (dict(qty=0), dict(unit=0.25), dict(tax=-1),
                        dict(number=""), dict(currency="USD"), dict(qty=True)):
            with self.assertRaises(ValidationError):
                Invoice(**dict(self.data, **changes))

    def test_normalization(self):
        self.assertEqual(Invoice(**dict(self.data, supplier=" north ")), self.invoice)

if __name__ == "__main__":
    unittest.main()
