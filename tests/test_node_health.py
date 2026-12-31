"""
Tests for app/services/node_health.py using a fake RPC client (no real node).

Covers the 8 scenarios from the node-health-monitor task:
1. Healthy node: no alert, invoices created.
2. Replay the incident (stale tip, invalid tip above active height): unhealthy, one alert, creation returns 503.
3. Old invalid tip below the active height: still healthy.
4. One failed RPC call: no alert (needs 2 bad checks in a row to go unhealthy).
5. Restart while unhealthy: still unhealthy, no duplicate alert.
6. Recovery: one recovery message, invoices work again.
7. Telegram failure and monitor exception: app keeps running.
8. External reference down: ignored.
"""
import asyncio
import os
import time
import unittest
from datetime import datetime, timezone

os.environ.setdefault("SECRET_KEY", "test-secret-key-not-used-in-production-0000000000")
os.environ.setdefault("FIELD_ENCRYPTION_KEY", "test-encryption-key-for-import-check-only=")
os.environ.setdefault("FIRO_RPC_USER", "test")
os.environ.setdefault("FIRO_RPC_PASSWORD", "test")
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:////tmp/firogate_test_node_health.db")

from sqlalchemy import select, delete  # noqa: E402

from app.core.database import AsyncSessionLocal, engine  # noqa: E402
from app.models.models import Base, User, UserRole  # noqa: E402
from app.models.node_health import NodeHealthState  # noqa: E402
from app.services import node_health  # noqa: E402


NOW_TS = int(time.time())


class FakeRPC:
    """Minimal stand-in for app.services.firo_rpc.FiroRPC."""

    def __init__(self, blocks=1436700, headers=None, best_hash="deadbeef", block_time=None,
                 chain="main", ibd=False, peers=8, chaintips=None, raise_on_call=None):
        self.blocks = blocks
        self.headers = headers if headers is not None else blocks
        self.best_hash = best_hash
        self.block_time = block_time if block_time is not None else NOW_TS
        self.chain = chain
        self.ibd = ibd
        self.peers = peers
        self.chaintips = chaintips or []
        self.raise_on_call = raise_on_call  # Exception to raise from get_blockchain_info

    async def get_blockchain_info(self):
        if self.raise_on_call:
            raise self.raise_on_call
        return {
            "blocks": self.blocks, "headers": self.headers, "bestblockhash": self.best_hash,
            "chain": self.chain, "initialblockdownload": self.ibd,
        }

    async def get_network_info(self):
        return {"connections": self.peers}

    async def get_block_header(self, blockhash):
        return {"time": self.block_time}

    async def call(self, method, *params):
        if method == "getchaintips":
            return self.chaintips
        raise ValueError(f"unexpected call: {method}")


def _patch_rpc(fake):
    import app.services.firo_rpc as firo_rpc
    firo_rpc.get_rpc = lambda: fake


def _run(coro):
    try:
        loop = asyncio.get_event_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
    if loop.is_closed():
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
    return loop.run_until_complete(coro)


class NodeHealthTestBase(unittest.TestCase):
    def setUp(self):
        async def _setup():
            async with engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)
            async with AsyncSessionLocal() as db:
                await db.execute(delete(NodeHealthState))
                await db.execute(delete(User))
                await db.commit()
        _run(_setup())
        node_health._behind_since = None
        self._orig_get_rpc = __import__("app.services.firo_rpc", fromlist=["get_rpc"]).get_rpc

    def tearDown(self):
        import app.services.firo_rpc as firo_rpc
        firo_rpc.get_rpc = self._orig_get_rpc

    def _state(self):
        async def _get():
            async with AsyncSessionLocal() as db:
                res = await db.execute(select(NodeHealthState).where(NodeHealthState.id == 1))
                return res.scalar_one_or_none()
        return _run(_get())

    def _make_operator(self, chat_id="12345"):
        async def _mk():
            async with AsyncSessionLocal() as db:
                op = User(role=UserRole.operator, email="op@example.com", username="op",
                           hashed_password="x", telegram_chat_id=chat_id)
                db.add(op)
                await db.commit()
                return op.id
        return _run(_mk())


class TestHealthyNode(NodeHealthTestBase):
    def test_healthy_no_alert_invoices_allowed(self):
        _patch_rpc(FakeRPC())
        sent = []
        async def fake_send(chat_id, text):
            sent.append((chat_id, text))
            return True
        node_health._send_alert = node_health._send_alert  # keep real logic
        import app.services.telegram_bot as tb
        tb.send_message = fake_send

        self._make_operator()
        _run(node_health.run_health_check())

        state = self._state()
        self.assertTrue(state.healthy)
        self.assertEqual(sent, [])
        self.assertTrue(_run(node_health.node_healthy()))


