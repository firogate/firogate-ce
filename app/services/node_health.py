"""
app/services/node_health.py

Detects the class of incident that app/services/firo_rpc.py's
node_is_online() cannot: a node that answers every RPC call but whose tip
is stuck (e.g. rejecting a valid block). On 2026-12-27 the node sat at
height 1436700 for ~7 hours after rejecting block 1436701 with
invalid-mixhash; node_is_online() only pings, so it reported "online" the
whole time and FiroGate kept creating invoices nobody's payment could ever
reach.

This module never repairs the node (no reconsiderblock/invalidateblock,
no restart) - it only detects, alerts, and pauses the parts of FiroGate
that would otherwise hand out addresses nobody is watching.
"""
import json
from datetime import datetime, timezone

from loguru import logger
from sqlalchemy import select

from app.core.config import get_settings
from app.core.database import AsyncSessionLocal
from app.models.node_health import NodeHealthState

_BAD_STREAK_TO_UNHEALTHY = 2
_GOOD_STREAK_TO_HEALTHY = 3

# Matches http(s)://user:pass@host:port, bare host:port, and raw IPv4/IPv6 -
# anything that could reveal where the node lives. Applied to every reason
# string before it's persisted, logged, or sent to Telegram.
import re as _re
_URL_RE = _re.compile(r"https?://[^\s'\"]+", _re.IGNORECASE)
_HOSTPORT_RE = _re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b(?::\d+)?|\b[a-zA-Z0-9.-]+:\d{2,5}\b")


def _sanitize(msg: str) -> str:
    """Strip anything that looks like a URL, host:port, or bare IP from a
    message before it's logged, persisted, or alerted on. RPC connection
    errors can otherwise embed the node's URL/host/IP verbatim."""
    if not msg:
        return msg
    msg = _URL_RE.sub("[redacted]", msg)
    msg = _HOSTPORT_RE.sub("[redacted]", msg)
    return msg

# How long "headers - blocks > threshold" must hold continuously before it
# counts as a bad check, tracked here (not in the DB row) since it's only
# needed while evaluating a single check, not across restarts - a restart
# mid-observation just restarts the window, which is fine: it only delays
# the alert, never suppresses it.
_behind_since: float | None = None


def _aware(dt):
    if dt is not None and dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


async def _get_state(db) -> NodeHealthState:
    res = await db.execute(select(NodeHealthState).where(NodeHealthState.id == 1))
    state = res.scalar_one_or_none()
    if state is None:
        state = NodeHealthState(id=1, healthy=True, since=datetime.now(timezone.utc))
        db.add(state)
        await db.flush()
    return state


async def node_healthy() -> bool:
    """Cheap read for the request path (payment creation, etc). Defaults to
    True if we've never checked yet, so a cold start doesn't block invoice
    creation before the first health pass has even run."""
    try:
        async with AsyncSessionLocal() as db:
            state = await _get_state(db)
            return bool(state.healthy)
    except Exception as e:
        logger.warning(f"[node_health] node_healthy() check failed, assuming healthy: {e}")
        return True


async def get_health_snapshot() -> dict:
    """Used by diagnostics (panel_tools_api.py) - same persisted state, no
    second copy of the detection logic."""
    async with AsyncSessionLocal() as db:
        state = await _get_state(db)
        reasons = json.loads(state.reasons_json) if state.reasons_json else []
        return {
            "healthy":        bool(state.healthy),
            "reasons":        reasons,
            "since":          state.since.isoformat() if state.since else None,
            "last_checked_at": state.last_checked_at.isoformat() if state.last_checked_at else None,
            "last_height":    state.last_height,
            "last_block_age_s": state.last_block_age_s,
        }


async def _reference_height_behind(local_height: int) -> str | None:
    """Optional external sanity check. Returns a reason string if behind,
    None if ok OR unreachable (never penalized for being unreachable)."""
    settings = get_settings()
    url = (settings.NODE_REFERENCE_URL or "").strip()
    if not url:
        return None
    try:
        import httpx
        async with httpx.AsyncClient(timeout=5.0) as client:
            r = await client.get(url)
            r.raise_for_status()
            data = r.json()
        # Accept either a bare int/height or an object with a "height" key -
        # operators may point this at different explorer APIs.
        ref_height = data.get("height") if isinstance(data, dict) else int(data)
        if ref_height is None:
            return None
        behind = int(ref_height) - local_height
        if behind > settings.NODE_REFERENCE_MAX_BEHIND:
            return f"local height {local_height} is {behind} blocks behind reference ({ref_height})"
        return None
    except Exception as e:
        logger.debug(f"[node_health] reference height check unreachable, ignoring: {e}")
        return None


