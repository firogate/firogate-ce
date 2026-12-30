"""
app/services/refund_engine.py

Non-custodial overpayment refund logic. FiroGate never holds a spend key
for Spark or Transparent wallets (see app/api/spark_connect.py's stated
guarantee) -- the operator sends the actual refund manually from their
own wallet. This module owns everything FiroGate CAN safely do around
that: calculating the real overpayment from verified payment records
only, validating destinations, preventing double-allocation, and
verifying (to the extent the available data permits) that a reported
outgoing transaction really matches an approved request.

Security invariant, repeated because it's the whole point of this file:
every number here comes from the DB's own Payment row (amount_firo,
amount_received, as already verified by the payment engine/scanner).
Nothing here ever reads an amount or status from request input.
"""
import re
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from loguru import logger

from app.core.config import get_settings
from app.models.models import Payment, PaymentStatus
from app.models.refunds import (
    RefundRequest, RefundRequestStatus, RefundDestinationType, RefundDecision,
)

_EPS = 1e-8

# Spark addresses (mainnet "s1..."/testnet "sw1..." per the native encoder's
# bech32-style HRP -- see app/services/sparkmobile.py's getAddressFromFullViewKey)
# are long bech32 strings. We cannot cryptographically validate an arbitrary
# customer-supplied Spark address (that needs the recipient's own view key,
# which FiroGate never has for a destination it doesn't own) -- this is a
# format/shape check only, same honesty level as _valid_firo_address in
# app/api/wallet_auth.py for transparent addresses.
_SPARK_ADDR_RE = re.compile(r"^(s1|sw1|sr1)[a-z0-9]{20,150}$", re.IGNORECASE)


class RefundEngineError(Exception):
    def __init__(self, status_code: int, message: str):
        self.status_code = status_code
        self.message = message
        super().__init__(message)


def _valid_transparent_address(a: str) -> bool:
    a = (a or "").strip()
    return 26 <= len(a) <= 64 and a[:1] in ("T", "a", "t")


def _valid_spark_address(a: str) -> bool:
    a = (a or "").strip()
    return bool(_SPARK_ADDR_RE.match(a))


def validate_destination(destination_type: str, address: str) -> str:
    """Returns the trimmed address if it passes a format check for the
    given destination type, else raises RefundEngineError(422, ...)."""
    address = (address or "").strip()
    if destination_type == RefundDestinationType.spark.value:
        if not _valid_spark_address(address):
            raise RefundEngineError(422, "Enter a valid Spark address.")
    elif destination_type == RefundDestinationType.transparent.value:
        if not _valid_transparent_address(address):
            raise RefundEngineError(422, "Enter a valid Firo address.")
    else:
        raise RefundEngineError(422, "Choose Spark or Transparent.")
    return address


async def _allocated_total(db: AsyncSession, payment_id: str) -> float:
    """Sum of excess already allocated to non-terminal-failed refund
    requests for this payment. `rejected`/`failed` free up their
    allocation; every other status (including `requested` -- not yet
    approved, but still a live claim on the excess) counts against the
    available balance, so two concurrent requests can't both claim the
    same coins."""
    res = await db.execute(select(RefundRequest).where(RefundRequest.payment_id == payment_id))
    total = 0.0
    for r in res.scalars().all():
        if r.status in (RefundRequestStatus.rejected, RefundRequestStatus.failed):
            continue
        total += float(r.excess_amount_firo or 0)
    return round(total, 8)


