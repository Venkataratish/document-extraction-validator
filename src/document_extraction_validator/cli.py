"""Print a plain report for the fictional sample invoices."""

import json
from pathlib import Path

from .extractor import process

SAMPLES = Path(__file__).resolve().parents[2] / "data" / "sample_invoices.json"


def main():
    samples = json.loads(SAMPLES.read_text())
    clean = 0
    for sample in samples:
        result = process(sample["text"])
        status = "OK" if result["ok"] else "REVIEW"
        if result["ok"]:
            clean += 1
        print(f"{sample['id']}: {status}")
        for name, field in result["fields"].items():
            print(f"  {name}: {field['value']} (confidence {field['confidence']})")
        for problem in result["problems"]:
            print(f"  problem: {problem}")
        if result["needs_review"]:
            print(f"  human should check: {', '.join(result['needs_review'])}")
        print()
    print(f"{clean}/{len(samples)} sample invoices passed clean.")
    print("The rest went to human review. That is the point of this tool.")


if __name__ == "__main__":
    main()
