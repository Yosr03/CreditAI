import subprocess
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent

STEPS = [
    "download_documents.py",
    "extract_html_documents.py",
    "extract_habitat_form.py",
    "clean_html_blocks.py",
    "build_corpus.py",
    "enrich_corpus.py"
]

for number, script in enumerate(STEPS, 1):

    print("\n" + "=" * 60, flush=True)
    print(
        f"STEP {number}/{len(STEPS)}: {script}",
        flush=True
    )
    print("=" * 60, flush=True)

    subprocess.run(
        [sys.executable, str(BASE / script)],
        cwd=BASE.parent,
        check=True
    )

print("\nDOCUMENT PIPELINE COMPLETED SUCCESSFULLY")
