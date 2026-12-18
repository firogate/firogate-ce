import re
from typing import Any

from loguru import logger
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.security import decrypt_field, encrypt_field
from app.core.system_settings import (
    ELECTRUMX_AUTH_PASSWORD_KEY,
    ELECTRUMX_AUTH_USER_KEY,
    ELECTRUMX_ENABLED_KEY,
    ELECTRUMX_HOST_KEY,
    ELECTRUMX_NETWORK_KEY,
    ELECTRUMX_PORT_KEY,
    ELECTRUMX_SSL_KEY,
    ELECTRUMX_TIMEOUT_KEY,
    get_setting,
    set_setting,
)

_HOST_RE = re.compile(r"^[A-Za-z0-9._:\-\[\]]{1,253}$")


def _bool(value: Any, default: bool = False) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in ("1", "true", "yes", "on")


def validate_electrumx_config(values: dict[str, Any]) -> dict[str, Any]:
    settings = get_settings()
    default_network = "testnet" if settings.is_testnet else "mainnet"
    host = str(values.get("host") or "").strip()
    if host and not _HOST_RE.match(host):
        raise ValueError("Host contains unsupported characters")
    raw_port = values.get("port")
    try:
        port = int(50002 if raw_port is None else raw_port)
    except (TypeError, ValueError) as exc:
        raise ValueError("Port must be a number") from exc
    if not 1 <= port <= 65535:
        raise ValueError("Port must be between 1 and 65535")
    raw_timeout = values.get("timeout")
    try:
        timeout = float(10.0 if raw_timeout is None else raw_timeout)
    except (TypeError, ValueError) as exc:
        raise ValueError("Timeout must be a number") from exc
    if not 1 <= timeout <= 60:
        raise ValueError("Timeout must be between 1 and 60 seconds")
    network = str(values.get("network") or default_network).strip().lower()
    if network not in ("mainnet", "testnet"):
        raise ValueError("Network must be mainnet or testnet")
    user = str(values.get("auth_user") or "").strip()
    password = str(values.get("auth_password") or "")
    if len(user) > 128 or len(password) > 256:
        raise ValueError("Credential is too long")
    return {
        "enabled": _bool(values.get("enabled")),
        "host": host,
        "port": port,
        "use_ssl": _bool(values.get("use_ssl"), True),
        "network": network,
        "timeout": timeout,
        "auth_user": user,
        "auth_password": password,
    }


async def get_electrumx_config(db: AsyncSession) -> dict[str, Any]:
    values = {
        "enabled": await get_setting(db, ELECTRUMX_ENABLED_KEY, "0"),
        "host": await get_setting(db, ELECTRUMX_HOST_KEY, ""),
        "port": await get_setting(db, ELECTRUMX_PORT_KEY, "50002"),
        "use_ssl": await get_setting(db, ELECTRUMX_SSL_KEY, "1"),
        "network": await get_setting(db, ELECTRUMX_NETWORK_KEY, ""),
        "timeout": await get_setting(db, ELECTRUMX_TIMEOUT_KEY, "10"),
        "auth_user": "",
        "auth_password": "",
    }
    encrypted_user = await get_setting(db, ELECTRUMX_AUTH_USER_KEY, "")
    encrypted_password = await get_setting(db, ELECTRUMX_AUTH_PASSWORD_KEY, "")
    if encrypted_user:
        try:
            values["auth_user"] = decrypt_field(encrypted_user)
        except Exception as exc:
            logger.warning(f"[electrumx] could not decrypt saved username: {exc}")
    if encrypted_password:
        try:
            values["auth_password"] = decrypt_field(encrypted_password)
        except Exception as exc:
            logger.warning(f"[electrumx] could not decrypt saved password: {exc}")
    return validate_electrumx_config(values)


async def save_electrumx_config(db: AsyncSession, values: dict[str, Any]) -> dict[str, Any]:
    cfg = validate_electrumx_config(values)
    await set_setting(db, ELECTRUMX_ENABLED_KEY, "1" if cfg["enabled"] else "0")
    await set_setting(db, ELECTRUMX_HOST_KEY, cfg["host"])
    await set_setting(db, ELECTRUMX_PORT_KEY, str(cfg["port"]))
    await set_setting(db, ELECTRUMX_SSL_KEY, "1" if cfg["use_ssl"] else "0")
    await set_setting(db, ELECTRUMX_NETWORK_KEY, cfg["network"])
    await set_setting(db, ELECTRUMX_TIMEOUT_KEY, str(cfg["timeout"]))
    await set_setting(db, ELECTRUMX_AUTH_USER_KEY, encrypt_field(cfg["auth_user"]) if cfg["auth_user"] else "")
    await set_setting(db, ELECTRUMX_AUTH_PASSWORD_KEY, encrypt_field(cfg["auth_password"]) if cfg["auth_password"] else "")
    return cfg


def public_electrumx_config(cfg: dict[str, Any]) -> dict[str, Any]:
    return {
        "enabled": bool(cfg.get("enabled")),
        "host": cfg.get("host") or "",
        "port": int(cfg.get("port") or 50002),
        "use_ssl": bool(cfg.get("use_ssl")),
        "network": cfg.get("network") or "mainnet",
        "timeout": float(cfg.get("timeout") or 10.0),
        "auth_user": cfg.get("auth_user") or "",
        "auth_configured": bool(cfg.get("auth_user") or cfg.get("auth_password")),
        "auth_supported": False,
    }
