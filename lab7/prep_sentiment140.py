import argparse, csv, html, re, sys, zipfile

MEMBER = "training.1600000.processed.noemoticon.csv"
URL = re.compile(r"https?://\S+|www\.\S+")
MENTION = re.compile(r"@\w+")

def decode(raw_line):
    try:
        return raw_line.decode("utf-8")
    except UnicodeDecodeError:
        return raw_line.decode("latin-1")


def clean(text):
    text = html.unescape(text)
    text = URL.sub(" ", text)
    text = MENTION.sub(" ", text)
    return " ".join(text.split())

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--zip", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--step", type=int, default=16)
    args = parser.parse_args()

    kept = 0
    with zipfile.ZipFile(args.zip) as zf, zf.open(MEMBER) as raw:
        with open(args.output, "w", encoding="utf-8") as out:
            for i, raw_line in enumerate(raw):
                if i % args.step:
                    continue
                row = next(csv.reader([decode(raw_line)]), None)
                if not row or len(row) < 6:
                    continue
                text = clean(row[-1])
                if text:
                    out.write(text + "\n")
                    kept += 1
    print(f"zapisano {kept} tweetów", file=sys.stderr)


if __name__ == "__main__":
    main()