class TestIncidentReplay(NodeHealthTestBase):
    def test_stale_tip_and_invalid_block_above_height_goes_unhealthy_with_one_alert(self):
        import app.services.telegram_bot as tb
        sent = []
        async def fake_send(chat_id, text):
            sent.append((chat_id, text)); return True
        tb.send_message = fake_send
        self._make_operator()

        # Replays the 2026-12-27 incident: tip stuck at 1436700, node rejected
        # block 1436701 as invalid, best block is ~7h old.
        stale_time = NOW_TS - 7 * 3600
        fake = FakeRPC(
            blocks=1436700, headers=1436700, block_time=stale_time,
            chaintips=[{"height": 1436701, "status": "invalid"}, {"height": 1436700, "status": "active"}],
        )
        _patch_rpc(fake)

        _run(node_health.run_health_check())  # 1st bad check: not yet unhealthy
        self.assertTrue(self._state().healthy)
        self.assertEqual(sent, [])

        _run(node_health.run_health_check())  # 2nd bad check: flips unhealthy
        state = self._state()
        self.assertFalse(state.healthy)
        self.assertEqual(len(sent), 1)
        reasons = state.reasons_json
        self.assertIn("1436701", reasons)
        self.assertFalse(_run(node_health.node_healthy()))

        # A third bad check right after shouldn't send a second alert (reminder
        # interval hasn't elapsed).
        _run(node_health.run_health_check())
        self.assertEqual(len(sent), 1)


class TestOldInvalidTipIgnored(NodeHealthTestBase):
    def test_invalid_tip_below_active_height_stays_healthy(self):
        import app.services.telegram_bot as tb
        sent = []
        async def fake_send(chat_id, text):
            sent.append((chat_id, text)); return True
        tb.send_message = fake_send

        fake = FakeRPC(blocks=1436700, headers=1436700,
                        chaintips=[{"height": 1436500, "status": "invalid"}])
        _patch_rpc(fake)
        _run(node_health.run_health_check())
        _run(node_health.run_health_check())
        state = self._state()
        self.assertTrue(state.healthy)
        self.assertEqual(sent, [])


class TestSingleFailedCallNoAlert(NodeHealthTestBase):
    def test_one_bad_check_does_not_alert(self):
        import app.services.telegram_bot as tb
        sent = []
        async def fake_send(chat_id, text):
            sent.append((chat_id, text)); return True
        tb.send_message = fake_send

        from app.services.firo_rpc import FiroRPCError
        _patch_rpc(FakeRPC(raise_on_call=FiroRPCError(-1, "Cannot reach Firo node: timeout")))
        _run(node_health.run_health_check())
        state = self._state()
        self.assertTrue(state.healthy)  # still healthy - only 1 bad check so far
        self.assertEqual(sent, [])


class TestRestartWhileUnhealthy(NodeHealthTestBase):
    def test_restart_keeps_unhealthy_state_no_duplicate_alert(self):
        import app.services.telegram_bot as tb
        sent = []
        async def fake_send(chat_id, text):
            sent.append((chat_id, text)); return True
        tb.send_message = fake_send
        self._make_operator()

        fake = FakeRPC(blocks=100, headers=100, block_time=NOW_TS - 7200)  # stale
        _patch_rpc(fake)
        _run(node_health.run_health_check())
        _run(node_health.run_health_check())
        self.assertFalse(self._state().healthy)
        self.assertEqual(len(sent), 1)

        # Simulate a process restart: module-level in-memory tracker resets,
        # but the DB row (the only thing that matters) persists.
        node_health._behind_since = None
        state_before = self._state()

        # Running another check immediately after "restart" with the same
        # unhealthy conditions must not re-send the initial alert or the
        # recovery message, and must remain unhealthy.
        _run(node_health.run_health_check())
        state_after = self._state()
        self.assertFalse(state_after.healthy)
        self.assertEqual(len(sent), 1)  # no duplicate
        self.assertEqual(state_before.outage_started_at, state_after.outage_started_at)


class TestRecovery(NodeHealthTestBase):
    def test_recovery_sends_one_message_and_unblocks_invoices(self):
        import app.services.telegram_bot as tb
        sent = []
        async def fake_send(chat_id, text):
            sent.append((chat_id, text)); return True
        tb.send_message = fake_send
        self._make_operator()

        bad = FakeRPC(blocks=100, headers=100, block_time=NOW_TS - 7200)
        _patch_rpc(bad)
        _run(node_health.run_health_check())
        _run(node_health.run_health_check())
        self.assertFalse(self._state().healthy)
        self.assertEqual(len(sent), 1)

        good = FakeRPC(blocks=200, headers=200, block_time=NOW_TS)
        _patch_rpc(good)
        _run(node_health.run_health_check())
        _run(node_health.run_health_check())
        self.assertFalse(self._state().healthy)  # needs 3 good checks total
        _run(node_health.run_health_check())
        state = self._state()
        self.assertTrue(state.healthy)
        self.assertEqual(len(sent), 2)  # unhealthy + recovery, no extra reminder
        self.assertIn("recovered", sent[-1][1].lower())
        self.assertTrue(_run(node_health.node_healthy()))


