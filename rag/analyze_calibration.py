import json
from pathlib import Path
from statistics import mean

path = Path("data/processed/calibration_scores.jsonl")

rows = [
    json.loads(line)
    for line in path.read_text(
        encoding="utf-8-sig"
    ).splitlines()
    if line.strip()
]

def evaluate(name, rule):

    tp = tn = fp = fn = 0

    for row in rows:

        accepted = rule(row)
        actual = row["answerable"]

        if accepted and actual:
            tp += 1
        elif accepted and not actual:
            fp += 1
        elif not accepted and actual:
            fn += 1
        else:
            tn += 1

    return {
        "strategy": name,
        "tp": tp,
        "tn": tn,
        "fp": fp,
        "fn": fn,
        "accuracy": (tp + tn) / len(rows),
        "answerable_recall": tp / (tp + fn),
        "abstention_recall": tn / (tn + fp),
        "false_abstention_rate": fn / (tp + fn)
    }


results = []

for score in [-3, -2.5, -2, -1.95, -1.5, -1, 0]:

    results.append(evaluate(
        f"score >= {score}",
        lambda r: r["reranker_top1"] >= score
    ))

for margin in [0.1, 0.25, 0.4, 0.5, 1, 1.5, 2]:

    results.append(evaluate(
        f"margin >= {margin}",
        lambda r: r["score_margin"] >= margin
    ))

for score in [-3, -2.5, -2, -1.95, -1.5, -1, 0]:

    for margin in [0.1, 0.25, 0.4, 0.5, 1, 1.5, 2]:

        results.append(evaluate(
            f"score >= {score} AND margin >= {margin}",
            lambda r: (
                r["reranker_top1"] >= score
                and r["score_margin"] >= margin
            )
        ))

results.sort(
    key=lambda r: (
        r["accuracy"],
        r["answerable_recall"],
        r["abstention_recall"]
    ),
    reverse=True
)

print("Strategies evaluated:", len(results))

print("\nTOP 10 STRATEGIES")

for result in results[:10]:
    print(json.dumps(result))

print("\nBEST STRATEGIES WITHOUT FALSE ABSTENTION")

safe = [
    r for r in results
    if r["fn"] == 0
]

for result in safe[:5]:
    print(json.dumps(result))

print("\nAVERAGE LATENCY:",
      round(mean(r["latency_ms"] for r in rows), 2),
      "ms")

output = Path(
    "data/processed/calibration_thresholds.json"
)

output.write_text(
    json.dumps(results, indent=2),
    encoding="utf-8"
)

print("\nResults saved:", output)
