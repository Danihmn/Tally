"""
Command run by hand: gives a user a new webhook secret.

    python -m jobs.webhook_secret_generation <user e-mail>

Pluggy does not let the API key manage webhooks, so the secret printed here is typed in the Dashboard.
"""

import sys

from infra.database.session import get_session
from infra.security.webhook_secret import generate_webhook_secret, hash_webhook_secret
from integrations.pluggy.config import item_webhook_paths, webhook_token_header
from services.users_service import get_user_by_email, update_user_webhook_secret_hash
from settings import settings
from utils.ids import require_id


def generate_user_webhook_secret(email: str) -> str:
    """Stores the hash of a new secret for the user and returns the plain secret."""
    with get_session() as session:
        user = get_user_by_email(session, email.strip().lower())
        if user is None:
            raise ValueError(f"No user with the e-mail {email}")

        secret = generate_webhook_secret()
        update_user_webhook_secret_hash(
            session, require_id(user, "User"), hash_webhook_secret(secret)
        )
        session.commit()
    return secret


def main(arguments: list[str]) -> int:
    if len(arguments) != 1:
        print("Usage: python -m jobs.webhook_secret_generation <user e-mail>")
        return 2

    try:
        secret = generate_user_webhook_secret(arguments[0])
    except ValueError as error:
        print(error)
        return 1

    base_url = (settings.public_base_url or "<PUBLIC_BASE_URL>").rstrip("/")
    print("In the Pluggy Dashboard, in this user's application (Webhooks),")
    print("set these webhooks, all of them with this header:\n")
    print(f"  {webhook_token_header}: {secret}\n")
    for event, path in item_webhook_paths.items():
        print(f"  {event} -> {base_url}{path}")
    print("\nThe previous secret stopped working. The new one is not shown again.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
