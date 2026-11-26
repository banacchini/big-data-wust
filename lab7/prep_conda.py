import argparse
import csv
import sys

SEPARATOR = "[SEPA]"

def clean(text):
    return " ".join(text.replace(SEPARATOR, " ").split())

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--csv", nargs="+", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    kept = 0
    with open(args.output, "w", encoding="utf-8") as out:
        for path in args.csv:
            with open(path, encoding="utf-8", newline="") as f:
                for row in csv.DictReader(f):
                    text = clean(row.get("utterance") or "")
                    if text:
                        out.write(text + "\n")
                        kept += 1
    print(f"zapisano {kept} wypowiedzi", file=sys.stderr)


if __name__ == "__main__":
    main()