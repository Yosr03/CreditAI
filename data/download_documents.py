import hashlib
import json
import ssl
import time
import http.client
from urllib.error import URLError
from pathlib import Path
from urllib.request import Request, build_opener, HTTPSHandler, HTTPRedirectHandler

import truststore


BASE = Path(__file__).resolve().parent
OUTPUT = BASE / "raw" / "documents"
CHECKSUMS = BASE / "source_checksums.json"

SOURCES = {
    "SRC001_credit_direct.html":
        "https://www.bhbank.tn/le-credit-direct",

    "SRC002_epargne_logement_classique.html":
        "https://www.bhbank.tn/le-credit-depargne-logement-classique",

    "SRC005_demande_credit_habitat.pdf":
        "https://bhnet.bhbank.tn/DEMANDE-CREDIT_HABITAT.pdf"
}



class HTTPSOnlyRedirectHandler(HTTPRedirectHandler):

    def redirect_request(
        self, req, fp, code, msg, headers, newurl
    ):
        if not newurl.lower().startswith("https://"):
            raise ValueError("Insecure redirect URL")

        return super().redirect_request(
            req, fp, code, msg, headers, newurl
        )


def urlopen(request, timeout, context):

    if not request.full_url.lower().startswith("https://"):
        raise ValueError("Insecure download URL")

    opener = build_opener(
        HTTPSHandler(context=context),
        HTTPSOnlyRedirectHandler()
    )

    return opener.open(request, timeout=timeout)


def create_ssl_context():
    context = truststore.SSLContext(
        ssl.PROTOCOL_TLS_CLIENT
    )

    context.verify_mode = ssl.CERT_REQUIRED
    context.check_hostname = True

    return context


def validate_document(filename, content, expected_hash):

    if filename.endswith(".pdf"):
        if not content.startswith(b"%PDF"):
            raise ValueError(f"Invalid PDF: {filename}")

    elif b"<html" not in content.lower():
        raise ValueError(f"Invalid HTML: {filename}")

    actual_hash = hashlib.sha256(content).hexdigest()

    if actual_hash != expected_hash.lower():
        raise ValueError(
            f"SHA256 mismatch: {filename}\n"
            f"Expected: {expected_hash}\n"
            f"Actual:   {actual_hash}\n"
            "Document differs from the validated snapshot."
        )

    return actual_hash



def download_document(url, context, attempts=3):

    for attempt in range(1, attempts + 1):

        try:
            request = Request(
                url,
                headers={"User-Agent": "Mozilla/5.0"}
            )

            with urlopen(
                request,
                timeout=120,
                context=context
            ) as response:

                if not response.geturl().startswith("https://"):
                    raise ValueError("Insecure download URL")

                return response.read()

        except (
            TimeoutError,
            ConnectionError,
            URLError,
            http.client.IncompleteRead
        ) as error:

            if isinstance(error, URLError):
                reason = error.reason
                if isinstance(reason, ssl.SSLError):
                    raise

                code = getattr(error, "code", None)
                if code is not None and code not in (
                    408, 429, 500, 502, 503, 504
                ):
                    raise

            if attempt == attempts:
                raise

            delay = 2 ** attempt

            print(
                f"Attempt {attempt}/{attempts} failed: "
                f"{error}. Retrying in {delay}s..."
            )

            time.sleep(delay)


def main():

    OUTPUT.mkdir(parents=True, exist_ok=True)

    expected_hashes = json.loads(
        CHECKSUMS.read_text(encoding="utf-8-sig")
    )

    if set(expected_hashes) != set(SOURCES):
        raise ValueError("Invalid checksum manifest")

    context = create_ssl_context()

    for filename, url in SOURCES.items():

        path = OUTPUT / filename

        if path.exists():
            content = path.read_bytes()
            status = "LOCAL FILE"

        else:
            content = download_document(url, context)

            status = "DOWNLOADED"

        actual_hash = validate_document(
            filename,
            content,
            expected_hashes[filename]
        )

        if not path.exists():
            temporary = path.with_suffix(
                path.suffix + ".part"
            )
            temporary.write_bytes(content)
            temporary.replace(path)

        print(f"\n{filename}")
        print(f"Status: {status}")
        print(f"Size: {len(content)} bytes")
        print(f"SHA256: {actual_hash}")
        print("Integrity: VERIFIED")

    print("\nALL DOCUMENTS AVAILABLE AND VERIFIED")


if __name__ == "__main__":
    main()
