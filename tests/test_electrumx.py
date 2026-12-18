import hashlib
import json
import unittest
from unittest.mock import patch

from sqlalchemy import select

from app.core.database import AsyncSessionLocal, create_tables
from app.core.xpub import b58check_encode
from app.models.models import SystemConfig
from app.services import chain_backend
from app.services.chain_backend import ElectrumXTransparentProvider
from app.services.electrumx_client import (
    GENESIS_HASHES,
    ElectrumXClient,
    ElectrumXConfig,
    ElectrumXError,
    script_hash_for_address,
)
from app.services.electrumx_config import (
    ELECTRUMX_AUTH_PASSWORD_KEY,
    get_electrumx_config,
    save_electrumx_config,
    validate_electrumx_config,
)


def response(request_id, result):
    return json.dumps({"jsonrpc": "2.0", "id": request_id, "result": result}) + "\n"


class FakeReader:
    def __init__(self, lines):
        self.lines = list(lines)

    async def readline(self):
        if not self.lines:
            raise EOFError("no more responses")
        return self.lines.pop(0)


class FakeWriter:
    def __init__(self):
        self.writes = []
        self.closed = False

    def write(self, data):
        self.writes.append(json.loads(data.decode("utf-8").strip()))

    async def drain(self):
        return None

    def close(self):
        self.closed = True

    async def wait_closed(self):
        return None


