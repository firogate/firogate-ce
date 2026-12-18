import asyncio
import hashlib
import json
import ssl
from dataclasses import dataclass
from typing import Any, Callable

from loguru import logger

from app.core.xpub import ADDR_VERSION, XpubError, b58check_decode

PROTOCOL_VERSION = "1.4"
CLIENT_NAME = "FiroGateCE"
GENESIS_HASHES = {
    "mainnet": "4381deb85b1b2c9843c222944b616d997516dcbd6a964e1eaf0def0830695233",
    "testnet": "aa22adcc12becaf436027ffe62a8fb21b234c58c23865291e5dc52cf53f64fca",
}


class ElectrumXError(Exception):
    pass


@dataclass(frozen=True)
class ElectrumXConfig:
    host: str
    port: int
    network: str = "mainnet"
    use_ssl: bool = True
    timeout: float = 10.0
    auth_user: str = ""
    auth_password: str = ""


def script_hash_for_address(address: str, network: str) -> str:
    try:
        raw = b58check_decode(address)
    except XpubError as exc:
        raise ElectrumXError(f"Invalid Firo address: {exc}") from exc
    if len(raw) != 21:
        raise ElectrumXError("Only P2PKH transparent addresses are supported")
    if raw[0] != ADDR_VERSION.get(network):
        raise ElectrumXError("Address belongs to a different Firo network")
    script = bytes.fromhex("76a914") + raw[1:21] + bytes.fromhex("88ac")
    return hashlib.sha256(script).digest()[::-1].hex()


def _script_hex_for_address(address: str) -> str:
    raw = b58check_decode(address)
    return (bytes.fromhex("76a914") + raw[1:21] + bytes.fromhex("88ac")).hex()


def _parse_version_result(result: Any) -> tuple[str, str]:
    if isinstance(result, (list, tuple)) and len(result) >= 2:
        return str(result[0]), str(result[1])
    if isinstance(result, dict):
        return str(result.get("server_version") or result.get("version") or ""), str(result.get("protocol_version") or PROTOCOL_VERSION)
    return str(result or ""), PROTOCOL_VERSION


def _outputs_for_address(tx: Any, address: str) -> list[dict]:
    if not isinstance(tx, dict):
        return []
    try:
        expected_script = _script_hex_for_address(address)
    except Exception:
        expected_script = ""
    found = []
    for index, vout in enumerate(tx.get("vout") or []):
        spk = vout.get("scriptPubKey") or {}
        addresses = spk.get("addresses") or []
        matches = (
            address in addresses
            or spk.get("address") == address
            or bool(expected_script and str(spk.get("hex") or "").lower() == expected_script)
        )
        if not matches:
            continue
        raw_value = vout.get("value", vout.get("valueIn", vout.get("nValue", 0)))
        try:
            sats = int(round(float(raw_value) * 1e8))
        except (TypeError, ValueError):
            sats = 0
        if sats <= 0:
            continue
        try:
            vout_index = int(vout.get("n", index))
        except (TypeError, ValueError):
            vout_index = index
        found.append({"vout": vout_index, "sats": sats})
    return found


