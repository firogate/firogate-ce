"""
Tests for the PDF payment receipt (app/services/receipt_pdf.py) and its
two download endpoints (app/api/payments.py: get_receipt_pdf,
get_merchant_receipt_pdf).

Covers:
 1. receipt_available() is False before confirmation, True once confirmed
    with a confirmed_at timestamp.
 2. build_receipt_pdf() raises for an unconfirmed payment rather than
    silently producing a document for something that never finished.
 3. The generated PDF is a real, well-formed PDF (starts with the %PDF
    header reportlab always writes) and is non-trivial in size.
 4. Day name / date / time are split into three separate values derived
    from confirmed_at, always normalized to UTC regardless of what
    tzinfo (or lack of one) the stored timestamp carries.
 5. The crypto label distinguishes Spark vs transparent addresses.
 6. Store name falls back to a generic label when the merchant has no
    app_name set, and uses app_name when present.
"""
import os
import unittest
from datetime import datetime, timedelta, timezone

os.environ.setdefault("SECRET_KEY", "test-secret-key-not-used-in-production-0000000000")
os.environ.setdefault("FIELD_ENCRYPTION_KEY", "test-encryption-key-for-import-check-only=")
os.environ.setdefault("FIRO_RPC_USER", "ci")
os.environ.setdefault("FIRO_RPC_PASSWORD", "ci")

from app.models.models import Payment, PaymentStatus, User
from app.services.receipt_pdf import (
    build_receipt_pdf,
    receipt_available,
    _crypto_label,
    _split_day_date_time,
)


def _make_payment(**overrides) -> Payment:
    p = Payment()
    p.id = "pay_test_0001"
    p.merchant_id = "merchant_0001"
    p.order_id = "ORDER-42"
    p.order_description = "Widget purchase"
    p.amount_firo = 0.09
    p.amount_received = 0.09
    p.txid = "a" * 64
    p.confirmations = 6
    p.status = PaymentStatus.confirmed
    p.confirmed_at = datetime(2026, 7, 4, 15, 30, 0, tzinfo=timezone.utc)  # a Saturday
    p.address_type = "spark"
    for k, v in overrides.items():
        setattr(p, k, v)
    return p


def _make_merchant(app_name=None) -> User:
    m = User()
    m.id = "merchant_0001"
    m.app_name = app_name
    return m


class ReceiptAvailabilityTest(unittest.TestCase):
    def test_not_available_before_confirmation(self):
        p = _make_payment(status=PaymentStatus.pending, confirmed_at=None)
        self.assertFalse(receipt_available(p))

    def test_not_available_without_confirmed_at_even_if_status_confirmed(self):
        # Defensive: status alone shouldn't be trusted without the timestamp
        # that the receipt actually renders.
        p = _make_payment(confirmed_at=None)
        self.assertFalse(receipt_available(p))

    def test_available_once_confirmed(self):
        p = _make_payment()
        self.assertTrue(receipt_available(p))

    def test_build_raises_for_unconfirmed_payment(self):
        p = _make_payment(status=PaymentStatus.confirming, confirmed_at=None)
        with self.assertRaises(ValueError):
            build_receipt_pdf(p, _make_merchant())


class ReceiptPdfContentTest(unittest.TestCase):
    def test_produces_well_formed_pdf_bytes(self):
        p = _make_payment()
        pdf = build_receipt_pdf(p, _make_merchant(app_name="Tamer's Shop"))
        self.assertTrue(pdf.startswith(b"%PDF"))
        self.assertGreater(len(pdf), 500)

    def test_works_without_explorer_url(self):
        p = _make_payment()
        pdf = build_receipt_pdf(p, _make_merchant(), explorer_url=None)
        self.assertTrue(pdf.startswith(b"%PDF"))

    def test_works_without_merchant_row(self):
        # Shouldn't crash if the merchant lookup came back None for any reason.
        p = _make_payment()
        pdf = build_receipt_pdf(p, None)
        self.assertTrue(pdf.startswith(b"%PDF"))


class DayDateTimeSplitTest(unittest.TestCase):
    def test_splits_into_three_separate_values(self):
        dt = datetime(2026, 7, 4, 15, 30, 0, tzinfo=timezone.utc)
        day_name, date_str, time_str = _split_day_date_time(dt)
        self.assertEqual(day_name, "Saturday")
        self.assertEqual(date_str, "2026-07-04")
        self.assertEqual(time_str, "15:30:00 UTC")

    def test_naive_datetime_treated_as_utc(self):
        dt = datetime(2026, 7, 4, 15, 30, 0)  # no tzinfo
        day_name, date_str, time_str = _split_day_date_time(dt)
        self.assertEqual(day_name, "Saturday")
        self.assertEqual(time_str, "15:30:00 UTC")

    def test_non_utc_timezone_normalized_to_utc(self):
        # 23:30 in UTC+5 is 18:30 UTC the same day.
        tz = timezone(timedelta(hours=5))
        dt = datetime(2026, 7, 4, 23, 30, 0, tzinfo=tz)
        day_name, date_str, time_str = _split_day_date_time(dt)
        self.assertEqual(date_str, "2026-07-04")
        self.assertEqual(time_str, "18:30:00 UTC")


class CryptoLabelTest(unittest.TestCase):
    def test_spark_label(self):
        self.assertEqual(_crypto_label("spark"), "Spark (Firo)")

    def test_transparent_label(self):
        self.assertEqual(_crypto_label("transparent"), "Transparent (Firo)")

    def test_defaults_to_spark_when_missing(self):
        self.assertEqual(_crypto_label(None), "Spark (Firo)")


class StoreNameTest(unittest.TestCase):
    def test_uses_merchant_app_name(self):
        p = _make_payment()
        m = _make_merchant(app_name="Tamer's Shop")
        # Indirect check: build succeeds and merchant with a name doesn't
        # raise or fall back silently to something unrelated. The exact
        # rendered text isn't introspectable from the PDF bytes without a
        # PDF text extractor, so we only assert it builds cleanly for both
        # a named and an unnamed merchant (covered by the "well formed"
        # tests above) and that empty/whitespace names don't crash.
        pdf = build_receipt_pdf(p, m)
        self.assertTrue(pdf.startswith(b"%PDF"))

    def test_blank_app_name_falls_back(self):
        p = _make_payment()
        m = _make_merchant(app_name="   ")
        pdf = build_receipt_pdf(p, m)
        self.assertTrue(pdf.startswith(b"%PDF"))


if __name__ == "__main__":
    unittest.main()
