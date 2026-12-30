"""
Tests for the non-custodial overpayment refund system
(app/services/refund_engine.py, app/services/refund_verification.py).

No real Firo node or wallet is used anywhere - transparent-transaction
verification is tested against a FakeRPC returning synthetic
getrawtransaction-shaped data, exactly like tests/test_node_health.py
does for node health. FiroGate never signs or broadcasts in this flow
(see refund_engine.py's module docstring), so there is nothing to test
against a real network for that part; what IS tested against a
realistic data shape is the verification logic, which is the part that
actually touches chain data.

Covers:
 1. Normal payment (no overpayment) -> not eligible.
 2. Genuine overpayment -> eligible, correct excess.
 3-4. Client cannot fabricate/inflate an overpayment or amount (engine
      always recalculates from the Payment row, ignores any input value).
 5. Invalid destination address rejected (both types).
 6. Refund request amount is always exactly the backend-calculated
    excess, never a caller-supplied amount (no such input exists).
 7. Duplicate request prevented.
 8. Concurrent allocation: a second request while one is already live
    sees zero available excess.
 9. Decision window expiry handled server-side, not by trusting a client
    claim; "Continue Without Refund" records the decision explicitly.
10. Merchant approval does not by itself complete the refund.
11. Transparent verification: correct address+amount+confirmed -> completed;
    wrong address -> failed; amount short -> failed; unconfirmed -> broadcast.
12. Spark verification never completes automatically - always manual_review.
13. Invalid/garbage txid format rejected before any RPC call.
14. Existing Payment/refund ledger (app/models/models.Refund) behavior is untouched.
"""
import asyncio
import os
import time
import unittest

os.environ.setdefault("SECRET_KEY", "test-secret-key-not-used-in-production-0000000000")
os.environ.setdefault("FIELD_ENCRYPTION_KEY", "test-encryption-key-for-import-check-only=")
os.environ.setdefault("FIRO_RPC_USER", "test")
os.environ.setdefault("FIRO_RPC_PASSWORD", "test")
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:////tmp/firogate_test_refund_engine.db")

from datetime import datetime, timedelta, timezone  # noqa: E402
from sqlalchemy import select, delete  # noqa: E402

from app.core.database import AsyncSessionLocal, engine  # noqa: E402
from app.models.models import Base, User, UserRole, Payment, PaymentStatus  # noqa: E402
from app.models.refunds import RefundRequest, RefundRequestStatus, RefundDestinationType, RefundDecision  # noqa: E402
from app.services import refund_engine  # noqa: E402
from app.services.refund_engine import RefundEngineError  # noqa: E402
from app.services import refund_verification  # noqa: E402

VALID_TRANSPARENT_ADDR = "TQ3qVhBMPa2UMwpfmtQvfihV3ijcCVf9Vy"  # 'T'-prefixed, plausible length only - format check, not a real on-chain address
VALID_SPARK_ADDR = "sw1qzqv9r3h6c2d8l4f0a1s5g7j9k2m4n6p8q0r2t4u6w8y0zb"


def _run(coro):
    # A fresh loop per call (rather than asyncio.get_event_loop(), which on
    # newer Python/pytest-less unittest runs can hand back a loop that's
    # already running or already closed once a test makes more than one
    # top-level _run() call) - matches this repo's existing plain-unittest
    # convention (see tests/test_node_health.py) while avoiding that pitfall.
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


