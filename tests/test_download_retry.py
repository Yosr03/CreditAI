import ssl
import unittest

from unittest.mock import patch, MagicMock
from urllib.error import URLError
from http.client import IncompleteRead

from data.download_documents import (
    download_document,
    create_ssl_context
)


class TestDownloadRetry(unittest.TestCase):

    def setUp(self):
        self.context = create_ssl_context()
        self.url = "https://example.com/document"

    def mock_response(self):
        response = MagicMock()
        response.__enter__.return_value = response
        response.geturl.return_value = self.url
        response.read.return_value = b"valid content"
        return response

    @patch("data.download_documents.time.sleep")
    @patch("data.download_documents.urlopen")
    def test_success_first_attempt(self, urlopen, sleep):
        urlopen.return_value = self.mock_response()

        result = download_document(self.url, self.context)

        self.assertEqual(result, b"valid content")
        self.assertEqual(urlopen.call_count, 1)
        sleep.assert_not_called()

    @patch("data.download_documents.time.sleep")
    @patch("data.download_documents.urlopen")
    def test_retry_after_timeout(self, urlopen, sleep):
        urlopen.side_effect = [
            TimeoutError("Temporary timeout"),
            self.mock_response()
        ]

        result = download_document(self.url, self.context)

        self.assertEqual(result, b"valid content")
        self.assertEqual(urlopen.call_count, 2)
        sleep.assert_called_once_with(2)

    @patch("data.download_documents.time.sleep")
    @patch("data.download_documents.urlopen")
    def test_retry_after_incomplete_read(self, urlopen, sleep):
        urlopen.side_effect = [
            IncompleteRead(b"partial", 100),
            self.mock_response()
        ]

        result = download_document(self.url, self.context)

        self.assertEqual(result, b"valid content")
        self.assertEqual(urlopen.call_count, 2)

    @patch("data.download_documents.time.sleep")
    @patch("data.download_documents.urlopen")
    def test_maximum_attempts(self, urlopen, sleep):
        urlopen.side_effect = TimeoutError("Unavailable")

        with self.assertRaises(TimeoutError):
            download_document(self.url, self.context)

        self.assertEqual(urlopen.call_count, 3)
        self.assertEqual(sleep.call_count, 2)

    @patch("data.download_documents.time.sleep")
    @patch("data.download_documents.urlopen")
    def test_ssl_error_not_retried(self, urlopen, sleep):
        urlopen.side_effect = URLError(
            ssl.SSLCertVerificationError("Invalid certificate")
        )

        with self.assertRaises(URLError):
            download_document(self.url, self.context)

        self.assertEqual(urlopen.call_count, 1)
        sleep.assert_not_called()

    @patch("data.download_documents.time.sleep")
    @patch("data.download_documents.urlopen")
    def test_insecure_url_rejected(self, urlopen, sleep):
        response = self.mock_response()
        response.geturl.return_value = "http://example.com"

        urlopen.return_value = response

        with self.assertRaisesRegex(ValueError, "Insecure"):
            download_document(self.url, self.context)

        self.assertEqual(urlopen.call_count, 1)
        sleep.assert_not_called()


if __name__ == "__main__":
    unittest.main()
