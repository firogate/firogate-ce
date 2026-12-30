"""
app/api/refund_requests.py

Non-custodial overpayment refund requests:
  - Customer-facing endpoints (public_router): submit a refund request or
    explicitly decline one, from the checkout page. Authorized the same
    way every other public checkout endpoint is -- the per-payment
    checkout token (see app/api/payments.py's `_checkout_token` /
    `verify_checkout_token`), never a customer-supplied payment id alone.
  - Merchant-facing endpoints (router): list/approve/reject/submit a txid
    for verification. Reuses the existing API-permission dependency.

All business logic (what's eligible, how much, destination validation,
allocation, verification) lives in app.services.refund_engine and
app.services.refund_verification -- this module is just auth + wiring.
"""
import asyncio
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.payments import get_merchant, require_api_permission, _checkout_token
from app.core.database import get_db
from app.core.rate_limit import rate_limit_check
from app.core.security import verify_checkout_token
from app.models.models import Payment, User
from app.models.refunds import RefundRequest, RefundRequestStatus
from app.services.refund_engine import (
    RefundEngineError, calculate_overpayment, create_refund_request,
    record_continue_without_refund, approve_refund, reject_refund,
    get_or_open_decision_window, expire_decision_if_due, decision_window_state,
)
from app.services.refund_verification import verify_refund_txid, valid_txid_format

public_router = APIRouter(prefix="/api/payments/public", tags=["refund-requests"])
router = APIRouter(prefix="/api", tags=["refund-requests"])


def _refund_public_dict(r: RefundRequest) -> dict:
    return {
        "id": r.id,
        "status": r.status.value if hasattr(r.status, "value") else r.status,
        "destination_type": r.destination_type.value if hasattr(r.destination_type, "value") else r.destination_type,
        "excess_firo": r.excess_amount_firo,
        "requested_at": r.requested_at.isoformat() if r.requested_at else None,
    }


def _refund_merchant_dict(r: RefundRequest) -> dict:
    return {
        "id": r.id,
        "payment_id": r.payment_id,
        "status": r.status.value if hasattr(r.status, "value") else r.status,
        "destination_type": r.destination_type.value if hasattr(r.destination_type, "value") else r.destination_type,
        "destination_address": r.destination_address,
        "invoice_amount_firo": r.invoice_amount_firo,
        "received_amount_firo": r.received_amount_firo,
        "excess_amount_firo": r.excess_amount_firo,
        "network_fee_firo": r.network_fee_firo,
        "amount_delivered_firo": r.amount_delivered_firo,
        "outgoing_txid": r.outgoing_txid,
        "verification_result": r.verification_result,
        "verification_detail": r.verification_detail,
        "rejection_reason": r.rejection_reason,
        "requested_at": r.requested_at.isoformat() if r.requested_at else None,
        "approved_at": r.approved_at.isoformat() if r.approved_at else None,
        "rejected_at": r.rejected_at.isoformat() if r.rejected_at else None,
        "broadcast_at": r.broadcast_at.isoformat() if r.broadcast_at else None,
        "completed_at": r.completed_at.isoformat() if r.completed_at else None,
    }


async def _own_payment_locked(db: AsyncSession, payment_id: str, token: str) -> Payment:
    """Same authorization model as every other public checkout endpoint:
    the opaque per-payment checkout token, never the payment id alone
    (which is just a UUID an attacker could guess/enumerate)."""
    res = await db.execute(select(Payment).where(Payment.id == payment_id).with_for_update())
    p = res.scalar_one_or_none()
    if not p:
        raise HTTPException(404, "Payment not found")
    created_ts = p.created_at.isoformat() if p.created_at else ""
    if not token or not verify_checkout_token(payment_id, created_ts, token):
        raise HTTPException(403, "Invalid checkout token")
    return p


class RefundRequestIn(BaseModel):
    destination_type: str
    destination_address: str


