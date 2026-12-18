from typing import Any

from loguru import logger
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.electrumx_client import ElectrumXClient, ElectrumXConfig
from app.services.electrumx_config import get_electrumx_config
from app.services.firo_rpc import get_rpc


class CoreTransparentProvider:
    name = "rpc"

    def __init__(self):
        self.last_error = None

    async def get_tip_height(self) -> int | None:
        return await get_rpc().get_block_count()

    async def get_credits_index(self, addresses: list[str]) -> dict[str, list[dict]]:
        rpc = get_rpc()
        out: dict[str, list[dict]] = {address: [] for address in addresses}
        deltas = await rpc.call("getaddressdeltas", {"addresses": addresses})
        for delta in deltas or []:
            if int(delta.get("satoshis", 0)) > 0 and delta.get("address") in out:
                out[delta["address"]].append({
                    "txid": delta["txid"],
                    "vout": int(delta.get("index", 0)),
                    "sats": int(delta["satoshis"]),
                    "height": delta.get("height"),
                    "time": None,
                })
        mempool = await rpc.call("getaddressmempool", {"addresses": addresses})
        for delta in mempool or []:
            if int(delta.get("satoshis", 0)) > 0 and delta.get("address") in out:
                out[delta["address"]].append({
                    "txid": delta["txid"],
                    "vout": int(delta.get("index", 0)),
                    "sats": int(delta["satoshis"]),
                    "height": None,
                    "time": delta.get("timestamp"),
                })
        return out

    async def get_credits_wallet(self, addresses: list[str], tip: int | None) -> dict[str, list[dict]]:
        rows = await get_rpc().call("listunspent", 0, 9999999, addresses, True)
        out: dict[str, list[dict]] = {address: [] for address in addresses}
        for row in rows or []:
            address = row.get("address")
            if address not in out:
                continue
            confirmations = int(row.get("confirmations", 0))
            height = (tip - confirmations + 1) if (tip is not None and confirmations > 0) else None
            out[address].append({
                "txid": row["txid"],
                "vout": int(row.get("vout", 0)),
                "sats": int(round(float(row.get("amount", 0)) * 1e8)),
                "height": height,
                "time": None,
            })
        return out

    async def get_utxos(self, addresses: list[str]) -> dict[str, list[dict]]:
        tip = await self.get_tip_height()
        return await self.get_credits_wallet(addresses, tip)

    async def verify_utxo(
        self,
        txid: str,
        vout: int,
        address: str,
        amount: float,
        tolerance: float = 0.0,
    ) -> tuple[bool, int, float]:
        return await get_rpc().verify_utxo(txid, vout, address, amount, tolerance)

    async def transaction_info(self, txid: str) -> dict:
        tx = await get_rpc().get_transaction(txid)
        height = None
        blockhash = tx.get("blockhash")
        if blockhash:
            try:
                height = int((await get_rpc().get_block_header(blockhash)).get("height"))
            except Exception:
                height = None
        return {"height": height, "time": tx.get("blocktime") or tx.get("time")}

    async def watch_address(self, address: str) -> None:
        return None

    async def close(self) -> None:
        return None


class ElectrumXTransparentProvider:
    name = "electrumx"

    def __init__(self, cfg: dict[str, Any]):
        self.cfg = cfg
        self.fallback = CoreTransparentProvider()
        self.last_error = None

    def _client(self) -> ElectrumXClient:
        return ElectrumXClient(ElectrumXConfig(
            host=self.cfg.get("host") or "",
            port=int(self.cfg.get("port") or 50002),
            network=self.cfg.get("network") or "mainnet",
            use_ssl=bool(self.cfg.get("use_ssl")),
            timeout=float(self.cfg.get("timeout") or 10.0),
            auth_user=self.cfg.get("auth_user") or "",
            auth_password=self.cfg.get("auth_password") or "",
        ))

    async def _call(self, method: str, *args: Any) -> Any:
        client = self._client()
        fallback_method = {"get_credits": "get_credits_index"}.get(method, method)
        try:
            return await getattr(client, method)(*args)
        except Exception as exc:
            self.last_error = str(exc)[:160]
            logger.warning(f"[electrumx] {method} failed, falling back to RPC: {exc}")
            return await getattr(self.fallback, fallback_method)(*args)
        finally:
            await client.close()

    async def get_tip_height(self) -> int | None:
        return await self._call("get_tip_height")

    async def get_credits_index(self, addresses: list[str]) -> dict[str, list[dict]]:
        return await self._call("get_credits", addresses)

    async def get_credits_wallet(self, addresses: list[str], tip: int | None) -> dict[str, list[dict]]:
        return await self._call("get_utxos", addresses)

    async def get_utxos(self, addresses: list[str]) -> dict[str, list[dict]]:
        return await self._call("get_utxos", addresses)

    async def verify_utxo(
        self,
        txid: str,
        vout: int,
        address: str,
        amount: float,
        tolerance: float = 0.0,
    ) -> tuple[bool, int, float]:
        return await self._call("verify_utxo", txid, vout, address, amount, tolerance)

    async def transaction_info(self, txid: str) -> dict:
        return await self._call("transaction_info", txid)

    async def watch_address(self, address: str) -> None:
        return None

    async def close(self) -> None:
        return None


async def get_transparent_provider(db: AsyncSession) -> CoreTransparentProvider | ElectrumXTransparentProvider:
    cfg = await get_electrumx_config(db)
    if cfg.get("enabled") and cfg.get("host"):
        return ElectrumXTransparentProvider(cfg)
    return CoreTransparentProvider()
