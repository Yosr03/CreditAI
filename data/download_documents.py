from pathlib import Path
from urllib.request import Request, urlopen
import hashlib

BASE = Path(__file__).resolve().parent
OUTPUT = BASE / "raw" / "documents"

OUTPUT.mkdir(parents=True, exist_ok=True)

SOURCES = {
    "SRC001_credit_direct.html":
        "https://www.bhbank.tn/le-credit-direct",

    "SRC002_epargne_logement_classique.html":
        "https://www.bhbank.tn/le-credit-depargne-logement-classique",

    "SRC005_demande_credit_habitat.pdf":
        "https://bhnet.bhbank.tn/DEMANDE-CREDIT_HABITAT.pdf"
}

for filename, url in SOURCES.items():

    path = OUTPUT / filename

    if path.exists():
        content = path.read_bytes()
        status = "LOCAL FILE"
    else:
        request = Request(
            url,
            headers={"User-Agent": "Mozilla/5.0"}
        )

        with urlopen(request, timeout=60) as response:
            content = response.read()

        status = "DOWNLOADED"

    if filename.endswith(".pdf"):
        assert content.startswith(b"%PDF"), filename
    else:
        assert b"<html" in content.lower(), filename

    if not path.exists():
        path.write_bytes(content)

    print(f"\n{filename}")
    print(f"Status: {status}")
    print(f"Size: {len(content)} bytes")
    print(f"SHA256: {hashlib.sha256(content).hexdigest()}")

print("\nALL DOCUMENTS AVAILABLE")