@public_router.get("/{payment_id}/refund-status")
async def refund_status(payment_id: str, request: Request, db: AsyncSession = Depends(get_db)):
    """Standalone endpoint kept for completeness/polling even though
    /api/public/{id} (the main status poll) already embeds this same
    block -- some callers may want to poll just this, more cheaply."""
    token = _checkout_token(request)
    res = await db.execute(select(Payment).where(Payment.id == payment_id))
    p = res.scalar_one_or_none()
    if not p:
        raise HTTPException(404, "Payment not found")
    created_ts = p.created_at.isoformat() if p.created_at else ""
    if not token or not verify_checkout_token(payment_id, created_ts, token):
        raise HTTPException(403, "Invalid checkout token")

    calc = await calculate_overpayment(db, p)
    existing = (await db.execute(
        select(RefundRequest).where(RefundRequest.payment_id == p.id).order_by(RefundRequest.requested_at.desc())
    )).scalars().first()
    out = {"eligible": calc["eligible"] and existing is None, "excess_firo": calc["available_excess_firo"], "request": None, "decision": None}
    if existing is not None:
        out["request"] = _refund_public_dict(existing)
    elif calc["eligible"]:
        decision = await get_or_open_decision_window(db, p)
        decision = await expire_decision_if_due(db, decision)
        await db.commit()
        out["decision"] = decision_window_state(decision)
        if decision.decision is not None:
            out["eligible"] = False
    return out


@public_router.post("/{payment_id}/refund-request", status_code=201)
async def submit_refund_request(
    payment_id: str, body: RefundRequestIn, request: Request, db: AsyncSession = Depends(get_db),
):
    await rate_limit_check(request, max_requests=5, window_seconds=60, key_prefix="refund_request")
    token = _checkout_token(request)
    p = await _own_payment_locked(db, payment_id, token)
    try:
        r = await create_refund_request(db, p, body.destination_type, body.destination_address)
        await db.commit()
    except RefundEngineError as e:
        await db.rollback()
        raise HTTPException(e.status_code, e.message)
    return _refund_public_dict(r)


@public_router.post("/{payment_id}/refund-decline", status_code=200)
async def decline_refund(payment_id: str, request: Request, db: AsyncSession = Depends(get_db)):
    """'Continue Without Refund' -- an explicit customer action, recorded
    as such. Never inferred from the window simply expiring."""
    await rate_limit_check(request, max_requests=5, window_seconds=60, key_prefix="refund_decline")
    token = _checkout_token(request)
    p = await _own_payment_locked(db, payment_id, token)
    try:
        decision = await record_continue_without_refund(db, p)
        await db.commit()
    except RefundEngineError as e:
        await db.rollback()
        raise HTTPException(e.status_code, e.message)
    return decision_window_state(decision)


# ───────────────────── merchant dashboard endpoints ─────────────────────

async def _own_refund(db: AsyncSession, merchant: User, refund_id: str) -> RefundRequest:
    res = await db.execute(
        select(RefundRequest).where(RefundRequest.id == refund_id, RefundRequest.merchant_id == merchant.id).with_for_update()
    )
    r = res.scalar_one_or_none()
    if not r:
        raise HTTPException(404, "Refund request not found")
    return r


@router.get("/refund-requests")
async def list_refund_requests(
    merchant: User = Depends(require_api_permission("read_invoice")),
    db: AsyncSession = Depends(get_db),
    status: str | None = None,
    limit: int = 100,
):
    stmt = select(RefundRequest).where(RefundRequest.merchant_id == merchant.id)
    if status:
        stmt = stmt.where(RefundRequest.status == status)
    stmt = stmt.order_by(RefundRequest.requested_at.desc()).limit(max(1, min(limit, 500)))
    res = await db.execute(stmt)
    return [_refund_merchant_dict(r) for r in res.scalars().all()]


@router.get("/refund-requests/{refund_id}")
async def get_refund_request(
    refund_id: str,
    merchant: User = Depends(require_api_permission("read_invoice")),
    db: AsyncSession = Depends(get_db),
):
    r = await _own_refund(db, merchant, refund_id)
    return _refund_merchant_dict(r)


