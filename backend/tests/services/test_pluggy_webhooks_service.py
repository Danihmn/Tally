import datetime
import unittest
from unittest.mock import patch

from integrations.pluggy.config import item_webhook_paths, webhook_token_header
from services.pluggy_webhooks_service import check_item_webhooks
from tests.factories import make_user, make_webhook, page

MODULE = "services.pluggy_webhooks_service"
BASE_URL = "https://api.test"
MASKED = "****"  # What Pluggy returns instead of the header value


def _webhooks(**overrides_by_event):
    """One healthy webhook per item event, as Pluggy lists them."""
    return [
        make_webhook(
            **{
                "event": event,
                "url": BASE_URL + path,
                "headers": {webhook_token_header: MASKED},
                **overrides_by_event.get(event, {}),
            }
        )
        for event, path in item_webhook_paths.items()
    ]


class CheckItemWebhooksTests(unittest.TestCase):
    def setUp(self):
        self.user = make_user(pluggy_webhook_secret_hash="hash")
        self.mocks = {}
        for name in ("authenticate_user", "list_webhooks", "logger"):
            patcher = patch(f"{MODULE}.{name}")
            self.mocks[name] = patcher.start()
            self.addCleanup(patcher.stop)
        self.mocks["authenticate_user"].return_value = "api-key"

    def _run(self, registered, base_url=BASE_URL):
        self.mocks["list_webhooks"].return_value = page(registered)
        check_item_webhooks(self.user, base_url)

    def _warnings(self, registered, base_url=BASE_URL):
        """The messages of the warnings logged, already formatted."""
        self._run(registered, base_url)
        return [
            call.args[0] % call.args[1:]
            for call in self.mocks["logger"].warning.call_args_list
        ]

    def test_logs_in_to_pluggy_as_the_user(self):
        self._run(_webhooks())

        self.mocks["authenticate_user"].assert_called_once_with(self.user)
        self.mocks["list_webhooks"].assert_called_once_with("api-key")

    def test_masked_header_values_are_not_a_problem(self):
        self.assertEqual(self._warnings(_webhooks()), [])

    def test_header_name_is_compared_without_case(self):
        headers = {"headers": {webhook_token_header.lower(): MASKED}}

        registered = _webhooks(**{event: headers for event in item_webhook_paths})

        self.assertEqual(self._warnings(registered), [])

    def test_trailing_slash_in_the_base_url_is_ignored(self):
        self.assertEqual(self._warnings(_webhooks(), base_url=BASE_URL + "/"), [])

    def test_each_missing_webhook_is_reported(self):
        warnings = self._warnings([])

        self.assertEqual(len(warnings), 3)
        self.assertTrue(all("is missing" in warning for warning in warnings))

    def test_webhook_with_another_url_counts_as_missing(self):
        registered = _webhooks(**{"item/created": {"url": "https://old.test/x"}})

        (warning,) = self._warnings(registered)

        self.assertIn("item/created", warning)
        self.assertIn("is missing", warning)

    def test_disabled_webhook_is_reported(self):
        disabled = {"disabled_at": datetime.datetime(2026, 11, 1, tzinfo=datetime.UTC)}

        (warning,) = self._warnings(_webhooks(**{"item/updated": disabled}))

        self.assertIn("item/updated", warning)
        self.assertIn("is disabled", warning)

    def test_webhook_without_the_token_header_is_reported(self):
        registered = _webhooks(**{"item/deleted": {"headers": {}}})

        (warning,) = self._warnings(registered)

        self.assertIn("item/deleted", warning)
        self.assertIn(webhook_token_header, warning)

    def test_user_without_a_secret_is_reported(self):
        self.user = make_user(pluggy_webhook_secret_hash=None)

        (warning,) = self._warnings(_webhooks())

        self.assertIn("has no webhook secret", warning)

    def test_user_without_id_is_rejected(self):
        self.user = make_user(id=None)

        with self.assertRaises(ValueError):
            self._run(_webhooks())

        self.mocks["authenticate_user"].assert_not_called()


if __name__ == "__main__":
    unittest.main()
