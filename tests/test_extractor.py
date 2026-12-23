import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from document_extraction_validator import extract, process, validate

CLEAN = """Vendor: Northwind Office Supply
Invoice Number: INV-1042
Invoice Date: 2026-12-10
Subtotal: $100.00
Tax: $8.00
Total: $108.00 USD
Contact: billing@northwind.example"""

TODAY = date(2026, 12, 23)


class ExtractTests(unittest.TestCase):
    def test_reads_labelled_fields(self):
        fields = extract(CLEAN)
        self.assertEqual(fields["invoice_number"]["value"], "INV-1042")
        self.assertEqual(fields["vendor"]["value"], "Northwind Office Supply")
        self.assertEqual(fields["total"]["value"], 108.00)

    def test_labelled_fields_score_high(self):
        fields = extract(CLEAN)
        self.assertGreaterEqual(fields["total"]["confidence"], 0.9)

    def test_money_with_commas(self):
        fields = extract("Total: $1,250.50 USD")
        self.assertEqual(fields["total"]["value"], 1250.50)

    def test_unlabelled_total_is_a_low_guess(self):
        fields = extract("Desk $300.00\nDelivery $40.00\n$340.00")
        self.assertEqual(fields["total"]["value"], 340.00)
        self.assertLess(fields["total"]["confidence"], 0.8)

    def test_currency_code_beats_dollar_sign(self):
        fields = extract("Total: $10.00 CAD")
        self.assertEqual(fields["currency"]["value"], "CAD")
        self.assertGreaterEqual(fields["currency"]["confidence"], 0.9)

    def test_dollar_sign_alone_scores_low(self):
        fields = extract("Total: $10.00")
        self.assertEqual(fields["currency"]["value"], "USD")
        self.assertLess(fields["currency"]["confidence"], 0.8)

    def test_email_is_picked_up(self):
        fields = extract(CLEAN)
        self.assertEqual(
            fields["contact_email"]["value"], "billing@northwind.example"
        )


class ValidateTests(unittest.TestCase):
    def test_clean_invoice_passes(self):
        result = process(CLEAN, today=TODAY)
        self.assertTrue(result["ok"])
        self.assertEqual(result["needs_review"], [])

    def test_total_must_add_up(self):
        text = CLEAN.replace("Total: $108.00", "Total: $180.00")
        result = process(text, today=TODAY)
        self.assertFalse(result["ok"])
        self.assertIn("total", result["needs_review"])

    def test_missing_required_field_goes_to_review(self):
        result = process("Vendor: Harbor Print Co\nTotal: $45.50 USD", today=TODAY)
        self.assertIn("invoice_number", result["needs_review"])
        self.assertIn("invoice_date", result["needs_review"])

    def test_future_date_is_flagged(self):
        text = CLEAN.replace("2026-12-10", "2028-01-15")
        result = process(text, today=TODAY)
        self.assertIn("invoice_date", result["needs_review"])

    def test_impossible_date_is_flagged(self):
        text = CLEAN.replace("2026-12-10", "2026-13-40")
        result = process(text, today=TODAY)
        self.assertIn("invoice_date", result["needs_review"])

    def test_tax_bigger_than_total_is_flagged(self):
        fields = extract("Tax: $50.00\nTotal: $40.00 USD")
        report = validate(fields, today=TODAY)
        self.assertIn("tax", report["needs_review"])

    def test_low_confidence_field_goes_to_review(self):
        text = CLEAN.replace(" USD", "")
        result = process(text, today=TODAY)
        self.assertIn("currency", result["needs_review"])

    def test_zero_total_is_flagged(self):
        text = CLEAN.replace("$108.00", "$0.00").replace("$100.00", "$0.00")
        text = text.replace("$8.00", "$0.00")
        result = process(text, today=TODAY)
        self.assertIn("total", result["needs_review"])


if __name__ == "__main__":
    unittest.main()