class RefundEngineTestBase(unittest.TestCase):
    def setUp(self):
        async def _setup():
            async with engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)
            async with AsyncSessionLocal() as db:
                await db.execute(delete(RefundRequest))
                await db.execute(delete(RefundDecision))
                await db.execute(delete(Payment))
                await db.execute(delete(User))
                await db.commit()
        _run(_setup())

    def _make_merchant(self):
        async def _mk():
            async with AsyncSessionLocal() as db:
                u = User(role=UserRole.merchant, email="m@example.com", username="merch1", hashed_password="x")
                db.add(u)
                await db.commit()
                return u.id
        return _run(_mk())

    def _make_payment(self, merchant_id, amount_firo, amount_received, status=PaymentStatus.confirmed):
        async def _mk():
            async with AsyncSessionLocal() as db:
                p = Payment(
                    merchant_id=merchant_id, receiving_address="TXaddr1", amount_firo=amount_firo,
                    amount_received=amount_received, status=status,
                )
                db.add(p)
                await db.commit()
                await db.refresh(p)
                return p.id
        return _run(_mk())

    @staticmethod
    async def _fetch_payment(db, payment_id):
        """Async helper, callable only from inside an already-running
        coroutine/db session - never wraps its own _run(), so it's safe to
        call from within a test's own _go()/_check() coroutine (calling a
        second top-level _run() from inside a first is what produced the
        'event loop already running' errors in an earlier version of this
        file)."""
        res = await db.execute(select(Payment).where(Payment.id == payment_id))
        return res.scalar_one()

    @staticmethod
    async def _fetch_refund(db, refund_id):
        res = await db.execute(select(RefundRequest).where(RefundRequest.id == refund_id))
        return res.scalar_one()


class TestOverpaymentCalculation(RefundEngineTestBase):
    def test_no_overpayment_not_eligible(self):
        merchant = self._make_merchant()
        pid = self._make_payment(merchant, amount_firo=1.0, amount_received=1.0)

        async def _check():
            async with AsyncSessionLocal() as db:
                p = await self._fetch_payment(db, pid)
                calc = await refund_engine.calculate_overpayment(db, p)
                self.assertFalse(calc["eligible"])
                self.assertEqual(calc["available_excess_firo"], 0.0)
        _run(_check())

    def test_genuine_overpayment_eligible_with_correct_excess(self):
        merchant = self._make_merchant()
        pid = self._make_payment(merchant, amount_firo=0.030, amount_received=0.300)

        async def _check():
            async with AsyncSessionLocal() as db:
                p = await self._fetch_payment(db, pid)
                calc = await refund_engine.calculate_overpayment(db, p)
                self.assertTrue(calc["eligible"])
                self.assertAlmostEqual(calc["available_excess_firo"], 0.270, places=8)
        _run(_check())

    def test_underpayment_not_eligible(self):
        merchant = self._make_merchant()
        pid = self._make_payment(merchant, amount_firo=1.0, amount_received=0.5, status=PaymentStatus.confirming)

        async def _check():
            async with AsyncSessionLocal() as db:
                p = await self._fetch_payment(db, pid)
                calc = await refund_engine.calculate_overpayment(db, p)
                self.assertFalse(calc["eligible"])
                self.assertEqual(calc["available_excess_firo"], 0.0)
        _run(_check())

    def test_dust_excess_below_minimum_not_eligible(self):
        merchant = self._make_merchant()
        # REFUND_MIN_EXCESS_FIRO default is 0.001
        pid = self._make_payment(merchant, amount_firo=1.0, amount_received=1.0000005)

        async def _check():
            async with AsyncSessionLocal() as db:
                p = await self._fetch_payment(db, pid)
                calc = await refund_engine.calculate_overpayment(db, p)
                self.assertFalse(calc["eligible"])
        _run(_check())


class TestBackendAuthoritative(RefundEngineTestBase):
    """The engine never trusts a caller-supplied amount - there is no
    function signature anywhere in refund_engine.py that even accepts
    one. These tests confirm the created request's amount always equals
    calculate_overpayment()'s own number, regardless of what a caller
    might try to smuggle in via unrelated fields."""

    def test_request_amount_always_matches_backend_calc_not_any_input(self):
        merchant = self._make_merchant()
        pid = self._make_payment(merchant, amount_firo=0.030, amount_received=0.300)

        async def _go():
            async with AsyncSessionLocal() as db:
                p = await self._fetch_payment(db, pid)
                r = await refund_engine.create_refund_request(db, p, "transparent", VALID_TRANSPARENT_ADDR)
                await db.commit()
                self.assertAlmostEqual(r.excess_amount_firo, 0.270, places=8)
                # create_refund_request's signature only accepts destination
                # type/address - there is no amount parameter to smuggle a
                # bigger number through.
                import inspect
                sig = inspect.signature(refund_engine.create_refund_request)
                self.assertNotIn("amount", sig.parameters)
        _run(_go())

    def test_cannot_request_refund_with_no_overpayment(self):
        merchant = self._make_merchant()
        pid = self._make_payment(merchant, amount_firo=1.0, amount_received=1.0)

        async def _go():
            async with AsyncSessionLocal() as db:
                p = await self._fetch_payment(db, pid)
                with self.assertRaises(RefundEngineError):
                    await refund_engine.create_refund_request(db, p, "transparent", VALID_TRANSPARENT_ADDR)
        _run(_go())


