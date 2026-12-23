from pathlib import Path
from bs4 import BeautifulSoup
import pymupdf

RAW_DIR = Path(__file__).resolve().parent / "raw" / "documents"


def inspect_html(path):
    soup = BeautifulSoup(
        path.read_bytes(),
        "html.parser"
    )

    title = soup.title.get_text(strip=True) if soup.title else "Sans titre"

    for tag in soup(["script", "style", "noscript", "header", "footer", "nav"]):
        tag.decompose()

    content = soup.find("main") or soup.find("article") or soup.body or soup

    text = content.get_text(separator="\n", strip=True)

    print(f"Titre : {title}")
    print(f"Nombre de caracteres : {len(text)}")
    print("\nCONTENU :\n")
    print(text[:20000])


def inspect_pdf(path):
    with pymupdf.open(path) as doc:
        print(f"Nombre de pages : {len(doc)}")

        for index, page in enumerate(doc, start=1):
            text = page.get_text().strip()

            print(f"\n--- PAGE {index} ---")
            print(f"Nombre de caracteres : {len(text)}")

            if text:
                print(text)
            else:
                print("Aucun texte extractible : page potentiellement scannee.")


for path in sorted(RAW_DIR.iterdir()):

    if path.suffix.lower() not in {".html", ".pdf"}:
        continue

    print("\n" + "=" * 70)
    print(f"DOCUMENT : {path.name}")
    print(f"Taille : {path.stat().st_size} octets")
    print("=" * 70)

    try:
        if path.suffix.lower() == ".html":
            inspect_html(path)
        elif path.suffix.lower() == ".pdf":
            inspect_pdf(path)

    except Exception as exc:
        print(f"ERREUR : {exc}")