@router.post("/refund-requests/{refund_id}/approve")
async def approve_refund_request(
    refund_id: str,
    merchant: User = Depends(require_api_permission("manage_refunds")),
    db: AsyncSession = Depends(get_db),
):
    r = await _own_refund(db, merchant, refund_id)
    try:
        r = await approve_refund(db, r, merchant.id)
        await db.commit()
    except RefundEngineError as e:
        await db.rollback()
        raise HTTPException(e.status_code, e.message)
    return _refund_merchant_dict(r)


class RejectIn(BaseModel):
    reason: str | None = None


@router.post("/refund-requests/{refund_id}/reject")
async def reject_refund_request(
    refund_id: str,
    body: RejectIn,
    merchant: User = Depends(require_api_permission("manage_refunds")),
    db: AsyncSession = Depends(get_db),
):
    r = await _own_refund(db, merchant, refund_id)
    try:
        r = await reject_refund(db, r, merchant.id, body.reason)
        await db.commit()
    except RefundEngineError as e:
        await db.rollback()
        raise HTTPException(e.status_code, e.message)
    return _refund_merchant_dict(r)


class SubmitTxidIn(BaseModel):
    txid: str


@router.post("/refund-requests/{refund_id}/txid")
async def submit_refund_txid(
    refund_id: str,
    body: SubmitTxidIn,
    merchant: User = Depends(require_api_permission("manage_refunds")),
    db: AsyncSession = Depends(get_db),
):
    """The operator reports the txid of the refund they just sent manually
    from their own wallet. This does NOT mark the refund completed by
    itself -- it triggers independent verification, and the resulting
    status (completed / failed / manual_review / still-broadcast-pending-
    confirmation) is whatever verify_refund_txid actually determines."""
    r = await _own_refund(db, merchant, refund_id)
    if r.status not in (RefundRequestStatus.approved, RefundRequestStatus.ready_to_send, RefundRequestStatus.broadcast, RefundRequestStatus.manual_review, RefundRequestStatus.failed):
        raise HTTPException(409, f"Cannot submit a transaction for a refund in status '{r.status.value}'.")
    txid = (body.txid or "").strip()
    if not valid_txid_format(txid):
        raise HTTPException(422, "Enter a valid 64-character transaction hash.")

    r.outgoing_txid = txid
    r.broadcast_at = r.broadcast_at or datetime.now(timezone.utc)
    r.status = RefundRequestStatus.broadcast
    db.add(r)
    await db.commit()

    result = await verify_refund_txid(r, txid)
    r.status = result["status"]
    r.verification_result = result["status"].value if hasattr(result["status"], "value") else result["status"]
    r.verification_detail = result["detail"]
    if result.get("amount_firo") is not None:
        r.amount_delivered_firo = result["amount_firo"]
    if r.status == RefundRequestStatus.completed:
        r.completed_at = datetime.now(timezone.utc)
    db.add(r)
    await db.commit()
    await db.refresh(r)

    asyncio.create_task(_fire_refund_webhook(r))
    return _refund_merchant_dict(r)


async def _fire_refund_webhook(r: RefundRequest):
    """Separate from the legacy 'payment.refunded' event (app/api/refunds.py)
    on purpose -- that event historically meant 'merchant recorded a
    refund they already did', and firing it here for a mere request or
    approval would misrepresent an unverified/unsent refund as a
    completed blockchain transfer. These new events are explicit about
    which stage actually happened."""
    try:
        from app.services.webhook import fire_event_webhook
        event = {
            RefundRequestStatus.completed: "refund.completed",
            RefundRequestStatus.failed: "refund.failed",
            RefundRequestStatus.manual_review: "refund.manual_review",
        }.get(r.status)
        if not event:
            return
        await fire_event_webhook(r.merchant_id, event, {
            "refund_id": r.id,
            "payment_id": r.payment_id,
            "destination_type": r.destination_type.value if hasattr(r.destination_type, "value") else r.destination_type,
            "excess_firo": r.excess_amount_firo,
            "amount_delivered_firo": r.amount_delivered_firo,
            "outgoing_txid": r.outgoing_txid,
            "status": r.status.value if hasattr(r.status, "value") else r.status,
        })
    except Exception as e:
        from loguru import logger
        logger.warning(f"[refund_requests] webhook fire failed for refund {r.id[:8]}: {e}")