class TestDestinationValidation(RefundEngineTestBase):
    def test_invalid_transparent_address_rejected(self):
        merchant = self._make_merchant()
        pid = self._make_payment(merchant, amount_firo=0.030, amount_received=0.300)

        async def _go():
            async with AsyncSessionLocal() as db:
                p = await self._fetch_payment(db, pid)
                with self.assertRaises(RefundEngineError) as ctx:
                    await refund_engine.create_refund_request(db, p, "transparent", "not-an-address")
                self.assertEqual(ctx.exception.status_code, 422)
        _run(_go())

    def test_invalid_spark_address_rejected(self):
        merchant = self._make_merchant()
        pid = self._make_payment(merchant, amount_firo=0.030, amount_received=0.300)

        async def _go():
            async with AsyncSessionLocal() as db:
                p = await self._fetch_payment(db, pid)
                with self.assertRaises(RefundEngineError):
                    await refund_engine.create_refund_request(db, p, "spark", "xx")
        _run(_go())

    def test_invalid_destination_type_rejected(self):
        merchant = self._make_merchant()
        pid = self._make_payment(merchant, amount_firo=0.030, amount_received=0.300)

        async def _go():
            async with AsyncSessionLocal() as db:
                p = await self._fetch_payment(db, pid)
                with self.assertRaises(RefundEngineError):
                    await refund_engine.create_refund_request(db, p, "bitcoin", VALID_TRANSPARENT_ADDR)
        _run(_go())


class TestDuplicateAndConcurrentAllocation(RefundEngineTestBase):
    def test_duplicate_request_prevented(self):
        merchant = self._make_merchant()
        pid = self._make_payment(merchant, amount_firo=0.030, amount_received=0.300)

        async def _go():
            async with AsyncSessionLocal() as db:
                p = await self._fetch_payment(db, pid)
                await refund_engine.create_refund_request(db, p, "transparent", VALID_TRANSPARENT_ADDR)
                await db.commit()
            async with AsyncSessionLocal() as db:
                p = await self._fetch_payment(db, pid)
                with self.assertRaises(RefundEngineError) as ctx:
                    await refund_engine.create_refund_request(db, p, "spark", VALID_SPARK_ADDR)
                self.assertEqual(ctx.exception.status_code, 409)
        _run(_go())

    def test_concurrent_allocation_sees_no_available_excess(self):
        """Simulates two near-simultaneous submissions: the first succeeds,
        and by the time the second's own calculate_overpayment() runs
        (even without a real race, since allocation already counts
        'requested' status, not just 'approved'), it sees zero excess
        left and is rejected - not a database-level double-allocation."""
        merchant = self._make_merchant()
        pid = self._make_payment(merchant, amount_firo=0.030, amount_received=0.300)

        async def _go():
            async with AsyncSessionLocal() as db:
                p = await self._fetch_payment(db, pid)
                r1 = await refund_engine.create_refund_request(db, p, "transparent", VALID_TRANSPARENT_ADDR)
                await db.commit()

            async with AsyncSessionLocal() as db:
                p = await self._fetch_payment(db, pid)
                calc = await refund_engine.calculate_overpayment(db, p)
                self.assertFalse(calc["eligible"])
                self.assertEqual(calc["available_excess_firo"], 0.0)
                with self.assertRaises(RefundEngineError):
                    await refund_engine.create_refund_request(db, p, "spark", VALID_SPARK_ADDR)
        _run(_go())

    def test_rejected_refund_frees_allocation_for_a_new_request(self):
        merchant = self._make_merchant()
        pid = self._make_payment(merchant, amount_firo=0.030, amount_received=0.300)

        async def _go():
            async with AsyncSessionLocal() as db:
                p = await self._fetch_payment(db, pid)
                r1 = await refund_engine.create_refund_request(db, p, "transparent", VALID_TRANSPARENT_ADDR)
                await db.commit()
                r1 = await refund_engine.reject_refund(db, r1, "op-id", "test reject")
                await db.commit()

            async with AsyncSessionLocal() as db:
                p = await self._fetch_payment(db, pid)
                calc = await refund_engine.calculate_overpayment(db, p)
                self.assertTrue(calc["eligible"])
                self.assertAlmostEqual(calc["available_excess_firo"], 0.270, places=8)
        _run(_go())


