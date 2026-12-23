import hashlib
import ssl
import unittest

from data.download_documents import (
    create_ssl_context,
    validate_document
)


class TestDocumentSecurity(unittest.TestCase):

    def test_certificate_verification(self):
        context = create_ssl_context()
        self.assertEqual(
            context.verify_mode,
            ssl.CERT_REQUIRED
        )

    def test_hostname_verification(self):
        context = create_ssl_context()
        self.assertTrue(context.check_hostname)

    def test_valid_html(self):
        content = b"<html>CreditAI</html>"
        digest = hashlib.sha256(content).hexdigest()

        self.assertEqual(
            validate_document("test.html", content, digest),
            digest
        )

    def test_valid_pdf(self):
        content = b"%PDF-1.7 test document"
        digest = hashlib.sha256(content).hexdigest()

        self.assertEqual(
            validate_document("test.pdf", content, digest),
            digest
        )

    def test_modified_document(self):
        original = b"<html>Original</html>"
        modified = b"<html>Modified</html>"
        digest = hashlib.sha256(original).hexdigest()

        with self.assertRaisesRegex(ValueError, "SHA256 mismatch"):
            validate_document("test.html", modified, digest)

    def test_invalid_html(self):
        content = b"Invalid document"
        digest = hashlib.sha256(content).hexdigest()

        with self.assertRaisesRegex(ValueError, "Invalid HTML"):
            validate_document("test.html", content, digest)

    def test_invalid_pdf(self):
        content = b"Invalid PDF"
        digest = hashlib.sha256(content).hexdigest()

        with self.assertRaisesRegex(ValueError, "Invalid PDF"):
            validate_document("test.pdf", content, digest)

    def test_uppercase_checksum(self):
        content = b"<html>CreditAI</html>"
        digest = hashlib.sha256(content).hexdigest()

        self.assertEqual(
            validate_document(
                "test.html",
                content,
                digest.upper()
            ),
            digest
        )


if __name__ == "__main__":
    unittest.main()