async def _evaluate() -> list[str]:
    """Returns a list of reasons the node is currently unhealthy (empty = healthy
    for this single check). Never raises - any unexpected error here becomes
    its own reason rather than crashing the scheduler."""
    global _behind_since
    settings = get_settings()
    reasons: list[str] = []

    from app.services.firo_rpc import get_rpc, FiroRPCError
    rpc = get_rpc()

    try:
        info = await rpc.get_blockchain_info()
    except FiroRPCError as e:
        _behind_since = None
        return [_sanitize(f"RPC unreachable: {e}")]
    except Exception as e:
        _behind_since = None
        return [_sanitize(f"RPC error: {e}")]

    height = info.get("blocks")
    headers = info.get("headers")
    chain = info.get("chain")
    ibd = bool(info.get("initialblockdownload"))

    if ibd:
        reasons.append("node reports initial block download in progress")

    # Stale tip (mainnet only - testnet can legitimately go quiet for a while).
    block_age_s = None
    best_hash = info.get("bestblockhash")
    if best_hash:
        try:
            header = await rpc.get_block_header(best_hash)
            if header.get("time"):
                block_age_s = max(0, int(datetime.now(timezone.utc).timestamp()) - int(header["time"]))
        except Exception:
            pass
    is_mainnet = chain not in ("test", "regtest")
    if is_mainnet and block_age_s is not None and block_age_s > settings.NODE_STALE_BLOCK_SECONDS:
        reasons.append(f"best block is {block_age_s}s old (> {settings.NODE_STALE_BLOCK_SECONDS}s)")

    # Behind on headers, sustained.
    import time as _t
    if height is not None and headers is not None and headers - height > settings.NODE_HEADERS_BEHIND_THRESHOLD:
        if _behind_since is None:
            _behind_since = _t.time()
        elif _t.time() - _behind_since > settings.NODE_HEADERS_BEHIND_MINUTES * 60:
            reasons.append(f"headers ({headers}) ahead of blocks ({height}) for over {settings.NODE_HEADERS_BEHIND_MINUTES} min")
    else:
        _behind_since = None

    # Rejected/invalid tip above the current active height - the incident
    # this monitor exists for. An invalid tip at or below the active height
    # is just normal chain history (an old orphaned branch) and is ignored.
    try:
        tips = await rpc.call("getchaintips")
        if isinstance(tips, list) and height is not None:
            for tip in tips:
                if tip.get("status") == "invalid" and (tip.get("height") or 0) > height:
                    reasons.append(
                        f"node rejected block at height {tip.get('height')} "
                        f"(status=invalid, active height={height})"
                    )
                    break
    except Exception as e:
        logger.debug(f"[node_health] getchaintips failed, skipping that check: {e}")

    # Peers.
    try:
        net = await rpc.get_network_info()
        peers = net.get("connections")
        if peers is not None and peers < settings.NODE_MIN_PEERS:
            reasons.append(f"only {peers} peer(s) connected (< {settings.NODE_MIN_PEERS})")
    except Exception as e:
        logger.debug(f"[node_health] getnetworkinfo failed, skipping peer check: {e}")

    # Optional external reference height.
    if height is not None:
        ref_reason = await _reference_height_behind(height)
        if ref_reason:
            reasons.append(ref_reason)

    return reasons


