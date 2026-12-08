import logging

from domain.entities import User
from integrations.pluggy.config import item_webhook_paths, webhook_token_header
from integrations.pluggy.http_clients.webhook.webhook_client import list_webhooks
from integrations.pluggy.schemas.webhook.webhook_response_schema import (
    WebhookResponseSchema,
)
from services.pluggy_auth_service import authenticate_user
from utils.ids import require_id

logger = logging.getLogger(__name__)


def _problem(webhook: WebhookResponseSchema | None) -> str | None:
    if webhook is None:
        return "is missing"
    if webhook.disabled_at is not None:
        return "is disabled"
    if webhook_token_header.lower() not in (name.lower() for name in webhook.headers):
        return f"has no {webhook_token_header} header"
    return None


def check_item_webhooks(user: User, public_base_url: str) -> None:
    """
    Logs a warning for each problem in the item webhooks ('item/created', 'item/updated' and
    'item/deleted') of the user's Pluggy application.

    It only reads: Pluggy does not let the API key create or change webhooks, so the fix is done by
    hand in the Dashboard. Pluggy also masks the header values, so the secret itself cannot be
    compared with the stored hash (a wrong one shows up as a 401 on the deliveries).
    """
    user_id = require_id(user, "User")

    if user.pluggy_webhook_secret_hash is None:
        logger.warning(
            "User %s has no webhook secret: every delivery will get a 401. "
            "Run 'python -m jobs.webhook_secret_generation <e-mail>'",
            user_id,
        )

    base_url = public_base_url.rstrip("/")
    registered = list_webhooks(authenticate_user(user)).results

    for event, path in item_webhook_paths.items():
        url = base_url + path
        webhook = next(
            (w for w in registered if w.event == event and w.url == url), None
        )
        problem = _problem(webhook)
        if problem is not None:
            logger.warning(
                "The %s webhook of user %s %s. Fix it in the Pluggy Dashboard: %s",
                event,
                user_id,
                problem,
                url,
            )
