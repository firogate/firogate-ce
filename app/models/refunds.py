"""
app/models/refunds.py

Non-custodial overpayment refund requests. FiroGate never holds spend
keys for Spark or Transparent wallets (see app/api/spark_connect.py) --
this table tracks a REQUEST for the operator to manually send FIRO back
to a customer from the operator's own wallet, plus whatever verification
FiroGate can perform afterward from public chain data / the merchant's
existing view key. It is deliberately separate from the legacy `Refund`
ledger table (app/models/models.py) which stays as-is for merchants who
just want to log a refund they already made by hand outside this flow.
"""
from enum import Enum as PyEnum
from sqlalchemy import (
    Boolean, Column, DateTime, Float, ForeignKey, Integer, String, Text, Enum
)
from app.core.database import Base
from app.models.models import _now, _uuid


class RefundRequestStatus(str, PyEnum):
    requested        = "requested"        # customer submitted, awaiting merchant review
    pending_approval = "pending_approval"  # alias state kept distinct from `requested` for dashboards that want to show a "needs action" queue separately from "just came in"
    approved          = "approved"         # merchant approved; operator has not yet reported sending it
    ready_to_send     = "ready_to_send"    # same as approved, kept for clarity once this request is the active one FiroGate expects a txid for
    broadcast         = "broadcast"        # operator submitted a txid; verification pending/in progress
    completed         = "completed"        # outgoing tx independently verified by FiroGate (transparent) or accepted after the strongest available Spark check
    rejected          = "rejected"         # merchant explicitly declined
    failed            = "failed"           # verification concluded the submitted txid does NOT match this request
    manual_review     = "manual_review"    # verification inconclusive (chiefly Spark) -- a human must confirm out-of-band; never auto-promoted to completed
    expired           = "expired"          # decision window passed with no refund request submitted (see RefundDecision)


class RefundDestinationType(str, PyEnum):
    spark       = "spark"
    transparent = "transparent"


class RefundRequest(Base):
    __tablename__ = "refund_requests"

    id                 = Column(String(36), primary_key=True, default=_uuid)
    payment_id         = Column(String, ForeignKey("payments.id", ondelete="CASCADE"), nullable=False, index=True)
    merchant_id        = Column(String, ForeignKey("users.id"), nullable=False, index=True)

    # Snapshot of the backend-calculated figures AT REQUEST TIME, so the
    # dashboard can always show what the customer was actually offered even
    # if amount_received later changes (e.g. a stray late coin arrives).
    # The authoritative, current-moment eligibility check is always redone
    # against live Payment columns before any allocation or approval -
    # these snapshot columns are for display/audit, never re-trusted as
    # current truth.
    invoice_amount_firo  = Column(Float, nullable=False)
    received_amount_firo = Column(Float, nullable=False)
    excess_amount_firo   = Column(Float, nullable=False)

    destination_type    = Column(Enum(RefundDestinationType, native_enum=False, create_constraint=True), nullable=False)
    destination_address = Column(String(256), nullable=False)

    status = Column(
        Enum(RefundRequestStatus, native_enum=False, create_constraint=True),
        default=RefundRequestStatus.requested, nullable=False, index=True,
    )

    # Network fee is never invented -- it stays null until the operator's
    # manual send and (for transparent) the resulting tx's own fee can be
    # read back from the chain, or the operator reports what their wallet
    # charged. amount_delivered is received-at-destination once verified,
    # not assumed equal to excess_amount_firo.
    network_fee_firo    = Column(Float, nullable=True)
    amount_delivered_firo = Column(Float, nullable=True)

    outgoing_txid       = Column(String(64), nullable=True)
    verification_result = Column(String(32), nullable=True)   # e.g. "verified_transparent", "unverifiable_spark", "mismatch"
    verification_detail = Column(Text, nullable=True)         # human-readable, sanitized -- never raw RPC/node connection errors

    rejection_reason    = Column(String(280), nullable=True)

    requested_at = Column(DateTime(timezone=True), default=_now, index=True)
    approved_at  = Column(DateTime(timezone=True), nullable=True)
    approved_by  = Column(String, ForeignKey("users.id"), nullable=True)
    rejected_at  = Column(DateTime(timezone=True), nullable=True)
    rejected_by  = Column(String, ForeignKey("users.id"), nullable=True)
    broadcast_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    updated_at   = Column(DateTime(timezone=True), default=_now, onupdate=_now)


class RefundDecision(Base):
    """One row per Payment: tracks the customer's explicit decision (or the
    still-open decision window) so 'Continue Without Refund' and request
    submission are mutually exclusive and idempotent, and so an expired
    window is never silently treated as consent. The backend -- never a
    JS countdown -- is the source of truth for the deadline."""
    __tablename__ = "refund_decisions"

    id            = Column(String(36), primary_key=True, default=_uuid)
    payment_id    = Column(String, ForeignKey("payments.id", ondelete="CASCADE"), nullable=False, unique=True, index=True)

    # requested is not duplicated here: a RefundRequest row existing for
    # this payment_id IS "requested". This table only needs to represent
    # the other two terminal states, plus the open window.
    decision      = Column(String(16), nullable=True)  # None (open) | "declined" | "expired"
    decided_at    = Column(DateTime(timezone=True), nullable=True)

    window_opened_at  = Column(DateTime(timezone=True), default=_now, nullable=False)
    window_closes_at  = Column(DateTime(timezone=True), nullable=False)