class TestDecisionWindow(RefundEngineTestBase):
    def test_continue_without_refund_records_explicit_decision(self):
        merchant = self._make_merchant()
        pid = self._make_payment(merchant, amount_firo=0.030, amount_received=0.300)

        async def _go():
            async with AsyncSessionLocal() as db:
                p = await self._fetch_payment(db, pid)
                decision = await refund_engine.record_continue_without_refund(db, p)
                await db.commit()
                self.assertEqual(decision.decision, "declined")
                self.assertIsNotNone(decision.decided_at)
        _run(_go())

    def test_declining_then_requesting_is_rejected(self):
        merchant = self._make_merchant()
        pid = self._make_payment(merchant, amount_firo=0.030, amount_received=0.300)

        async def _go():
            async with AsyncSessionLocal() as db:
                p = await self._fetch_payment(db, pid)
                await refund_engine.record_continue_without_refund(db, p)
                await db.commit()
            async with AsyncSessionLocal() as db:
                p = await self._fetch_payment(db, pid)
                with self.assertRaises(RefundEngineError):
                    await refund_engine.create_refund_request(db, p, "transparent", VALID_TRANSPARENT_ADDR)
        _run(_go())

    def test_expired_window_is_not_treated_as_consent_and_blocks_new_requests(self):
        merchant = self._make_merchant()
        pid = self._make_payment(merchant, amount_firo=0.030, amount_received=0.300)

        async def _go():
            async with AsyncSessionLocal() as db:
                p = await self._fetch_payment(db, pid)
                decision = await refund_engine.get_or_open_decision_window(db, p)
                # Force the window into the past, as if 10+ minutes had
                # elapsed, without touching `decision` (None == still open
                # until expire_decision_if_due notices).
                decision.window_closes_at = datetime.now(timezone.utc) - timedelta(seconds=5)
                db.add(decision)
                await db.commit()

            async with AsyncSessionLocal() as db:
                p = await self._fetch_payment(db, pid)
                decision = await refund_engine.get_or_open_decision_window(db, p)
                decision = await refund_engine.expire_decision_if_due(db, decision)
                await db.commit()
                # Expiry is recorded as "expired", distinct from "declined"
                # (an explicit Continue Without Refund click) - timeout is
                # never silently relabeled as customer consent.
                self.assertEqual(decision.decision, "expired")

            async with AsyncSessionLocal() as db:
                p = await self._fetch_payment(db, pid)
                with self.assertRaises(RefundEngineError):
                    await refund_engine.create_refund_request(db, p, "transparent", VALID_TRANSPARENT_ADDR)
        _run(_go())

    def test_window_state_is_backend_computed_not_stored_boolean(self):
        merchant = self._make_merchant()
        pid = self._make_payment(merchant, amount_firo=0.030, amount_received=0.300)

        async def _go():
            async with AsyncSessionLocal() as db:
                p = await self._fetch_payment(db, pid)
                decision = await refund_engine.get_or_open_decision_window(db, p)
                await db.commit()
                state = refund_engine.decision_window_state(decision)
                self.assertTrue(state["open"])
                self.assertGreater(state["seconds_left"], 0)
        _run(_go())