class ElectrumXTest(unittest.IsolatedAsyncioTestCase):
    def _cfg(self):
        return ElectrumXConfig(host="electrum.example", port=50002, network="mainnet", use_ssl=True, timeout=2.0)

    def _script_and_address(self):
        pubkey_hash = b"\x22" * 20
        script = bytes.fromhex("76a914") + pubkey_hash + bytes.fromhex("88ac")
        address = b58check_encode(bytes([82]) + pubkey_hash)
        return script, address

    def _factory(self, lines, writer):
        def factory():
            writer.writes.clear()
            return FakeReader(lines), writer
        return factory

    def test_script_hash_matches_electrum_convention(self):
        script, address = self._script_and_address()
        expected = hashlib.sha256(script).digest()[::-1].hex()
        self.assertEqual(script_hash_for_address(address, "mainnet"), expected)

    async def test_connection_verifies_genesis_hash_and_height(self):
        header = "00" * 80
        computed = hashlib.sha256(hashlib.sha256(bytes.fromhex(header)).digest()).digest().hex()
        writer = FakeWriter()
        lines = [
            response(1, ["ElectrumX 1.19.0", "1.4"]),
            response(2, header),
            response(3, {"height": 1234, "hex": header}),
        ]
        client = ElectrumXClient(self._cfg(), self._factory(lines, writer))
        with patch.dict(GENESIS_HASHES, {"mainnet": computed}):
            result = await client.test_connection()
        self.assertTrue(result["ok"])
        self.assertTrue(result["network_ok"])
        self.assertEqual(result["sync_height"], 1234)
        self.assertEqual(result["latest_block_height"], 1234)
        self.assertEqual(result["server_version"], "ElectrumX 1.19.0")
        self.assertEqual(writer.writes[0]["method"], "server.version")
        self.assertEqual(writer.writes[1]["method"], "blockchain.block.header")

    async def test_connection_rejects_network_mismatch(self):
        header = "11" * 80
        writer = FakeWriter()
        lines = [
            response(1, ["ElectrumX 1.19.0", "1.4"]),
            response(2, header),
            response(3, {"height": 10, "hex": header}),
        ]
        client = ElectrumXClient(self._cfg(), self._factory(lines, writer))
        with patch.dict(GENESIS_HASHES, {"mainnet": "ff" * 32}):
            result = await client.test_connection()
        self.assertFalse(result["ok"])
        self.assertFalse(result["network_ok"])
        self.assertIn("genesis", result["message"].lower())

    async def test_history_and_mempool_produce_wallet_credits(self):
        script, address = self._script_and_address()
        txid = "ab" * 32
        tx = {
            "time": 1700000000,
            "vout": [
                {"n": 0, "value": 0.25, "scriptPubKey": {"hex": script.hex()}},
                {"n": 1, "value": 9.0, "scriptPubKey": {"addresses": ["other-address"]}},
            ],
        }
        writer = FakeWriter()
        lines = [
            response(1, ["ElectrumX 1.19.0", "1.4"]),
            response(2, {"height": 100, "hex": "00" * 80}),
            response(3, [{"tx_hash": txid, "height": 80}]),
            response(4, []),
            response(5, tx),
        ]
        client = ElectrumXClient(self._cfg(), self._factory(lines, writer))
        credits = await client.get_credits([address])
        self.assertEqual(len(credits[address]), 1)
        self.assertEqual(credits[address][0]["sats"], 25_000_000)
        self.assertEqual(credits[address][0]["height"], 80)
        self.assertEqual(credits[address][0]["vout"], 0)
        self.assertEqual(credits[address][0]["time"], 1700000000)

    async def test_utxo_tracking_uses_listunspent(self):
        script, address = self._script_and_address()
        txid = "cd" * 32
        writer = FakeWriter()
        lines = [
            response(1, ["ElectrumX 1.19.0", "1.4"]),
            response(2, {"height": 100, "hex": "00" * 80}),
            response(3, [{"tx_hash": txid, "tx_pos": 2, "height": 91, "value": 50000}]),
        ]
        client = ElectrumXClient(self._cfg(), self._factory(lines, writer))
        rows = await client.get_utxos([address])
        self.assertEqual(rows[address][0]["txid"], txid)
        self.assertEqual(rows[address][0]["vout"], 2)
        self.assertEqual(rows[address][0]["sats"], 50000)
        self.assertEqual(rows[address][0]["height"], 91)

    async def test_request_reconnects_once_after_disconnect(self):
        writer = FakeWriter()
        attempts = []

        def factory():
            attempts.append(1)
            if len(attempts) == 1:
                raise ConnectionError("down")
            writer.writes.clear()
            return FakeReader([
                response(1, ["ElectrumX 1.19.0", "1.4"]),
                response(2, {"height": 7, "hex": "00" * 80}),
            ]), writer

        client = ElectrumXClient(self._cfg(), factory)
        height = await client.get_tip_height()
        self.assertEqual(height, 7)
        self.assertEqual(len(attempts), 2)

    async def test_provider_falls_back_to_rpc_on_electrumx_failure(self):
        class FailingClient:
            async def get_credits(self, addresses):
                raise ElectrumXError("server offline")

            async def close(self):
                return None

        class FakeCore:
            async def get_credits_index(self, addresses):
                return {"addr": [{"txid": "aa", "sats": 1}]}

        cfg = validate_electrumx_config({"host": "electrum.example", "port": 50002, "network": "mainnet"})
        provider = ElectrumXTransparentProvider(cfg)
        provider._client = lambda: FailingClient()
        provider.fallback = FakeCore()
        credits = await provider.get_credits_index(["addr"])
        self.assertEqual(credits["addr"][0]["sats"], 1)
        self.assertEqual(provider.last_error, "server offline")

    def test_config_validation(self):
        cfg = validate_electrumx_config({"host": "electrum.example", "port": "50002", "timeout": "15", "network": "testnet"})
        self.assertEqual(cfg["port"], 50002)
        self.assertEqual(cfg["timeout"], 15.0)
        self.assertEqual(cfg["network"], "testnet")
        with self.assertRaises(ValueError):
            validate_electrumx_config({"host": "electrum.example", "port": 0})
        with self.assertRaises(ValueError):
            validate_electrumx_config({"host": "electrum.example", "network": "regtest"})

    async def test_credentials_are_encrypted_at_rest(self):
        await create_tables()
        async with AsyncSessionLocal() as db:
            await save_electrumx_config(db, {
                "host": "electrum.example",
                "port": 50002,
                "network": "mainnet",
                "auth_user": "operator",
                "auth_password": "secret-password",
            })
            row = (await db.execute(
                select(SystemConfig).where(SystemConfig.key == ELECTRUMX_AUTH_PASSWORD_KEY)
            )).scalar_one()
            self.assertNotEqual(row.value, "secret-password")
            loaded = await get_electrumx_config(db)
            self.assertEqual(loaded["auth_password"], "secret-password")


if __name__ == "__main__":
    unittest.main()
