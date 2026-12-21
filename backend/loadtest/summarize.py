"""Turn Locust's *_stats.csv into a Markdown table. Usage: python loadtest/summarize.py FILE"""
import csv
import sys


def main(path: str) -> None:
    rows = [r for r in csv.DictReader(open(path)) if int(r["Request Count"]) > 0]
    print("| endpoint | requests | failures | req/s | p50 ms | p95 ms | p99 ms |")
    print("|---|---|---|---|---|---|---|")
    for r in rows:
        print(f"| {r['Name']} | {r['Request Count']} | {r['Failure Count']} | "
              f"{float(r['Requests/s']):.1f} | {r['50%']} | {r['95%']} | {r['99%']} |")


if __name__ == "__main__":
    main(sys.argv[1])
