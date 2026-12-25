from functools import lru_cache


@lru_cache(maxsize=2)
def get_vector_store(variant: str = "v1"):

    from rag.vector_store import VectorStore, INDEX_DIR

    if variant == "v1":

        directory = INDEX_DIR
        expected_chunks = None

    elif variant == "v2":

        from rag.domain_enrichment import build_enriched_chunks

        directory = INDEX_DIR.parent / "faiss_v2"
        expected_chunks = build_enriched_chunks()

    else:

        raise ValueError(
            f"Unsupported retrieval variant: {variant}"
        )

    try:

        if expected_chunks is None:
            return VectorStore.load(directory)

        return VectorStore.load(
            directory,
            expected_chunks=expected_chunks
        )

    except FileNotFoundError:

        if directory.exists() and any(directory.iterdir()):
            raise ValueError(
                f"Incomplete vector index: {directory}"
            )

        store = VectorStore.build(expected_chunks)
        store.save(directory)

        return store
