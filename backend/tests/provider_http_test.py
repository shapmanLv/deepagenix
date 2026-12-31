import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from app.provider_http import ProviderError, allowed_address, provider_request, resolve_public_address


class ProviderTransportTests(unittest.TestCase):
    def test_address_policy(self):
        with patch("app.provider_http.get_settings", return_value=SimpleNamespace(model_allowed_private_cidrs="10.1.2.0/24")):
            self.assertTrue(allowed_address("8.8.8.8"))
            self.assertTrue(allowed_address("10.1.2.3"))
            for address in ("127.0.0.1", "169.254.169.254", "10.2.2.3", "::1", "::ffff:127.0.0.1"):
                self.assertFalse(allowed_address(address), address)

    def test_mixed_dns_answers_are_blocked(self):
        results = [(None, None, None, None, ("8.8.8.8", 80)), (None, None, None, None, ("127.0.0.1", 80))]
        with patch("app.provider_http.socket.getaddrinfo", return_value=results):
            with self.assertRaisesRegex(ProviderError, "address_blocked"):
                resolve_public_address("example.com", 80)

    def test_statuses_and_pinned_address(self):
        for status, expected in ((200, None), (302, "redirect_blocked"), (401, "authentication_failed"), (403, "authentication_failed"), (500, "provider_error")):
            response = Mock(status=status)
            response.read.return_value = b'{"data": []}'
            connection = Mock()
            connection.getresponse.return_value = response
            with patch("app.provider_http.resolve_public_address", return_value="8.8.8.8"), patch("app.provider_http.socket.create_connection") as connect, patch("app.provider_http.http.client.HTTPConnection", return_value=connection):
                if expected:
                    with self.assertRaisesRegex(ProviderError, expected):
                        provider_request("http://example.com/v1", "/models", "secret")
                else:
                    self.assertEqual(provider_request("http://example.com/v1", "/models", "secret"), {"data": []})
                connect.assert_called_once_with(("8.8.8.8", 80), timeout=10)
                connection.close.assert_called_once()

    def test_unreachable_and_response_limit(self):
        with patch("app.provider_http.resolve_public_address", return_value="8.8.8.8"), patch("app.provider_http.socket.create_connection", side_effect=OSError("sensitive network error")):
            with self.assertRaisesRegex(ProviderError, "unreachable"):
                provider_request("http://example.com", "/models", "secret")
        response = Mock(status=200)
        response.read.return_value = b"x" * (2 * 1024 * 1024 + 1)
        connection = Mock()
        connection.getresponse.return_value = response
        with patch("app.provider_http.resolve_public_address", return_value="8.8.8.8"), patch("app.provider_http.socket.create_connection"), patch("app.provider_http.http.client.HTTPConnection", return_value=connection):
            with self.assertRaisesRegex(ProviderError, "invalid_response"):
                provider_request("http://example.com", "/models", None)


if __name__ == "__main__":
    unittest.main()
