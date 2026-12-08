import httpx

from integrations.pluggy.config import base_url
from integrations.pluggy.http_clients._http import (
    api_key_headers,
    raise_for_pluggy_error,
)
from integrations.pluggy.schemas.base_response_schema import (
    BaseResponseV1Schema,
)
from integrations.pluggy.schemas.webhook.webhook_response_schema import (
    WebhookResponseSchema,
)


def list_webhooks(api_key: str) -> BaseResponseV1Schema[WebhookResponseSchema]:
    """
    Lists all the webhooks associated with the application. The header values come masked

    Parameters:
            api_key: The authorization API Key
    """
    response = httpx.get(
        f"{base_url}/webhooks",
        headers=api_key_headers(api_key),
    )
    raise_for_pluggy_error(response)

    return BaseResponseV1Schema[WebhookResponseSchema].model_validate(response.json())
