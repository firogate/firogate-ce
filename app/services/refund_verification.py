"""
app/services/refund_verification.py

Verifies an operator-reported outgoing refund transaction against an
approved RefundRequest. The TXID the operator submits is a LOOKUP
REFERENCE, never proof by itself -- every field that matters (network,
destination, amount, confirmation) is independently re-derived from the
chain via the existing read-only FiroRPC wrapper (app/services/firo_rpc.py).
FiroGate still never signs or broadcasts anything here.

Transparent: verified for real, using the raw transaction's own outputs
-- this is standard UTXO-chain verification and needs no wallet
ownership of the refund's source.

Spark: cannot be verified the same way. A Spark refund is sent to the
CUSTOMER's address, which was never derived from the merchant's view
key -- `SparkViewKey.identify_coin` (app/services/sparkmobile.py) can
only decrypt coins belonging to the view key that derived them, so it
has no visibility into this transaction at all. There is no other
exposed RPC or cryptographic mechanism in this codebase that discloses
an arbitrary outgoing Spark transaction's recipient/amount without the
recipient's own view key or spend key, neither of which FiroGate has or
should obtain. So Spark verification is honestly limited to chain-level
existence/confirmation of the TXID (not quite nothing, but not proof of
correct destination/amount either) and the result is always surfaced as
manual_review, never auto-completed. If the merchant's Firo Core wallet
version exposes a future disclosure/proof mechanism for this, it isn't
present in this project's current RPC surface (see the audit in
refund_engine.py's module docstring) and is flagged as a known
limitation rather than silently assumed.
"""
import re
from loguru import logger

from app.services.firo_rpc import FiroRPCError
from app.models.refunds import RefundRequest, RefundRequestStatus, RefundDestinationType

_EPS = 1e-6  # transparent amounts come back as float FIRO from the RPC; small tolerance for rounding
_TXID_RE = re.compile(r"^[0-9a-fA-F]{64}$")

# Matches the sanitizer already used by app/services/node_health.py: never
# let a raw RPC/connection error (which can embed the node's host/IP) reach
# a dashboard response or a log line a merchant might paste somewhere.
_URL_RE = re.compile(r"https?://[^\s]+", re.IGNORECASE)
_HOSTPORT_RE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}(?::\d+)?\b")


def _sanitize(msg: str) -> str:
    msg = _URL_RE.sub("[redacted]", msg or "")
    msg = _HOSTPORT_RE.sub("[redacted]", msg)
    return msg


def valid_txid_format(txid: str) -> bool:
    return bool(_TXID_RE.match((txid or "").strip()))


def _extract_vouts(raw_tx: dict) -> list[dict]:
    """Normalizes getrawtransaction(verbose)'s vout list across the two
    address-field shapes Bitcoin-derived nodes use depending on version
    (scriptPubKey.addresses: [...] vs the newer scriptPubKey.address: "...")."""
    out = []
    for vout in raw_tx.get("vout", []) or []:
        spk = vout.get("scriptPubKey", {}) or {}
        addrs = spk.get("addresses")
        if not addrs:
            single = spk.get("address")
            addrs = [single] if single else []
        out.append({"value": float(vout.get("value", 0) or 0), "addresses": addrs, "n": vout.get("n")})
    return out


async def verify_transparent_refund(refund: RefundRequest, txid: str) -> dict:
    """Independently checks that `txid` actually pays `refund`'s
    destination address at least `refund.excess_amount_firo` (minus the
    network's own rounding tolerance), on this node's own chain (so
    automatically the right network -- a testnet txid simply won't
    resolve against a mainnet node and vice versa), and reports
    confirmation depth."""
    from app.services.firo_rpc import get_rpc  # local import so test monkeypatching of firo_rpc.get_rpc takes effect
    rpc = get_rpc()
    try:
        raw = await rpc.get_raw_transaction(txid)
    except FiroRPCError as e:
        return {
            "ok": False, "status": RefundRequestStatus.manual_review,
            "detail": _sanitize(f"Could not look up transaction: {e}"),
            "confirmations": 0, "amount_firo": None,
        }

    confirmations = int(raw.get("confirmations", 0) or 0)
    vouts = _extract_vouts(raw)

    matched_amount = 0.0
    matched = False
    for v in vouts:
        if refund.destination_address in (v.get("addresses") or []):
            matched_amount += v["value"]
            matched = True

    if not matched:
        return {
            "ok": False, "status": RefundRequestStatus.failed,
            "detail": "This transaction does not pay the approved refund address.",
            "confirmations": confirmations, "amount_firo": None,
        }

    if round(matched_amount - refund.excess_amount_firo, 8) < -_EPS:
        return {
            "ok": False, "status": RefundRequestStatus.failed,
            "detail": (
                f"This transaction pays the correct address but only "
                f"{matched_amount:.8f} FIRO, less than the approved "
                f"{refund.excess_amount_firo:.8f} FIRO."
            ),
            "confirmations": confirmations, "amount_firo": matched_amount,
        }

    if confirmations < 1:
        return {
            "ok": True, "status": RefundRequestStatus.broadcast,
            "detail": "Transaction found and pays the correct address/amount; waiting for the first confirmation.",
            "confirmations": confirmations, "amount_firo": matched_amount,
        }

    return {
        "ok": True, "status": RefundRequestStatus.completed,
        "detail": f"Verified: pays {refund.destination_address} {matched_amount:.8f} FIRO, {confirmations} confirmation(s).",
        "confirmations": confirmations, "amount_firo": matched_amount,
    }


async def verify_spark_refund(refund: RefundRequest, txid: str) -> dict:
    """See module docstring: there is no way, with the credentials this
    project holds, to cryptographically confirm a Spark transaction's
    destination/amount when the destination isn't our own view key. We
    only confirm the TXID exists on-chain at all (a sanity check against
    a typo'd or unrelated hash) and otherwise hand this to a human."""
    from app.services.firo_rpc import get_rpc  # local import so test monkeypatching of firo_rpc.get_rpc takes effect
    rpc = get_rpc()
    try:
        raw = await rpc.get_raw_transaction(txid)
    except FiroRPCError as e:
        return {
            "ok": False, "status": RefundRequestStatus.manual_review,
            "detail": _sanitize(f"Could not look up transaction: {e}"),
            "confirmations": 0, "amount_firo": None,
        }
    confirmations = int(raw.get("confirmations", 0) or 0)
    return {
        "ok": False, "status": RefundRequestStatus.manual_review,
        "detail": (
            "Transaction exists on-chain, but FiroGate cannot independently verify "
            "a Spark transaction's destination or amount (it has no view key for the "
            "customer's address). An operator must confirm this refund manually."
        ),
        "confirmations": confirmations, "amount_firo": None,
    }


async def verify_refund_txid(refund: RefundRequest, txid: str) -> dict:
    if not valid_txid_format(txid):
        return {
            "ok": False, "status": RefundRequestStatus.manual_review,
            "detail": "That doesn't look like a valid transaction hash.",
            "confirmations": 0, "amount_firo": None,
        }
    if refund.destination_type == RefundDestinationType.transparent.value or refund.destination_type == RefundDestinationType.transparent:
        result = await verify_transparent_refund(refund, txid)
    else:
        result = await verify_spark_refund(refund, txid)
    logger.info(
        f"[refund_verification] refund {refund.id[:8]} txid={txid[:12]}... -> {result['status'].value}"
    )
    return result
