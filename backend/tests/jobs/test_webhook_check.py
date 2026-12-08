import unittest
from unittest.mock import MagicMock, call, patch

from jobs.webhook_check import check_webhooks
from tests.factories import fake_get_session, make_user

MODULE = "jobs.webhook_check"
BASE_URL = "https://api.test"


class CheckWebhooksTests(unittest.TestCase):
    def setUp(self):
        self.users = [make_user(), make_user()]
        self.mocks = {}
        for name in ("iter_all_users", "check_item_webhooks", "settings", "logger"):
            patcher = patch(f"{MODULE}.{name}")
            self.mocks[name] = patcher.start()
            self.addCleanup(patcher.stop)
        patcher = patch(f"{MODULE}.get_session", fake_get_session(MagicMock()))
        patcher.start()
        self.addCleanup(patcher.stop)
        self.mocks["iter_all_users"].return_value = self.users
        self.mocks["settings"].public_base_url = BASE_URL

    def test_checks_every_user(self):
        check_webhooks()

        self.assertEqual(
            self.mocks["check_item_webhooks"].call_args_list,
            [call(user, BASE_URL) for user in self.users],
        )

    def test_without_a_public_base_url_nothing_is_checked(self):
        self.mocks["settings"].public_base_url = None

        check_webhooks()

        self.mocks["logger"].warning.assert_called_once()
        self.mocks["check_item_webhooks"].assert_not_called()

    def test_one_user_failing_does_not_stop_the_others(self):
        self.mocks["check_item_webhooks"].side_effect = [ValueError("boom"), None]

        check_webhooks()

        self.mocks["logger"].exception.assert_called_once()
        self.assertEqual(self.mocks["check_item_webhooks"].call_count, 2)


if __name__ == "__main__":
    unittest.main()
