import unittest
from urllib.request import Request

from data.download_documents import (
    HTTPSOnlyRedirectHandler,
    create_ssl_context,
    urlopen
)


class TestHTTPSProtection(unittest.TestCase):

    def test_http_redirect_blocked(self):

        handler = HTTPSOnlyRedirectHandler()

        with self.assertRaisesRegex(ValueError, "Insecure"):
            handler.redirect_request(
                Request("https://example.com"),
                None,
                302,
                "Found",
                {},
                "http://example.com/document"
            )

    def test_initial_http_url_blocked(self):

        with self.assertRaisesRegex(ValueError, "Insecure"):
            urlopen(
                Request("http://example.com"),
                timeout=1,
                context=create_ssl_context()
            )


if __name__ == "__main__":
    unittest.main()
