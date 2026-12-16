"""python3 -B metrics.py {score,cohort} input.json. Reads local JSON only."""
import argparse
import json
from pathlib import Path

WEIGHTS = {"pain_strength": 5, "product_fit": 5, "timing": 4, "reachability": 3, "evidence_quality": 3}
FLAGS = ("reply", "interest", "meeting")


def score(row):
    dims = row["dimensions"]
    if set(dims) != set(WEIGHTS) or any(type(v) is not int or not 0 <= v <= 5 for v in dims.values()):
        raise ValueError("Expected five integer dimensions from 0 to 5")
    parts = {k: dims[k] * v for k, v in WEIGHTS.items()}
    total = sum(parts.values())
    tier = "reserve"
    if (row["signal"] is True and row["source"].strip() and dims["evidence_quality"]
            and row["excluded"] is False and dims["product_fit"] and total >= 50):
        tier = "top" if total >= 80 else "validate" if total >= 65 else "missing evidence"
    return {"score": total, "parts": parts, "tier": tier}


def cohort(rows):
    people, companies, groups = set(), {}, {}
    for row in rows:
        pid, org, arm = (row[k].strip() for k in ("person", "company", "variant"))
        if not all((pid, org, arm)) or pid in people or companies.setdefault(org, arm) != arm:
            raise ValueError("Missing identifier, duplicate person or company in multiple groups")
        people.add(pid)
        group = groups.setdefault(arm, {"sent": 0, "excluded": 0, "reply": 0, "interest": 0, "meeting": 0})
        if any(type(row[f]) is not bool for f in FLAGS):
            raise ValueError("Boolean outcomes required")
        if row["status"] != "sent":
            if any(row[f] for f in FLAGS):
                raise ValueError("Outcome without confirmed send")
            group["excluded"] += 1
            continue
        if not row["reply"] and (row["interest"] or row["meeting"]):
            raise ValueError("Check reply attribution")
        group["sent"] += 1
        for f in FLAGS:
            group[f] += int(row[f])
    for g in groups.values():
        for f in FLAGS:
            g[f + "_pct"] = round(100 * g[f] / g["sent"], 2) if g["sent"] else None
    result = {"groups": groups}
    if set(groups) == {"A", "B"} and all(g["sent"] for g in groups.values()):
        a, b = groups["A"], groups["B"]
        result["B_minus_A_pp"] = {f: round(100 * (b[f]/b["sent"] - a[f]/a["sent"]), 2)
                                  for f in FLAGS}
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["score", "cohort"])
    parser.add_argument("input", type=Path)
    args = parser.parse_args()
    data = json.loads(args.input.read_text(encoding="utf-8"))
    print(json.dumps((score if args.mode == "score" else cohort)(data), indent=2))
