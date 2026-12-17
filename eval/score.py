"""Score each system from results.json + the labels in judge_labels.csv.

Usage (from the repo root):
    uv run python eval/score.py
"""

import csv
import json
import statistics

from pathlib import Path

from common import EVAL_DIR, K, POOL_KEY_PATH, RESULTS_PATH

# Labels by Claude (Opus 5.5) following LABELING.md.
JUDGE_LABELS_PATH = EVAL_DIR / "judge_labels.csv"

def precision_at_k(ranked_job_ids: list[int], labels: dict[int, int], k: int) -> float:
    score = 0
    for job_id in ranked_job_ids[:k]:
        score += labels.get(job_id, 0)

    return score / k


# --------------------------------------------------------------------------- #
# Plumbing
# --------------------------------------------------------------------------- #
def load_graded_labels(path: Path = JUDGE_LABELS_PATH, column: str = "grade") -> dict[str, dict[int, int]]:
    """resume -> {job_id: 0/1/2} (see LABELING.md). Blank or invalid cells are skipped."""
    labels: dict[str, dict[int, int]] = {}
    with path.open(newline="") as f:
        for row in csv.DictReader(f):
            value = row[column].strip()
            if value in ("0", "1", "2"):
                labels.setdefault(row["resume"], {})[int(row["job_id"])] = int(value)
    return labels


def to_binary(graded: dict[str, dict[int, int]], min_grade: int) -> dict[str, dict[int, int]]:
    """Graded 0/1/2 -> binary 0/1: a job counts as relevant if its grade >= min_grade."""
    return {
        resume: {job_id: int(grade >= min_grade) for job_id, grade in jobs.items()}
        for resume, jobs in graded.items()
    }


def main() -> None:
    results = json.loads(RESULTS_PATH.read_text())
    graded = load_graded_labels()
    pooled = sum(len(r) for r in json.loads(POOL_KEY_PATH.read_text()).values())
    labeled = sum(len(jobs) for jobs in graded.values())
    print(f"labeled {labeled}/{pooled} pooled rows\n")

    for name, min_grade in (("strict: only 2", 2), ("lenient: 1 or 2", 1)):
        labels = to_binary(graded, min_grade)
        print(f"precision@{K}, {name} (mean over resumes)")
        for system, by_resume in results["rankings"].items():
            scores = [
                precision_at_k([h["job_id"] for h in ranked], labels.get(resume, {}), K)
                for resume, ranked in by_resume.items()
            ]
            print(f"  {system:24s} {statistics.mean(scores):.2f}   per resume: "
                  + " ".join(f"{s:.1f}" for s in scores))
        print()

    print("\nextraction (per model)")
    for model, by_resume in results["extraction"].items():
        rows = list(by_resume.values())
        ok = sum(r["status"] == "ok" for r in rows)
        latencies = [r["latency_s"] for r in rows if r.get("latency_s") is not None]
        tokens = [r["usage"]["total_tokens"] for r in rows if r.get("usage")]
        print(f"  {model:24s} valid {ok}/{len(rows)}   "
              f"latency median {statistics.median(latencies):.2f}s max {max(latencies):.2f}s   "
              f"tokens/resume mean {statistics.mean(tokens):.0f}")


if __name__ == "__main__":
    main()
