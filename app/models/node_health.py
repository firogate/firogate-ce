from sqlalchemy import Column, DateTime, Integer, String, Boolean
from app.models.models import Base, _now


class NodeHealthState(Base):
    """
    Single persisted row (id=1) tracking the Firo node's health, independent
    of the in-memory ping cache in firo_rpc.node_is_online(). That cache only
    answers "did the node respond" — a node can respond to every RPC call
    while its tip is stuck on a rejected block, which is exactly what caused
    the 2026-12-27 incident this table exists to catch.

    Persisted (not just in-memory) so a process restart doesn't reset the
    hysteresis counters or let a duplicate "went unhealthy" alert go out,
    and so a restart mid-outage still shows "unhealthy" rather than silently
    reverting to a default healthy state.
    """
    __tablename__ = "node_health_state"

    id                = Column(Integer, primary_key=True, default=1)
    healthy           = Column(Boolean, default=True, nullable=False)
    reasons_json       = Column(String(1024), nullable=True)   # list[str], JSON-encoded
    since             = Column(DateTime(timezone=True), default=_now)   # when current healthy/unhealthy state began
    consecutive_bad   = Column(Integer, default=0, nullable=False)
    consecutive_good  = Column(Integer, default=0, nullable=False)
    last_alert_at     = Column(DateTime(timezone=True), nullable=True)  # last unhealthy/reminder message sent
    outage_started_at = Column(DateTime(timezone=True), nullable=True)  # cleared on recovery
    last_checked_at   = Column(DateTime(timezone=True), nullable=True)
    last_height       = Column(Integer, nullable=True)
    last_block_age_s  = Column(Integer, nullable=True)