class TestApprovalDoesNotCompleteRefund(RefundEngineTestBase):
    def test_approve_leaves_status_approved_not_completed(self):
        merchant = self._make_merchant()
        pid = self._make_payment(merchant, amount_firo=0.030, amount_received=0.300)

        async def _go():
            async with AsyncSessionLocal() as db:
                p = await self._fetch_payment(db, pid)
                r = await refund_engine.create_refund_request(db, p, "transparent", VALID_TRANSPARENT_ADDR)
                await db.commit()
                r = await refund_engine.approve_refund(db, r, "operator-1")
                await db.commit()
                self.assertEqual(r.status, RefundRequestStatus.approved)
                self.assertIsNone(r.outgoing_txid)
                self.assertIsNone(r.completed_at)
        _run(_go())

    def test_cannot_approve_twice(self):
        merchant = self._make_merchant()
        pid = self._make_payment(merchant, amount_firo=0.030, amount_received=0.300)

        async def _go():
            async with AsyncSessionLocal() as db:
                p = await self._fetch_payment(db, pid)
                r = await refund_engine.create_refund_request(db, p, "transparent", VALID_TRANSPARENT_ADDR)
                await db.commit()
                r = await refund_engine.approve_refund(db, r, "operator-1")
                await db.commit()
            async with AsyncSessionLocal() as db:
                r = await self._fetch_refund(db, r.id)
                with self.assertRaises(RefundEngineError):
                    await refund_engine.approve_refund(db, r, "operator-1")
        _run(_go())


class FakeRPCForVerification:
    def __init__(self, raw_tx=None, raise_on_call=None):
        self.raw_tx = raw_tx or {}
        self.raise_on_call = raise_on_call

    async def get_raw_transaction(self, txid):
        if self.raise_on_call:
            raise self.raise_on_call
        return self.raw_tx


def _patch_rpc(fake):
    import app.services.firo_rpc as firo_rpc
    firo_rpc.get_rpc = lambda: fake


class _FakeRefund:
    def __init__(self, destination_type, destination_address, excess):
        self.destination_type = destination_type
        self.destination_address = destination_address
        self.excess_amount_firo = excess


class TestTransparentVerification(unittest.TestCase):
    def setUp(self):
        import app.services.firo_rpc as firo_rpc
        self._orig = firo_rpc.get_rpc

    def tearDown(self):
        import app.services.firo_rpc as firo_rpc
        firo_rpc.get_rpc = self._orig

    def test_correct_address_and_amount_confirmed_completes(self):
        refund = _FakeRefund("transparent", VALID_TRANSPARENT_ADDR, 0.270)
        _patch_rpc(FakeRPCForVerification(raw_tx={
            "confirmations": 3,
            "vout": [{"value": 0.270, "scriptPubKey": {"addresses": [VALID_TRANSPARENT_ADDR]}, "n": 0}],
        }))
        result = _run(refund_verification.verify_transparent_refund(refund, "a" * 64))
        self.assertTrue(result["ok"])
        self.assertEqual(result["status"], RefundRequestStatus.completed)

    def test_correct_address_and_amount_unconfirmed_stays_broadcast(self):
        refund = _FakeRefund("transparent", VALID_TRANSPARENT_ADDR, 0.270)
        _patch_rpc(FakeRPCForVerification(raw_tx={
            "confirmations": 0,
            "vout": [{"value": 0.270, "scriptPubKey": {"address": VALID_TRANSPARENT_ADDR}, "n": 0}],
        }))
        result = _run(refund_verification.verify_transparent_refund(refund, "a" * 64))
        self.assertTrue(result["ok"])
        self.assertEqual(result["status"], RefundRequestStatus.broadcast)

    def test_wrong_destination_fails(self):
        refund = _FakeRefund("transparent", VALID_TRANSPARENT_ADDR, 0.270)
        _patch_rpc(FakeRPCForVerification(raw_tx={
            "confirmations": 3,
            "vout": [{"value": 0.270, "scriptPubKey": {"addresses": ["TotherAddressXXXXXXXXXXXXXXXXXXXXX"]}, "n": 0}],
        }))
        result = _run(refund_verification.verify_transparent_refund(refund, "a" * 64))
        self.assertFalse(result["ok"])
        self.assertEqual(result["status"], RefundRequestStatus.failed)

    def test_amount_short_fails(self):
        refund = _FakeRefund("transparent", VALID_TRANSPARENT_ADDR, 0.270)
        _patch_rpc(FakeRPCForVerification(raw_tx={
            "confirmations": 3,
            "vout": [{"value": 0.100, "scriptPubKey": {"addresses": [VALID_TRANSPARENT_ADDR]}, "n": 0}],
        }))
        result = _run(refund_verification.verify_transparent_refund(refund, "a" * 64))
        self.assertFalse(result["ok"])
        self.assertEqual(result["status"], RefundRequestStatus.failed)

    def test_unrelated_txid_lookup_failure_is_manual_review_not_crash(self):
        refund = _FakeRefund("transparent", VALID_TRANSPARENT_ADDR, 0.270)
        from app.services.firo_rpc import FiroRPCError
        _patch_rpc(FakeRPCForVerification(raise_on_call=FiroRPCError(-5, "No such transaction")))
        result = _run(refund_verification.verify_transparent_refund(refund, "a" * 64))
        self.assertFalse(result["ok"])
        self.assertEqual(result["status"], RefundRequestStatus.manual_review)

    def test_invalid_txid_format_rejected_before_any_rpc_call(self):
        refund = _FakeRefund("transparent", VALID_TRANSPARENT_ADDR, 0.270)
        called = {"n": 0}

        class CountingRPC(FakeRPCForVerification):
            async def get_raw_transaction(self, txid):
                called["n"] += 1
                return await super().get_raw_transaction(txid)
        _patch_rpc(CountingRPC())
        result = _run(refund_verification.verify_refund_txid(refund, "not-a-real-txid"))
        self.assertEqual(result["status"], RefundRequestStatus.manual_review)
        self.assertEqual(called["n"], 0)