async def calculate_overpayment(db: AsyncSession, payment: Payment) -> dict:
    """The one authoritative place this number is computed. Always derives
    from the Payment row's own amount_firo/amount_received -- never from
    anything the client supplies. Returns a dict describing whether a
    refund is currently offerable and for how much."""
    invoice_amount = float(payment.amount_firo or 0)
    received = float(payment.amount_received or 0)
    gross_excess = max(0.0, round(received - invoice_amount, 8))

    already_allocated = await _allocated_total(db, payment.id)
    available_excess = max(0.0, round(gross_excess - already_allocated, 8))

    settings = get_settings()
    eligible_status = payment.status in (PaymentStatus.confirmed, PaymentStatus.confirming)
    eligible = (
        eligible_status
        and available_excess > settings.REFUND_MIN_EXCESS_FIRO + _EPS
    )

    return {
        "invoice_amount_firo": round(invoice_amount, 8),
        "received_amount_firo": round(received, 8),
        "gross_excess_firo": gross_excess,
        "already_allocated_firo": already_allocated,
        "available_excess_firo": available_excess,
        "eligible": eligible,
    }


async def get_or_open_decision_window(db: AsyncSession, payment: Payment) -> RefundDecision:
    """Idempotently fetches (or creates) the RefundDecision row for this
    payment, opening a fresh backend-controlled window the first time an
    overpayment becomes visible. The deadline, once set, is never
    extended by re-calling this -- only a brand-new row ever gets a new
    window, so a customer can't keep the window open indefinitely by
    repeatedly polling the status endpoint."""
    res = await db.execute(select(RefundDecision).where(RefundDecision.payment_id == payment.id))
    d = res.scalar_one_or_none()
    if d is not None:
        return d
    settings = get_settings()
    now = datetime.now(timezone.utc)
    d = RefundDecision(
        payment_id=payment.id,
        window_opened_at=now,
        window_closes_at=now + timedelta(minutes=settings.REFUND_DECISION_WINDOW_MINUTES),
    )
    db.add(d)
    await db.flush()
    return d


def decision_window_state(decision: RefundDecision | None) -> dict:
    if decision is None:
        return {"open": False, "closes_at": None, "decision": None, "seconds_left": 0}
    now = datetime.now(timezone.utc)
    closes_at = decision.window_closes_at
    if closes_at.tzinfo is None:
        closes_at = closes_at.replace(tzinfo=timezone.utc)
    seconds_left = max(0, int((closes_at - now).total_seconds()))
    # The backend is authoritative: "open" is a live computation against
    # window_closes_at, not a stored boolean the frontend's clock could
    # drift away from.
    is_open = decision.decision is None and seconds_left > 0
    return {
        "open": is_open,
        "closes_at": closes_at.isoformat(),
        "decision": decision.decision,
        "seconds_left": seconds_left,
    }


async def record_continue_without_refund(db: AsyncSession, payment: Payment) -> RefundDecision:
    """Explicit customer action -- never inferred from a timeout. Rejects
    if a decision was already made or a request already exists, so this
    can't be used to retroactively "undo" a submitted request."""
    decision = await get_or_open_decision_window(db, payment)
    if decision.decision is not None:
        raise RefundEngineError(409, "A decision has already been recorded for this payment.")
    existing = await db.execute(
        select(RefundRequest.id).where(RefundRequest.payment_id == payment.id).limit(1)
    )
    if existing.scalar_one_or_none():
        raise RefundEngineError(409, "A refund request already exists for this payment.")
    decision.decision = "declined"
    decision.decided_at = datetime.now(timezone.utc)
    db.add(decision)
    await db.flush()
    return decision


async def expire_decision_if_due(db: AsyncSession, decision: RefundDecision) -> RefundDecision:
    """Called from read paths (never trusts a client claim that time is
    up) -- if the window has passed with no decision and no request, marks
    it expired so it stops being offered. This does NOT create a refund
    and does NOT treat the expiry as consent; it simply closes the window
    per the merchant/operator policy of 'no response = no refund, request
    the full window to open a new one if a fresh overpayment occurs'."""
    if decision.decision is not None:
        return decision
    now = datetime.now(timezone.utc)
    closes_at = decision.window_closes_at
    if closes_at.tzinfo is None:
        closes_at = closes_at.replace(tzinfo=timezone.utc)
    if now >= closes_at:
        existing = await db.execute(
            select(RefundRequest.id).where(RefundRequest.payment_id == decision.payment_id).limit(1)
        )
        if not existing.scalar_one_or_none():
            decision.decision = "expired"
            decision.decided_at = now
            db.add(decision)
            await db.flush()
    return decision


