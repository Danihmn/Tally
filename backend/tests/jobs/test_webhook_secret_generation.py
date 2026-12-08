import contextlib
import io
import unittest
from unittest.mock import MagicMock, patch

from infra.security.webhook_secret import hash_webhook_secret
from integrations.pluggy.config import item_webhook_paths, webhook_token_header
from jobs.webhook_secret_generation import generate_user_webhook_secret, main
from tests.factories import fake_get_session, make_user

MODULE = "jobs.webhook_secret_generation"
SECRET = "new-secret"


class _PatchedTestCase(unittest.TestCase):
    def setUp(self):
        self.session = MagicMock()
        self.user = make_user()
        self.mocks = {}
        for name in (
            "get_user_by_email",
            "update_user_webhook_secret_hash",
            "generate_webhook_secret",
            "settings",
        ):
            patcher = patch(f"{MODULE}.{name}")
            self.mocks[name] = patcher.start()
            self.addCleanup(patcher.stop)
        patcher = patch(f"{MODULE}.get_session", fake_get_session(self.session))
        patcher.start()
        self.addCleanup(patcher.stop)
        self.mocks["get_user_by_email"].return_value = self.user
        self.mocks["generate_webhook_secret"].return_value = SECRET
        self.mocks["settings"].public_base_url = "https://api.test/"


class GenerateUserWebhookSecretTests(_PatchedTestCase):
    def test_stores_only_the_hash_and_returns_the_secret(self):
        secret = generate_user_webhook_secret("a@test.com")

        self.assertEqual(secret, SECRET)
        self.mocks["update_user_webhook_secret_hash"].assert_called_once_with(
            self.session, self.user.id, hash_webhook_secret(SECRET)
        )
        self.session.commit.assert_called_once_with()

    def test_email_is_normalized(self):
        generate_user_webhook_secret(" A@Test.com ")

        self.mocks["get_user_by_email"].assert_called_once_with(
            self.session, "a@test.com"
        )

    def test_unknown_email_changes_nothing(self):
        self.mocks["get_user_by_email"].return_value = None

        with self.assertRaises(ValueError):
            generate_user_webhook_secret("nobody@test.com")

        self.mocks["update_user_webhook_secret_hash"].assert_not_called()
        self.session.commit.assert_not_called()


class MainTests(_PatchedTestCase):
    def _run(self, arguments):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = main(arguments)
        return code, output.getvalue()

    def test_prints_what_to_type_in_the_dashboard(self):
        code, output = self._run(["a@test.com"])

        self.assertEqual(code, 0)
        self.assertIn(f"{webhook_token_header}: {SECRET}", output)
        for event, path in item_webhook_paths.items():
            self.assertIn(f"{event} -> https://api.test{path}", output)

    def test_without_an_email_shows_the_usage(self):
        code, output = self._run([])

        self.assertEqual(code, 2)
        self.assertIn("Usage", output)
        self.mocks["update_user_webhook_secret_hash"].assert_not_called()

    def test_unknown_email_fails_without_printing_a_secret(self):
        self.mocks["get_user_by_email"].return_value = None

        code, output = self._run(["nobody@test.com"])

        self.assertEqual(code, 1)
        self.assertNotIn(SECRET, output)


if __name__ == "__main__":
    unittest.main()
