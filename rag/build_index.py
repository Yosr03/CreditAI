import time

from rag.vector_store import VectorStore, INDEX_DIR


def main():

    start = time.perf_counter()

    store = VectorStore.build()
    store.save()

    restored = VectorStore.load()

    print("Index successfully built and verified")
    print("Vectors:", restored.index.ntotal)
    print("Dimension:", restored.index.d)
    print("Directory:", INDEX_DIR)
    print("Elapsed seconds:",
          round(time.perf_counter() - start, 3))


if __name__ == "__main__":
    main()
