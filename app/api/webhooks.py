import secrets

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.rate_limit import rate_limit_moderate
from app.models.models import User
from app.services.webhook import deliver_event_webhook

router = APIRouter(prefix="/api/webhooks", tags=["webhooks"])


class WebhookTestIn(BaseModel):
    webhook_url: str | None = Field(default=None, max_length=2048)


async def _merchant_from_api_key(
    db: AsyncSession = Depends(get_db),
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
) -> User:
    if not x_api_key:
        raise HTTPException(401, "missing X-API-Key")

    from app.api.api_keys import get_merchant_by_api_key_full
    result = await get_merchant_by_api_key_full(x_api_key, db)
    if not result:
        raise HTTPException(401, "invalid API key")

    merchant, _ = result
    if not merchant.is_active:
        raise HTTPException(401, "inactive account")
    return merchant


@router.post("/test", dependencies=[Depends(rate_limit_moderate)])
async def test_webhook(
    body: WebhookTestIn | None = None,
    merchant: User = Depends(_merchant_from_api_key),
):
    """Send one signed webhook.test event to the merchant's registered URL."""
    if not merchant.webhook_url:
        raise HTTPException(400, "No webhook URL configured in FiroGate. Save it in the dashboard first.")
    if body and body.webhook_url and body.webhook_url.strip() != merchant.webhook_url.strip():
        raise HTTPException(400, "Webhook URL does not match the URL saved in FiroGate.")

    return await deliver_event_webhook(
        merchant.webhook_url,
        merchant.webhook_secret_enc,
        "webhook.test",
        {
            "event_id": "evt_" + secrets.token_hex(10),
            "challenge": "ch_" + secrets.token_hex(10),
        },
    )
