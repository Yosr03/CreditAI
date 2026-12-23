from functools import lru_cache


@lru_cache(maxsize=1)
def get_vector_store():

    from rag.vector_store import VectorStore

    try:
        return VectorStore.load()

    except FileNotFoundError:
        store = VectorStore.build()
        store.save()
        return store