async def create_refund_request(
    db: AsyncSession,
    payment: Payment,
    destination_type: str,
    destination_address: str,
) -> RefundRequest:
    """The only path that creates a RefundRequest. Re-derives eligibility
    and the available excess itself right before creating the row (never
    trusts a value computed earlier in the request, e.g. from an initial
    GET) -- this plus the row-level lock the caller takes on `payment`
    before calling this is what prevents two concurrent submissions from
    both allocating the same excess."""
    calc = await calculate_overpayment(db, payment)
    if not calc["eligible"]:
        raise RefundEngineError(409, "No refundable overpayment is currently available for this payment.")

    decision = await get_or_open_decision_window(db, payment)
    await expire_decision_if_due(db, decision)
    if decision.decision is not None:
        raise RefundEngineError(409, "The refund decision window for this payment has closed.")

    existing = await db.execute(
        select(RefundRequest.id).where(RefundRequest.payment_id == payment.id).limit(1)
    )
    if existing.scalar_one_or_none():
        raise RefundEngineError(409, "A refund request already exists for this payment.")

    address = validate_destination(destination_type, destination_address)

    r = RefundRequest(
        payment_id=payment.id,
        merchant_id=payment.merchant_id,
        invoice_amount_firo=calc["invoice_amount_firo"],
        received_amount_firo=calc["received_amount_firo"],
        excess_amount_firo=calc["available_excess_firo"],
        destination_type=destination_type,
        destination_address=address,
        status=RefundRequestStatus.requested,
    )
    db.add(r)
    # The decision row's existence (regardless of its `decision` column,
    # which stays None here) is what future eligibility/window checks key
    # off of via the "existing request?" query above -- no separate flag
    # needed on RefundDecision itself for the "requested" case.
    await db.flush()
    logger.info(
        f"[refund_engine] refund request {r.id[:8]} created for payment {payment.id[:8]} "
        f"excess={r.excess_amount_firo:.8f} dest={destination_type}"
    )
    return r


async def approve_refund(db: AsyncSession, refund: RefundRequest, operator_id: str) -> RefundRequest:
    if refund.status not in (RefundRequestStatus.requested, RefundRequestStatus.pending_approval):
        raise RefundEngineError(409, f"Cannot approve a refund in status '{refund.status.value}'.")
    # Re-verify the excess is still legitimately available right now -- a
    # stray dust coin, a different concurrently-approved request, or an
    # upstream data correction could have changed things since the
    # request was submitted.
    res = await db.execute(select(Payment).where(Payment.id == refund.payment_id).with_for_update())
    payment = res.scalar_one_or_none()
    if payment is None:
        raise RefundEngineError(404, "Original payment not found.")
    calc = await calculate_overpayment(db, payment)
    # already_allocated includes this very refund (status requested), so
    # add its own amount back to get "available excluding this request".
    available_excluding_self = round(calc["available_excess_firo"] + float(refund.excess_amount_firo or 0), 8)
    if refund.excess_amount_firo > available_excluding_self + _EPS:
        raise RefundEngineError(409, "The approved amount is no longer fully available; re-check the payment.")

    refund.status = RefundRequestStatus.approved
    refund.approved_at = datetime.now(timezone.utc)
    refund.approved_by = operator_id
    db.add(refund)
    await db.flush()
    return refund


async def reject_refund(db: AsyncSession, refund: RefundRequest, operator_id: str, reason: str | None) -> RefundRequest:
    if refund.status in (RefundRequestStatus.completed, RefundRequestStatus.rejected):
        raise RefundEngineError(409, f"Cannot reject a refund in status '{refund.status.value}'.")
    refund.status = RefundRequestStatus.rejected
    refund.rejected_at = datetime.now(timezone.utc)
    refund.rejected_by = operator_id
    refund.rejection_reason = (reason or "").strip()[:280] or None
    db.add(refund)
    await db.flush()
    return refund