class TestTelegramFailureAndCrashSafety(NodeHealthTestBase):
    def test_telegram_send_failure_does_not_raise(self):
        import app.services.telegram_bot as tb
        async def failing_send(chat_id, text):
            raise RuntimeError("telegram is down")
        tb.send_message = failing_send
        self._make_operator()

        fake = FakeRPC(blocks=100, headers=100, block_time=NOW_TS - 7200)
        _patch_rpc(fake)
        _run(node_health.run_health_check())
        _run(node_health.run_health_check())  # must not raise despite telegram failing
        self.assertFalse(self._state().healthy)

    def test_monitor_exception_is_swallowed(self):
        def broken_get_rpc():
            raise RuntimeError("boom - should never crash the scheduler")
        import app.services.firo_rpc as firo_rpc
        firo_rpc.get_rpc = broken_get_rpc
        # Must not raise.
        _run(node_health.run_health_check())


class TestExternalReferenceDown(NodeHealthTestBase):
    def test_unreachable_reference_url_is_ignored(self):
        from app.core.config import get_settings
        settings = get_settings()
        settings.NODE_REFERENCE_URL = "http://127.0.0.1:1/unreachable"
        try:
            _patch_rpc(FakeRPC())
            _run(node_health.run_health_check())
            state = self._state()
            self.assertTrue(state.healthy)
        finally:
            settings.NODE_REFERENCE_URL = ""


class TestPaymentCreationGuard(NodeHealthTestBase):
    def test_node_healthy_defaults_true_before_first_check(self):
        # Cold start: no row yet - must default to healthy so invoice
        # creation isn't blocked before the monitor has run once.
        self.assertTrue(_run(node_health.node_healthy()))

    def test_node_healthy_false_once_flagged_unhealthy(self):
        import app.services.telegram_bot as tb
        async def fake_send(chat_id, text): return True
        tb.send_message = fake_send

        fake = FakeRPC(blocks=100, headers=100, block_time=NOW_TS - 7200)
        _patch_rpc(fake)
        _run(node_health.run_health_check())
        _run(node_health.run_health_check())
        self.assertFalse(_run(node_health.node_healthy()))


class TestRecurringBillingPostpones(NodeHealthTestBase):
    def test_bill_plan_postpones_without_failing_when_unhealthy(self):
        import app.services.telegram_bot as tb
        async def fake_send(chat_id, text): return True
        tb.send_message = fake_send

        fake = FakeRPC(blocks=100, headers=100, block_time=NOW_TS - 7200)
        _patch_rpc(fake)
        _run(node_health.run_health_check())
        _run(node_health.run_health_check())
        self.assertFalse(self._state().healthy)

        from app.services.recurring_billing import bill_plan
        from app.models.models import RecurringPlan

        async def _test():
            async with AsyncSessionLocal() as db:
                merchant = User(role=UserRole.merchant, email="m@example.com", username="m", hashed_password="x")
                db.add(merchant)
                await db.flush()
                plan = RecurringPlan(
                    merchant_id=merchant.id, title="Plan", amount_firo=1.0, interval="month",
                    customer_email="buyer@example.com", is_active=True,
                    next_run_at=datetime.now(timezone.utc), runs_count=0,
                )
                db.add(plan)
                await db.commit()
                result = await bill_plan(db, plan)
                return result, plan.runs_count, plan.last_run_at, plan.last_error

        result, runs_count, last_run_at, last_error = _run(_test())
        self.assertFalse(result.get("ok"))
        self.assertTrue(result.get("postponed"))
        self.assertEqual(runs_count, 0)       # not counted against max_runs
        self.assertIsNone(last_run_at)        # not recorded as if it ran
        self.assertIsNone(last_error)          # not recorded as a genuine failure


class TestSanitization(unittest.TestCase):
    def test_sanitize_strips_urls_and_hosts(self):
        msg = node_health._sanitize("Cannot reach Firo node: http://user:pass@10.0.0.5:8332 timed out")
        self.assertNotIn("10.0.0.5", msg)
        self.assertNotIn("8332", msg)
        self.assertNotIn("user:pass", msg)

    def test_sanitize_strips_bare_hostport(self):
        msg = node_health._sanitize("connection to node.example.com:8332 refused")
        self.assertNotIn("8332", msg)


if __name__ == "__main__":
    unittest.main()
