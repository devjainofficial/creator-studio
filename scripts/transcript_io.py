"""Shared zero-dependency SRT / VTT / Whisper JSON transcript parser.

Extracted from Jakeschincariol/youtube-agent-skill deadair.py (MIT License).
"""
import json
import re
from pathlib import Path


def parse_ts(s: str) -> float:
    s = s.strip().replace(",", ".")
    parts = s.split(":")
    if len(parts) == 3:
        return int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2])
    return int(parts[0]) * 60 + float(parts[1])


def load_cues(path: str | Path) -> list[tuple[float, float, str]]:
    p = Path(path)
    raw = p.read_text(encoding="utf-8", errors="replace")
    if p.suffix.lower() == ".json":
        data = json.loads(raw)
        segs = data.get("segments", data if isinstance(data, list) else [])
        return [
            (float(s["start"]), float(s["end"]), (s.get("text") or "").strip())
            for s in segs
            if (s.get("text") or "").strip()
        ]

    cues: list[list] = []
    cur = None
    for line in raw.splitlines():
        m = re.match(r"\s*(\d[\d:.,]+)\s*-->\s*(\d[\d:.,]+)", line)
        if m:
            cur = [parse_ts(m.group(1)), parse_ts(m.group(2)), []]
            cues.append(cur)
        elif cur is not None and line.strip() and not line.strip().isdigit():
            cur[2].append(line.strip())
    return [(a, b, " ".join(t)) for a, b, t in cues if t]
