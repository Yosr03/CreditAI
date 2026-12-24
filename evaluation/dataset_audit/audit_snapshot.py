"""Read-only diagnostic of the exported CreditAI audit-02 archive (stdlib)."""
import argparse
import hashlib
import itertools
import json
import re
import unicodedata
import zipfile
from collections import Counter
from pathlib import Path


def sha(data):
    return hashlib.sha256(data).hexdigest()


def normalize(s):
    s = unicodedata.normalize("NFKD", s.casefold())
    return " ".join(re.findall(r"\w+", "".join(c for c in s if not unicodedata.combining(c))))


def jsonl(blob):
    rows = [json.loads(line) for line in blob.decode("utf-8-sig").splitlines() if line.strip()]
    if not all(isinstance(row, dict) for row in rows):
        raise ValueError("JSONL rows must be objects")
    return rows


def possible_corruption(s):
    return bool(re.search(r"\?(?=\w)|(?<=\w)\?(?=\w)|\ufffd", s))


def fingerprint(chunks):
    return sha(json.dumps(chunks, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8"))


def check_rows(rows, documents):
    issues = []
    identifiers = Counter()
    questions = Counter()
    positives = 0
    for row in rows:
        qid = row.get("question_id")
        q = row.get("query")
        refs = row.get("expected_document_ids")
        if not isinstance(qid, str) or not qid.strip() or not isinstance(q, str) or not q.strip() or not isinstance(refs, list) or not all(isinstance(x, str) for x in refs):
            issues.append({"id": qid, "kind": "invalid_required_fields"})
            continue
        identifiers[qid] += 1
        ref = row.get("exact_reference")
        if ref is not None and not isinstance(ref, str):
            issues.append({"id": qid, "kind": "invalid_exact_reference"})
            continue
        questions[(normalize(q), normalize(ref or ""))] += 1
        has_answerable = "answerable" in row
        status = row.get("expected_status")
        if has_answerable and not isinstance(row["answerable"], bool):
            issues.append({"id": qid, "kind": "invalid_answerable"})
            continue
        if not has_answerable and status not in ("ok", "not_found"):
            issues.append({"id": qid, "kind": "invalid_status"})
            continue
        positive = row["answerable"] if has_answerable else status == "ok"
        positives += int(positive)
        if positive != bool(refs):
            issues.append({"id": qid, "kind": "status_reference_inconsistent"})
        if set(refs) - documents:
            issues.append({"id": qid, "kind": "unknown_document", "documents": sorted(set(refs)-documents)})
        facts = row.get("expected_facts", [])
        if not isinstance(facts, list) or not all(isinstance(x, str) for x in facts):
            issues.append({"id": qid, "kind": "invalid_facts"})
            continue
        if not positive and facts:
            issues.append({"id": qid, "kind": "negative_has_facts"})
        if possible_corruption(q) or any(possible_corruption(x) for x in facts):
            issues.append({"id": qid, "kind": "possible_encoding_corruption"})
        if "evidence_groups" in row:
            groups = row["evidence_groups"]
            if not isinstance(groups, list) or not all(isinstance(g, list) and g and all(isinstance(x,str) for x in g) for g in groups):
                issues.append({"id": qid, "kind": "invalid_evidence_groups"})
            elif set(refs) != {x for g in groups for x in g}:
                issues.append({"id": qid, "kind": "evidence_group_difference"})
        if row.get("annotation_status") == "pending_review":
            issues.append({"id": qid, "kind": "pending_human_review"})
    return {"rows":len(rows), "positive":positives, "negative":len(rows)-positives,
            "duplicate_ids":sorted(k for k,v in identifiers.items() if v>1),
            "duplicate_query_reference_pairs":sum(v-1 for v in questions.values() if v>1),
            "issues":issues, "issue_counts":dict(Counter(x["kind"] for x in issues))}


def overlap(a,b):
    query_a={normalize(x["query"]) for x in a}
    query_b={normalize(x["query"]) for x in b}
    refs_a={x for r in a for x in r["expected_document_ids"]}
    refs_b={x for r in b for x in r["expected_document_ids"]}
    ids_a={r["question_id"]:r for r in a}
    ids_b={r["question_id"]:r for r in b}
    facts_a={normalize(f) for r in a for f in r.get("expected_facts",[]) if normalize(f)}
    facts_b={normalize(f) for r in b for f in r.get("expected_facts",[]) if normalize(f)}
    return {"normalized_queries_shared":len(query_a&query_b),"document_ids_shared":len(refs_a&refs_b),
            "question_ids_shared":sorted(ids_a.keys()&ids_b.keys()),
            "identical_normalized_fact_strings":len(facts_a&facts_b)}


def audit(path):
    with zipfile.ZipFile(path) as z:
        names=set(z.namelist())
        manifest=json.loads(z.read("audit_manifest.json"))
        entries=manifest["inventory"]
        if len(entries)!=len({e["file"] for e in entries}):
            raise ValueError("Duplicate manifest entries")
        if z.testzip() is not None:
            raise ValueError("ZIP CRC mismatch")
        for e in entries:
            blob=z.read(e["file"])
            if len(blob)!=e["size"] or sha(blob)!=e["sha256"]:
                raise ValueError("Evidence integrity failure: "+e["file"])
        artifacts=[]
        all_documents=[]
        for name in sorted(names):
            if not name.endswith("/data/curated/corpus_enriched.jsonl"):
                continue
            prefix=name.split("/data/")[0]
            corpus=z.read(name)
            rows=jsonl(corpus)
            chunks_path=prefix+"/data/processed/faiss/chunks.json"
            mpath=prefix+"/data/processed/faiss/manifest.json"
            if chunks_path not in names or mpath not in names:
                continue
            chunks_blob=z.read(chunks_path)
            chunks=json.loads(chunks_blob)
            m=json.loads(z.read(mpath))
            docs={r["document_id"] for r in rows}
            chunk_docs={r["document_id"] for r in chunks}
            all_documents.append(docs & chunk_docs)
            artifacts.append({"workspace":prefix,"corpus_sha256":sha(corpus),"chunks_sha256":sha(chunks_blob),
                "documents":len(docs),"corpus_rows":len(rows),"chunks":len(chunks),
                "unique_chunk_ids":len({r["chunk_id"] for r in chunks}),
                "document_sets_match":docs==chunk_docs,
                "manifest_chunks_match":sha(chunks_blob)==m["chunks_sha256"],
                "manifest_corpus_fingerprint_match":fingerprint(chunks)==m["corpus_sha256"],
                "manifest_count_match":len(chunks)==m["chunk_count"],
                "binary_index_verified":False})
        if not all_documents:
            raise ValueError("No corpus/chunk evidence in snapshot")
        docs=set.intersection(*all_documents)
        datasets={}
        versions={}
        for name in sorted(names):
            if "/tests/fixtures/rag/" not in name or not name.endswith(".jsonl"):
                continue
            blob=z.read(name)
            h=sha(blob)
            if h not in datasets:
                datasets[h]=jsonl(blob)
                versions[h]=[]
            versions[h].append(name)
        quality=[{"sha256":h,"locations":versions[h],**check_rows(rows,docs)} for h,rows in datasets.items()]
        comparisons=[{"left_sha256":a,"right_sha256":b,**overlap(datasets[a],datasets[b])} for a,b in itertools.combinations(datasets,2)]
        freeze="git/p1_freeze/files/"
        final="git/p1_final/files/"
        code_paths=["rag/"+x for x in ("evaluate_holdout.py","domain_enrichment.py","query_decomposition.py","composite_retrieval.py","embeddings.py","reranker.py","experiment_top_k.py","experiment_enrichment.py","experiment_composite.py","build_calibration.py","profile_calibration.py","analyze_calibration.py","pipeline.py","runtime.py")]
        frozen={p:("identical" if z.read(freeze+p)==z.read(final+p) else "changed") if freeze+p in names and final+p in names else "not_in_both" for p in code_paths}
        hpath=final+"tests/fixtures/rag/retrieval_holdout.jsonl"
        holdout=z.read(hpath)
        correction=json.loads(z.read(final+"rag/results/holdout/holdout_annotation_corrections.json"))
        target=correction["target_sha256"]
        crlf=holdout.replace(b"\r\n",b"\n").replace(b"\n",b"\r\n")
        source_found=correction["source_sha256"] in datasets
        corrections=[]
        byid={r["question_id"]:r for r in jsonl(holdout)}
        for change in correction["changes"]:
            corrections.append({"id":change["question_id"],"field":change["field"],
                                "final_matches_declared_after":byid[change["question_id"]][change["field"]]==change["after"]})
        return {"archive_sha256":sha(Path(path).read_bytes()),"verified_evidence_files":len(entries),
          "artifact_missing_occurrences":len(manifest["missing_artifacts"]),"datasets":quality,
          "overlaps":comparisons,"artifacts":artifacts,"common_document_count":len(docs),
          "freeze_comparison":frozen,"holdout_correction":{"target_hash_matches_git_lf":sha(holdout)==target,
          "target_hash_matches_crlf":sha(crlf)==target,"source_hash_found_in_exported_datasets":source_found,"changes":corrections},
          "raw_benchmark_present":any(x.endswith("/holdout_evaluation.json") for x in names),
          "v2_index_metadata_present":any("/faiss_v2/" in x for x in names),
          "independence":"not_demonstrated","scope":"Static snapshot audit; lexical matches are not semantic judgments; no model execution."}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive",type=Path)
    p.add_argument("--output",type=Path,required=True)
    args=p.parse_args()
    result=audit(args.archive)
    with args.output.open("x",encoding="utf-8") as stream:
        json.dump(result,stream,ensure_ascii=False,indent=2)
    print(f"Verified evidence: {result['verified_evidence_files']}")
    print(f"Unique datasets: {len(result['datasets'])}")
    print(f"Common documents: {result['common_document_count']}")
    print(f"Independence: {result['independence']}")


if __name__=="__main__":
    main()