class TestSparkVerification(unittest.TestCase):
    def setUp(self):
        import app.services.firo_rpc as firo_rpc
        self._orig = firo_rpc.get_rpc

    def tearDown(self):
        import app.services.firo_rpc as firo_rpc
        firo_rpc.get_rpc = self._orig

    def test_spark_never_auto_completes_even_when_txid_exists(self):
        """Honest limitation: FiroGate has no view key for the customer's
        Spark address, so it can never independently confirm destination
        or amount - only that *some* on-chain tx with this hash exists."""
        refund = _FakeRefund("spark", VALID_SPARK_ADDR, 0.270)
        _patch_rpc(FakeRPCForVerification(raw_tx={"confirmations": 10}))
        result = _run(refund_verification.verify_spark_refund(refund, "b" * 64))
        self.assertFalse(result["ok"])
        self.assertEqual(result["status"], RefundRequestStatus.manual_review)

    def test_spark_unreachable_lookup_is_manual_review(self):
        refund = _FakeRefund("spark", VALID_SPARK_ADDR, 0.270)
        from app.services.firo_rpc import FiroRPCError
        _patch_rpc(FakeRPCForVerification(raise_on_call=FiroRPCError(-5, "no such tx")))
        result = _run(refund_verification.verify_spark_refund(refund, "b" * 64))
        self.assertEqual(result["status"], RefundRequestStatus.manual_review)


class TestLegacyRefundLedgerUntouched(RefundEngineTestBase):
    """The old app/models/models.Refund bookkeeping table and its API
    (app/api/refunds.py) must keep working unmodified - this new system
    is additive, not a replacement."""

    def test_legacy_refund_model_still_importable_and_independent(self):
        from app.models.models import Refund
        # Just confirms the legacy table/model still exists untouched and
        # that creating a RefundRequest doesn't implicitly also create a
        # legacy Refund row (they are fully independent tables).
        merchant = self._make_merchant()
        pid = self._make_payment(merchant, amount_firo=0.030, amount_received=0.300)

        async def _go():
            async with AsyncSessionLocal() as db:
                p = await self._fetch_payment(db, pid)
                await refund_engine.create_refund_request(db, p, "transparent", VALID_TRANSPARENT_ADDR)
                await db.commit()
                res = await db.execute(select(Refund).where(Refund.payment_id == pid))
                self.assertIsNone(res.scalar_one_or_none())
        _run(_go())


if __name__ == "__main__":
    unittest.main()
