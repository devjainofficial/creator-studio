#!/usr/bin/env python3
"""title.py - lint a YouTube title and thumbnail text as ONE pairing before publishing.

Adapted from Jakeschincariol/youtube-agent-skill (MIT License).
Enhancements: Hinglish stopwords/hype terms and INR (₹ / Cr / L) concrete-number detection.

Usage:
    python3 scripts/title.py --title "Why OpenAI's ₹1600 Plan Broke AI Startups" --thumb "THE REAL TRAP"
    python3 scripts/title.py titles.txt --thumb "REAL COST"
    python3 scripts/title.py --title "..." --json
"""
import argparse
import json
import re
import sys
from pathlib import Path

DESKTOP, MOBILE, HARD = 60, 40, 100
VAGUE = {
    "amazing", "incredible", "insane", "crazy", "huge", "massive", "ultimate", "best",
    "powerful", "secret", "revolutionary", "mindblowing", "epic", "perfect", "complete",
    "everything", "khatarnak", "dhamakedar", "bawaal", "unbelievable",
}
STOP = {
    # English
    "the", "a", "an", "of", "for", "to", "in", "on", "and", "or", "is", "are", "with",
    "your", "you", "my", "i", "this", "that", "it", "how", "what", "why", "vs",
    # Hinglish (Roman)
    "ka", "ki", "ke", "ko", "se", "mein", "par", "aur", "hai", "hain", "tha", "thi",
    "ye", "yeh", "woh", "wo", "kya", "kyun", "kaise", "ek", "bhi", "toh", "sirf",
}
NUM_RE = re.compile(r"(?:[₹$€]\s?\d[\d,.]*(?:\s?(?:cr|l|lakh|k|m|b))?|\d[\d,.]*(?:%|x|cr|l|k|m|b)?)", re.I)


def words(text: str) -> list[str]:
    return [re.sub(r"'s$", "", w) for w in re.findall(r"[a-z0-9']+", text.lower())]


def check(title: str, thumb: str | None = None) -> dict:
    t = title.strip()
    n = len(t)
    issues, good = [], []

    if n > HARD:
        issues.append(("length", f"{n} characters - YouTube's hard limit is {HARD}"))
    elif n > DESKTOP:
        issues.append(("length", f"{n} characters - desktop search cuts near {DESKTOP}"))
    else:
        good.append(f"{n} characters, inside the {DESKTOP}-character desktop cut")

    if n > MOBILE:
        head = t[:MOBILE].rsplit(" ", 1)[0]
        issues.append(("mobile", f'mobile feed shows about "{head}..." - check the subject survives'))

    caps = [w for w in t.split() if len(w) > 2 and w.isupper() and re.search(r"[A-Z]", w)]
    if len(caps) > 2:
        issues.append(("shouting", f"{len(caps)} all-caps words - two is the ceiling before it reads as spam"))
    elif caps:
        good.append(f"{len(caps)} all-caps word(s) for emphasis")

    v = [w for w in words(t) if w in VAGUE]
    if v:
        issues.append(("vague", f"{', '.join(sorted(set(v)))} - swap for a number, a name or a date"))

    nums = NUM_RE.findall(t)
    if nums:
        good.append(f"carries a concrete figure ({', '.join(x.strip() for x in nums[:3])})")
    else:
        issues.append(("no-number", "no number, date or price - adding one usually lifts clarity"))

    if t.endswith("?"):
        good.append("open question in the title")

    front = [w for w in words(t)[:3] if w not in STOP]
    if not front:
        issues.append(("front-load", "first three words are all filler - move the subject forward"))

    if thumb:
        tw, hw = set(words(t)) - STOP, set(words(thumb)) - STOP
        shared = tw & hw
        if shared:
            issues.append(("duplicate", f"thumbnail repeats title on {', '.join(sorted(shared))} - say what the title does not"))
        else:
            good.append("thumbnail and title carry different words")
        thumb_len = len(words(thumb))
        if thumb_len > 4:
            issues.append(("thumb-length", f"{thumb_len} words on thumbnail - 3 words is the ceiling at feed size"))

    score = max(0, min(100, 100 - 14 * len(issues) + 4 * len(good)))
    return {"title": t, "thumb": thumb, "chars": n, "score": score, "issues": issues, "good": good}


def show(r: dict) -> None:
    print(f'\n  "{r["title"]}"')
    if r.get("thumb"):
        print(f'  thumb: "{r["thumb"]}"')
    print(f"  {r['chars']} chars   score {r['score']}/100")
    for k, m in r["issues"]:
        print(f"    x  {k:<12} {m}")
    for m in r["good"]:
        print(f"    ok              {m}")


def main() -> None:
    ap = argparse.ArgumentParser(description="Lint YouTube title + thumbnail text as one pairing.")
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--title", help="Single title string to lint")
    src.add_argument("--file", help="Path to text file with one title per line")
    ap.add_argument("--thumb", help="Thumbnail text overlay to check against the title")
    ap.add_argument("--json", dest="as_json", action="store_true", help="Output JSON")
    args = ap.parse_args()

    if args.title:
        rows = [check(args.title, args.thumb)]
    else:
        p = Path(args.file)
        if not p.exists():
            print(f"file not found: {p}", file=sys.stderr)
            sys.exit(1)
        rows = [check(line, args.thumb) for line in p.read_text(encoding="utf-8").splitlines() if line.strip()]

    rows.sort(key=lambda r: -r["score"])
    if args.as_json:
        print(json.dumps(rows, indent=2, ensure_ascii=False))
        return
    for r in rows:
        show(r)
    print()


if __name__ == "__main__":
    main()
