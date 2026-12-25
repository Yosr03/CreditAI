import hashlib
import json
from pathlib import Path

import faiss
import numpy as np

from rag.chunking import build_chunks
from rag.embeddings import (
    MODEL_NAME,
    EMBEDDING_DIMENSION,
    encode_documents,
    encode_query
)

ROOT = Path(__file__).resolve().parents[1]

INDEX_DIR = ROOT / "data" / "processed" / "faiss"

TOP_K = 20


def corpus_fingerprint(chunks: list[dict]) -> str:

    payload = json.dumps(
        chunks,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":")
    )

    return hashlib.sha256(
        payload.encode("utf-8")
    ).hexdigest()


def file_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class VectorStore:

    def __init__(self, index, chunks: list[dict]):

        if index.d != EMBEDDING_DIMENSION:
            raise ValueError("Invalid index dimension")

        if index.metric_type != faiss.METRIC_INNER_PRODUCT:
            raise ValueError("Invalid index metric")

        if index.ntotal != len(chunks):
            raise ValueError("Index and metadata mismatch")

        if not chunks:
            raise ValueError("Empty vector store")

        ids = [c["chunk_id"] for c in chunks]

        if len(ids) != len(set(ids)):
            raise ValueError("Duplicate chunk IDs")

        self.index = index
        self.chunks = chunks

    @classmethod
    def build(cls, chunks: list[dict] | None = None):

        if chunks is None:
            chunks = build_chunks()

        embeddings = encode_documents(chunks)

        index = faiss.IndexFlatIP(
            EMBEDDING_DIMENSION
        )

        index.add(embeddings)

        return cls(index, chunks)

    def search(
        self,
        query: str,
        top_k: int = TOP_K
    ) -> list[dict]:

        if (
            isinstance(top_k, bool)
            or not isinstance(top_k, int)
            or top_k <= 0
        ):
            raise ValueError("Invalid top_k")

        vector = encode_query(query)

        k = min(top_k, self.index.ntotal)

        scores, indices = self.index.search(vector, k)

        results = []

        for score, idx in zip(scores[0], indices[0]):

            if idx < 0:
                continue

            if not np.isfinite(score):
                raise ValueError("Invalid similarity score")

            result = dict(self.chunks[int(idx)])

            result["bi_encoder_score"] = float(score)

            results.append(result)

        return results

    def save(self, directory: Path = INDEX_DIR):

        directory = Path(directory)
        directory.mkdir(parents=True, exist_ok=True)

        index_path = directory / "index.faiss"
        chunks_path = directory / "chunks.json"

        faiss.write_index(
            self.index,
            str(index_path)
        )

        chunks_path.write_text(
            json.dumps(
                self.chunks,
                ensure_ascii=False,
                indent=2
            ),
            encoding="utf-8"
        )

        manifest = {
            "model_name": MODEL_NAME,
            "dimension": EMBEDDING_DIMENSION,
            "metric": "inner_product",
            "normalized": True,
            "chunk_count": len(self.chunks),
            "corpus_sha256": corpus_fingerprint(
                self.chunks
            ),
            "index_sha256": file_hash(index_path),
            "chunks_sha256": file_hash(chunks_path)
        }

        (directory / "manifest.json").write_text(
            json.dumps(manifest, indent=2),
            encoding="utf-8"
        )

    @classmethod
    def load(
        cls,
        directory: Path = INDEX_DIR,
        *,
        expected_chunks: list[dict] | None = None
    ):

        directory = Path(directory)

        manifest = json.loads(
            (directory / "manifest.json").read_text(
                encoding="utf-8"
            )
        )

        required_fields = {
            "model_name",
            "dimension",
            "metric",
            "normalized",
            "chunk_count",
            "corpus_sha256",
            "index_sha256",
            "chunks_sha256"
        }

        if not isinstance(manifest, dict):
            raise ValueError("Invalid manifest format")

        missing_fields = required_fields - manifest.keys()

        if missing_fields:
            raise ValueError(
                "Incomplete manifest. Missing fields: "
                + ", ".join(sorted(missing_fields))
            )

        if manifest["model_name"] != MODEL_NAME:
            raise ValueError("Embedding model mismatch")

        if manifest["dimension"] != EMBEDDING_DIMENSION:
            raise ValueError("Dimension mismatch")

        if manifest["metric"] != "inner_product":
            raise ValueError("Metric mismatch")

        if manifest["normalized"] is not True:
            raise ValueError("Normalization mismatch")

        index_path = directory / "index.faiss"
        chunks_path = directory / "chunks.json"

        if file_hash(index_path) != manifest["index_sha256"]:
            raise ValueError("Index integrity check failed")

        if file_hash(chunks_path) != manifest["chunks_sha256"]:
            raise ValueError("Metadata integrity check failed")

        chunks = json.loads(
            chunks_path.read_text(encoding="utf-8")
        )

        if len(chunks) != manifest["chunk_count"]:
            raise ValueError("Chunk count mismatch")

        if corpus_fingerprint(chunks) != manifest["corpus_sha256"]:
            raise ValueError("Corpus integrity check failed")

        current_chunks = (
            build_chunks()
            if expected_chunks is None
            else expected_chunks
        )

        if corpus_fingerprint(current_chunks) != manifest["corpus_sha256"]:
            raise ValueError("Corpus changed. Rebuild the index.")

        index = faiss.read_index(str(index_path))

        return cls(index, chunks)