async def _send_alert(kind: str, state: NodeHealthState, reasons: list[str]) -> None:
    """kind: 'unhealthy' | 'reminder' | 'recovery'. Sends to every operator
    with a linked Telegram chat - never to merchants."""
    from app.models.models import User, UserRole
    from app.services.telegram_bot import send_message

    now = datetime.now(timezone.utc)
    async with AsyncSessionLocal() as db:
        res = await db.execute(
            select(User).where(User.role == UserRole.operator, User.telegram_chat_id.is_not(None))
        )
        operators = res.scalars().all()
    if not operators:
        return

    def esc(s: str) -> str:
        s = _sanitize(s or "")
        return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

    ts = now.strftime("%Y-%m-%d %H:%M UTC")
    if kind == "unhealthy":
        reason_lines = "\n".join(f"• {esc(r)}" for r in reasons) or "• (no detail)"
        text = (
            "⚠️ <b>Firo node unhealthy</b>\n\n"
            f"{reason_lines}\n\n"
            f"<b>Height:</b> {state.last_height if state.last_height is not None else '—'}\n"
            f"<b>Last block age:</b> {state.last_block_age_s if state.last_block_age_s is not None else '—'}s\n"
            f"<b>Time:</b> {ts}\n\n"
            "Payment creation is paused until this clears. Nothing has been changed on the node automatically."
        )
    elif kind == "reminder":
        reason_lines = "\n".join(f"• {esc(r)}" for r in reasons) or "• (no detail)"
        text = (
            "⏰ <b>Still unhealthy</b>\n\n"
            f"{reason_lines}\n\n"
            f"<b>Time:</b> {ts}"
        )
    else:  # recovery
        started = _aware(state.outage_started_at)
        duration = "unknown duration"
        if started:
            secs = int((now - started).total_seconds())
            h, rem = divmod(secs, 3600)
            m = rem // 60
            duration = f"{h}h {m}m" if h else f"{m}m"
        text = (
            "✅ <b>Firo node recovered</b>\n\n"
            f"<b>Outage duration:</b> {esc(duration)}\n"
            f"<b>Time:</b> {ts}\n\n"
            "Payment creation has resumed."
        )

    for op in operators:
        try:
            await send_message(op.telegram_chat_id, text)
        except Exception as e:
            logger.warning(f"[node_health] telegram send failed for operator {op.id[:8]}: {e}")
            # Deliberately don't mark last_alert_at as sent on failure for this
            # path - the caller still updates it once per cycle regardless,
            # since retrying on the very next 60s tick for every operator
            # individually would need per-operator state we don't have; the
            # next scheduled reminder/unhealthy tick will try again.


async def run_health_check() -> None:
    """Scheduler entrypoint. Must never raise - a monitor crash must not
    take down the scheduler or the app."""
    try:
        await _run_health_check_inner()
    except Exception as e:
        logger.error(f"[node_health] health check crashed, will retry next cycle: {_sanitize(str(e))}")


async def _run_health_check_inner() -> None:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    reasons = await _evaluate()
    is_bad_this_check = bool(reasons)

    async with AsyncSessionLocal() as db:
        state = await _get_state(db)
        was_healthy = bool(state.healthy)

        if is_bad_this_check:
            state.consecutive_bad += 1
            state.consecutive_good = 0
        else:
            state.consecutive_good += 1
            state.consecutive_bad = 0

        # Snapshot latest readings regardless of healthy/unhealthy transition,
        # for diagnostics.
        try:
            from app.services.firo_rpc import get_rpc
            info = await get_rpc().get_blockchain_info()
            state.last_height = info.get("blocks")
        except Exception:
            pass
        state.last_checked_at = now

        became_unhealthy = False
        became_healthy = False

        if was_healthy and state.consecutive_bad >= _BAD_STREAK_TO_UNHEALTHY:
            state.healthy = False
            state.since = now
            state.outage_started_at = now
            state.reasons_json = json.dumps(reasons)
            became_unhealthy = True
        elif not was_healthy and state.consecutive_good >= _GOOD_STREAK_TO_HEALTHY:
            state.healthy = True
            state.since = now
            state.reasons_json = None
            became_healthy = True
        elif not was_healthy:
            # Still unhealthy - keep the latest reasons visible even if this
            # particular check passed (reasons only cleared on full recovery).
            if reasons:
                state.reasons_json = json.dumps(reasons)

        snapshot_reasons = json.loads(state.reasons_json) if state.reasons_json else reasons
        snapshot = NodeHealthState(
            healthy=state.healthy, last_height=state.last_height,
            last_block_age_s=state.last_block_age_s, outage_started_at=state.outage_started_at,
        )

        send_unhealthy_alert = False
        send_reminder = False
        send_recovery = False

        if became_unhealthy:
            send_unhealthy_alert = True
            state.last_alert_at = now
        elif became_healthy:
            send_recovery = True
            state.last_alert_at = now
        elif not state.healthy:
            last = _aware(state.last_alert_at)
            if last is None or (now - last).total_seconds() >= settings.NODE_HEALTH_ALERT_INTERVAL_MINUTES * 60:
                send_reminder = True
                state.last_alert_at = now

        db.add(state)
        await db.commit()

        alert_kind = "unhealthy" if send_unhealthy_alert else ("recovery" if send_recovery else ("reminder" if send_reminder else None))

    if alert_kind:
        try:
            await _send_alert(alert_kind, snapshot, snapshot_reasons)
        except Exception as e:
            logger.warning(f"[node_health] alert dispatch failed: {e}")