class ElectrumXClient:
    def __init__(
        self,
        cfg: ElectrumXConfig,
        stream_factory: Callable[[], Any] | None = None,
    ):
        self.cfg = cfg
        self._id = 0
        self._reader = None
        self._writer = None
        self._stream_factory = stream_factory or self._open_stream
        self.server_version = ""
        self.protocol_version = ""

    async def _open_stream(self):
        context = ssl.create_default_context() if self.cfg.use_ssl else None
        hostname = self.cfg.host if self.cfg.use_ssl else None
        return await asyncio.wait_for(
            asyncio.open_connection(
                self.cfg.host,
                self.cfg.port,
                ssl=context,
                server_hostname=hostname,
            ),
            timeout=self.cfg.timeout,
        )

    async def connect(self) -> None:
        if self._writer is not None:
            return
        stream = self._stream_factory()
        if asyncio.iscoroutine(stream):
            stream = await stream
        self._reader, self._writer = stream
        result = await self.call("server.version", CLIENT_NAME, PROTOCOL_VERSION)
        self.server_version, self.protocol_version = _parse_version_result(result)

    async def call(self, method: str, *params: Any) -> Any:
        if self._writer is None or self._reader is None:
            raise ElectrumXError("ElectrumX connection is not open")
        self._id += 1
        request_id = self._id
        payload = json.dumps({
            "jsonrpc": "2.0",
            "id": request_id,
            "method": method,
            "params": list(params),
        }) + "\n"
        self._writer.write(payload.encode("utf-8"))
        await self._writer.drain()
        while True:
            line = await asyncio.wait_for(self._reader.readline(), timeout=self.cfg.timeout)
            if not line:
                raise ConnectionResetError("ElectrumX closed the connection")
            try:
                data = json.loads(line)
            except (ValueError, TypeError) as exc:
                raise ElectrumXError(f"Invalid ElectrumX response: {exc}") from exc
            if data.get("id") != request_id:
                continue
            error = data.get("error")
            if error:
                if isinstance(error, dict):
                    raise ElectrumXError(f"ElectrumX {method}: {error.get('message') or error}")
                raise ElectrumXError(f"ElectrumX {method}: {error}")
            return data.get("result")

    async def close(self) -> None:
        writer = self._writer
        self._writer = None
        self._reader = None
        if writer is None:
            return
        try:
            writer.close()
            await writer.wait_closed()
        except Exception as exc:
            logger.debug(f"[electrumx] close: {exc}")

    async def request(self, method: str, *params: Any) -> Any:
        last_error = None
        for attempt in range(2):
            try:
                if self._writer is None:
                    await self.connect()
                return await self.call(method, *params)
            except Exception as exc:
                last_error = exc
                await self.close()
                if attempt:
                    break
                logger.debug(f"[electrumx] reconnecting after: {exc}")
        raise ElectrumXError(f"ElectrumX {method} failed: {last_error}")

    async def test_connection(self) -> dict:
        try:
            await self.connect()
            header_zero = await self.call("blockchain.block.header", 0)
            raw = bytes.fromhex(header_zero)
            genesis = hashlib.sha256(hashlib.sha256(raw).digest()).digest().hex()
            expected = GENESIS_HASHES.get(self.cfg.network, "")
            header = await self.call("blockchain.headers.subscribe")
            height = int(header.get("height", 0)) if isinstance(header, dict) else 0
            network_ok = bool(expected) and genesis == expected
            return {
                "ok": network_ok,
                "network_ok": network_ok,
                "server_version": self.server_version,
                "protocol_version": self.protocol_version,
                "network": self.cfg.network,
                "server_network": self.cfg.network if network_ok else "unknown",
                "genesis_hash": genesis,
                "expected_genesis_hash": expected,
                "sync_height": height,
                "latest_block_height": height,
                "auth_supported": False,
                "message": "Connected" if network_ok else "Server genesis block does not match selected Firo network",
            }
        except Exception as exc:
            return {
                "ok": False,
                "network_ok": False,
                "server_version": self.server_version,
                "protocol_version": self.protocol_version,
                "network": self.cfg.network,
                "server_network": "unknown",
                "genesis_hash": "",
                "expected_genesis_hash": GENESIS_HASHES.get(self.cfg.network, ""),
                "sync_height": None,
                "latest_block_height": None,
                "auth_supported": False,
                "message": str(exc),
            }
        finally:
            await self.close()

    async def get_tip_height(self) -> int:
        header = await self.request("blockchain.headers.subscribe")
        return int(header.get("height", 0)) if isinstance(header, dict) else 0

    async def get_balance(self, address: str) -> dict:
        return await self.request("blockchain.scripthash.get_balance", script_hash_for_address(address, self.cfg.network))

    async def get_utxos(self, addresses: list[str]) -> dict[str, list[dict]]:
        tip = await self.get_tip_height()
        out: dict[str, list[dict]] = {address: [] for address in addresses}
        for address in addresses:
            rows = await self.request("blockchain.scripthash.listunspent", script_hash_for_address(address, self.cfg.network))
            for row in rows or []:
                try:
                    sats = int(row.get("value", 0))
                except (TypeError, ValueError):
                    continue
                if sats <= 0:
                    continue
                try:
                    height = int(row.get("height", 0) or 0)
                except (TypeError, ValueError):
                    height = 0
                out[address].append({
                    "txid": row.get("tx_hash") or row.get("txid"),
                    "vout": int(row.get("tx_pos", row.get("vout", 0)) or 0),
                    "sats": sats,
                    "height": height if height > 0 else None,
                    "time": None,
                    "tip": tip,
                })
        return out

    async def get_credits(self, addresses: list[str]) -> dict[str, list[dict]]:
        tip = await self.get_tip_height()
        out: dict[str, list[dict]] = {address: [] for address in addresses}
        tx_cache: dict[str, Any] = {}
        for address in addresses:
            scripthash = script_hash_for_address(address, self.cfg.network)
            confirmed = await self.request("blockchain.scripthash.get_history", scripthash)
            mempool = await self.request("blockchain.scripthash.get_mempool", scripthash)
            seen = set()
            for entry in list(confirmed or []) + list(mempool or []):
                txid = entry.get("tx_hash") or entry.get("txid")
                if not txid or txid in seen:
                    continue
                seen.add(txid)
                try:
                    height = int(entry.get("height", 0) or 0)
                except (TypeError, ValueError):
                    height = 0
                height = height if height > 0 else None
                if txid not in tx_cache:
                    tx_cache[txid] = await self.request("blockchain.transaction.get", txid, True)
                tx = tx_cache[txid]
                if not isinstance(tx, dict):
                    continue
                tx_time = tx.get("time") or tx.get("blocktime")
                for output in _outputs_for_address(tx, address):
                    out[address].append({
                        "txid": txid,
                        "vout": output["vout"],
                        "sats": output["sats"],
                        "height": height,
                        "time": tx_time,
                        "tip": tip,
                    })
        return out

    async def verify_utxo(
        self,
        txid: str,
        vout: int,
        address: str,
        amount: float,
        tolerance: float = 0.0,
    ) -> tuple[bool, int, float]:
        rows = (await self.get_utxos([address])).get(address, [])
        matching = [row for row in rows if row.get("txid") == txid and int(row.get("vout", -1)) == int(vout)]
        if matching:
            received = round(sum(row["sats"] for row in matching) / 1e8, 8)
            heights = [row["height"] for row in matching if row.get("height")]
            tip = matching[0].get("tip")
            confirmations = max(0, int(tip) - max(heights) + 1) if heights and tip else 0
            valid = received > 0 and round(received - amount, 8) <= tolerance
            return valid, confirmations, received

        tx = await self.request("blockchain.transaction.get", txid, True)
        outputs = [o for o in _outputs_for_address(tx, address) if int(o.get("vout", -1)) == int(vout)]
        if not outputs:
            return False, 0, 0.0
        received = round(sum(o["sats"] for o in outputs) / 1e8, 8)
        info = await self.transaction_info(txid)
        height = info.get("height")
        try:
            tip = await self.get_tip_height()
        except Exception:
            tip = None
        confirmations = max(0, int(tip) - int(height) + 1) if height and tip else 0
        valid = received > 0 and round(received - amount, 8) <= tolerance
        return valid, confirmations, received

    async def transaction_info(self, txid: str) -> dict:
        tx = await self.request("blockchain.transaction.get", txid, True)
        if not isinstance(tx, dict):
            return {"height": None, "time": None}
        height = None
        blockhash = tx.get("blockhash")
        if blockhash:
            try:
                height = int(await self.request("blockchain.block.height", blockhash))
            except Exception:
                height = None
        if height is None and tx.get("blockheight") is not None:
            try:
                height = int(tx["blockheight"])
            except (TypeError, ValueError):
                height = None
        return {"height": height, "time": tx.get("time") or tx.get("blocktime")}

