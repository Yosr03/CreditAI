from rag.query_decomposition import decompose_query
from rag.reranker import rerank


def composite_search(store, query, top_k=10, top_n=4):

    baseline = store.search(query, top_k=top_k)

    subqueries = decompose_query(query)

    if not subqueries:
        return rerank(query, baseline, top_n=top_n)

    pool = {
        item["chunk_id"]: item
        for item in baseline
    }

    selected_ids = []

    for subquery in subqueries:

        candidates = store.search(
            subquery["query"],
            top_k=len(store.chunks)
        )

        filtered = [
            item for item in candidates
            if subquery["product_id"]
            in item.get("product_ids", [])
        ][:top_k]

        ranked = rerank(
            subquery["query"],
            filtered,
            top_n=1
        )

        if ranked:
            item = ranked[0]

            pool[item["chunk_id"]] = item

            if item["chunk_id"] not in selected_ids:
                selected_ids.append(item["chunk_id"])

    ranked = rerank(
        query,
        list(pool.values()),
        top_n=len(pool)
    )

    for item in ranked:
        if len(selected_ids) >= top_n:
            break

        if item["chunk_id"] not in selected_ids:
            selected_ids.append(item["chunk_id"])

    selected = set(selected_ids[:top_n])

    return [
        item for item in ranked
        if item["chunk_id"] in selected
    ]
