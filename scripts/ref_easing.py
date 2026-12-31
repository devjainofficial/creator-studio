#!/usr/bin/env python3
"""ref_easing.py — Fit recorded motion curves to CSS/GSAP easings, measure timing & overshoot.

Pure-Python port of NiazMorshed2007/reanimate `scripts/easing.ts` (MIT License) with
Creator Studio Mode B addition: extract motion curves directly from MP4/GIF regions
(`--video ... --roi x:y:w:h --metric delta|cx|cy|luma|area`) when DOM `track.json`
isn't available (e.g., Instagram/YouTube screen recordings).

Usage:
  python3 scripts/ref_easing.py --series '[[0,0],[33,14],[66,48],[100,82],[150,98],[200,100]]'
  python3 scripts/ref_easing.py --track track.json --selector ".hero h1" --prop translateY
  python3 scripts/ref_easing.py --track gl-track.json --channel uHover
  python3 scripts/ref_easing.py --video ref.mp4 --start 1.2 --end 2.2 --roi 60:200:960:520 --metric delta
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import subprocess
import sys
from typing import Callable

import numpy as np


def cubic_bezier(x1: float, y1: float, x2: float, y2: float) -> Callable[[float], float]:
    def fn(t: float) -> float:
        lo, hi, u = 0.0, 1.0, t
        for _ in range(30):
            u = 0.5 * (lo + hi)
            x = 3 * (1 - u) ** 2 * u * x1 + 3 * (1 - u) * u ** 2 * x2 + u ** 3
            if x < t:
                lo = u
            else:
                hi = u
        return 3 * (1 - u) ** 2 * u * y1 + 3 * (1 - u) * u ** 2 * y2 + u ** 3
    return fn


EASINGS: dict[str, tuple[Callable[[float], float], str, str]] = {
    "linear": (lambda t: t, "linear", "none"),
    "ease": (cubic_bezier(0.25, 0.1, 0.25, 1), "ease", "power1.inOut"),
    "ease-in": (cubic_bezier(0.42, 0, 1, 1), "ease-in", "power1.in"),
    "ease-out": (cubic_bezier(0, 0, 0.58, 1), "ease-out", "power1.out"),
    "ease-in-out": (cubic_bezier(0.42, 0, 0.58, 1), "ease-in-out", "power1.inOut"),
    "cubic-bezier(0.4,0,0.2,1) material standard": (cubic_bezier(0.4, 0, 0.2, 1), "cubic-bezier(0.4, 0, 0.2, 1)", "power2.inOut"),
    "cubic-bezier(0.2,0,0,1) material emphasized": (cubic_bezier(0.2, 0, 0, 1), "cubic-bezier(0.2, 0, 0, 1)", "power3.out"),
    "cubic-bezier(0.16,1,0.3,1) easeOutExpo": (cubic_bezier(0.16, 1, 0.3, 1), "cubic-bezier(0.16, 1, 0.3, 1)", "expo.out"),
    "cubic-bezier(0.22,1,0.36,1) easeOutQuint": (cubic_bezier(0.22, 1, 0.36, 1), "cubic-bezier(0.22, 1, 0.36, 1)", "power4.out"),
    "cubic-bezier(0.33,1,0.68,1) easeOutCubic": (cubic_bezier(0.33, 1, 0.68, 1), "cubic-bezier(0.33, 1, 0.68, 1)", "power2.out"),
    "cubic-bezier(0.25,1,0.5,1) easeOutQuart": (cubic_bezier(0.25, 1, 0.5, 1), "cubic-bezier(0.25, 1, 0.5, 1)", "power3.out"),
    "cubic-bezier(0.5,1,0.89,1) easeOutQuad": (cubic_bezier(0.5, 1, 0.89, 1), "cubic-bezier(0.5, 1, 0.89, 1)", "power1.out"),
    "cubic-bezier(0.65,0,0.35,1) easeInOutCubic": (cubic_bezier(0.65, 0, 0.35, 1), "cubic-bezier(0.65, 0, 0.35, 1)", "power2.inOut"),
    "cubic-bezier(0.83,0,0.17,1) easeInOutQuint": (cubic_bezier(0.83, 0, 0.17, 1), "cubic-bezier(0.83, 0, 0.17, 1)", "power4.inOut"),
    "cubic-bezier(0.87,0,0.13,1) easeInOutExpo": (cubic_bezier(0.87, 0, 0.13, 1), "cubic-bezier(0.87, 0, 0.13, 1)", "expo.inOut"),
    "cubic-bezier(0.76,0,0.24,1) easeInOutQuart": (cubic_bezier(0.76, 0, 0.24, 1), "cubic-bezier(0.76, 0, 0.24, 1)", "power3.inOut"),
    "cubic-bezier(0.45,0,0.55,1) easeInOutQuad": (cubic_bezier(0.45, 0, 0.55, 1), "cubic-bezier(0.45, 0, 0.55, 1)", "power1.inOut"),
    "cubic-bezier(0.32,0,0.67,0) easeInCubic": (cubic_bezier(0.32, 0, 0.67, 0), "cubic-bezier(0.32, 0, 0.67, 0)", "power2.in"),
    "cubic-bezier(0.7,0,0.84,0) easeInExpo": (cubic_bezier(0.7, 0, 0.84, 0), "cubic-bezier(0.7, 0, 0.84, 0)", "expo.in"),
    "cubic-bezier(0.34,1.56,0.64,1) easeOutBack": (cubic_bezier(0.34, 1.56, 0.64, 1), "cubic-bezier(0.34, 1.56, 0.64, 1)", "back.out(1.7)"),
    "cubic-bezier(0.68,-0.6,0.32,1.6) easeInOutBack": (cubic_bezier(0.68, -0.6, 0.32, 1.6), "cubic-bezier(0.68, -0.6, 0.32, 1.6)", "back.inOut(1.7)"),
    "cubic-bezier(0.19,1,0.22,1) expo": (cubic_bezier(0.19, 1, 0.22, 1), "cubic-bezier(0.19, 1, 0.22, 1)", "expo.out"),
    "cubic-bezier(0.77,0,0.175,1) power3.inOut": (cubic_bezier(0.77, 0, 0.175, 1), "cubic-bezier(0.77, 0, 0.175, 1)", "power3.inOut"),
    "cubic-bezier(0.075,0.82,0.165,1) easeOutCirc": (cubic_bezier(0.075, 0.82, 0.165, 1), "cubic-bezier(0.075, 0.82, 0.165, 1)", "circ.out"),
    "cubic-bezier(0.23,1,0.32,1) ease-out-quint": (cubic_bezier(0.23, 1, 0.32, 1), "cubic-bezier(0.23, 1, 0.32, 1)", "power4.out"),
}


def matrix_part(transform: str | None) -> dict[str, float]:
    if not transform or transform == "none":
        return {"tx": 0.0, "ty": 0.0, "sx": 1.0, "sy": 1.0, "rot": 0.0}
    m = re.search(r"matrix(3d)?\(([^)]+)\)", transform)
    if not m:
        return {"tx": 0.0, "ty": 0.0, "sx": 1.0, "sy": 1.0, "rot": 0.0}
    v = [float(x) for x in m.group(2).split(",")]
    if m.group(1):
        return {
            "tx": v[12], "ty": v[13],
            "sx": math.hypot(v[0], v[1]), "sy": math.hypot(v[4], v[5]),
            "rot": math.atan2(v[1], v[0]) * 180.0 / math.pi,
        }
    return {
        "tx": v[4], "ty": v[5],
        "sx": math.hypot(v[0], v[1]), "sy": math.hypot(v[2], v[3]),
        "rot": math.atan2(v[1], v[0]) * 180.0 / math.pi,
    }


def resolve_channel(t: dict, name: str) -> str:
    chans = t.get("channels", {})
    if name in chans:
        return name
    keys = [k for k in chans if k.endswith("." + name) or k.endswith(name)]
    if len(keys) == 1:
        return keys[0]
    if keys:
        sys.exit(f"channel '{name}' is ambiguous: {', '.join(keys[:12])}")
    sys.exit(f"no animated channel '{name}' found in gl-track")


def series_from_track(path: str, selector: str, prop: str, channel: str | None) -> list[list[float]]:
    with open(path, encoding="utf-8") as f:
        t = json.load(f)
    out: list[list[float]] = []
    if t.get("kind") == "gl-track":
        if not channel:
            sys.exit("gl-track.json requires --channel <key>")
        k = resolve_channel(t, channel)
        for s in t.get("samples", []):
            if k in s.get("v", {}):
                out.append([float(s["t"]), float(s["v"][k])])
        return out
    for s in t.get("samples", []):
        e = (s.get("els") or {}).get(selector)
        if not e:
            continue
        mp = matrix_part(e.get("transform"))
        vals = {
            "x": e["x"], "y": e["y"], "w": e["w"], "h": e["h"], "opacity": e["opacity"],
            "translateX": mp["tx"], "translateY": mp["ty"],
            "scale": mp["sx"], "scaleX": mp["sx"], "scaleY": mp["sy"], "rotate": mp["rot"],
        }
        if prop not in vals:
            sys.exit(f"unknown --prop '{prop}'; choose from {', '.join(vals)}")
        out.append([float(s["t"]), float(vals[prop])])
    return out


def series_from_video(
    video: str,
    start: float,
    end: float | None,
    roi: str | None,
    fps: float,
    metric: str,
) -> list[list[float]]:
    if not os.path.isfile(video):
        sys.exit(f"video not found: {video}")
    info = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries", "stream=width,height:format=duration", "-of", "json", video,
    ]))
    vw = int(info["streams"][0]["width"])
    vh = int(info["streams"][0]["height"])
    dur = float(info["format"].get("duration") or 0)
    if roi:
        rx, ry, rw, rh = (int(v) for v in roi.split(":"))
    else:
        rx, ry, rw, rh = 0, 0, vw, vh
    # Downscale ROI up to ~240px wide for fast analysis
    aw = min(240, max(16, rw // 2 * 2))
    ah = max(16, int(round(rh * aw / rw / 2)) * 2)
    vf = f"crop={rw}:{rh}:{rx}:{ry},scale={aw}:{ah}:flags=area,fps={fps}"
    trim = ["-ss", f"{start:.4f}"]
    if end is not None:
        trim += ["-t", f"{max(0.05, end - start):.4f}"]
    elif dur > 0:
        trim += ["-t", f"{max(0.05, dur - start):.4f}"]
    raw = subprocess.check_output([
        "ffmpeg", "-v", "error", *trim, "-i", video,
        "-vf", vf, "-f", "rawvideo", "-pix_fmt", "rgb24", "-",
    ])
    n = len(raw) // (aw * ah * 3)
    if n < 4:
        sys.exit(f"video ROI gave only {n} frames (need >= 4)")
    frames = np.frombuffer(raw[:n * aw * ah * 3], np.uint8).reshape(n, ah, aw, 3).astype(np.float32)
    gray = frames.mean(axis=3)
    base = gray[0]
    series: list[list[float]] = []
    ys, xs = np.mgrid[0:ah, 0:aw]
    scale_x, scale_y = rw / aw, rh / ah

    for i in range(n):
        t_ms = round(i * 1000.0 / fps, 2)
        if metric == "luma":
            val = float(gray[i].mean())
        elif metric == "delta":
            val = float(np.abs(gray[i] - base).mean())
        elif metric == "area":
            diff = np.abs(gray[i] - base) > 14.0
            val = float(diff.mean() * 100.0)
        elif metric in ("cx", "cy"):
            w = np.maximum(0.0, np.abs(gray[i] - base) - 10.0)
            tot = float(w.sum())
            if tot < 1e-3:
                val = series[-1][1] if series else 0.0
            else:
                val = float((w * (xs if metric == "cx" else ys)).sum() / tot * (scale_x if metric == "cx" else scale_y))
        else:
            sys.exit(f"unknown video metric '{metric}'")
        series.append([t_ms, round(val, 4)])
    return series


def fit_series(series: list[list[float]]) -> dict:
    t0 = series[0][0]
    start, end = series[0][1], series[-1][1]
    span = end - start
    eps = max(abs(span) * 0.01, 0.002)
    first_change = next((i for i, (_, v) in enumerate(series) if abs(v - start) > eps), 1)
    if first_change < 1:
        first_change = 1
    last_change = len(series) - 1
    for i in range(len(series) - 1, 0, -1):
        if abs(series[i][1] - end) > eps:
            last_change = min(len(series) - 1, i + 1)
            break

    delay_ms = series[first_change - 1][0] - t0
    dur_ms = series[last_change][0] - series[first_change - 1][0]
    sgn = 1.0 if span > 0 else (-1.0 if span < 0 else 0.0)
    overshoot = 0.0 if span == 0 else max(
        0.0,
        (max((v - start) * sgn for _, v in series) - abs(span)) / abs(span),
    )

    fits: list[dict] = []
    if abs(span) > 0 and dur_ms > 0:
        base_t = series[first_change - 1][0]
        raw = [(t - base_t, (v - start) / span) for t, v in series[first_change - 1:]]
        for name, (fn, css, gsap) in EASINGS.items():
            best_rmse = float("inf")
            best_dur = round(dur_ms)
            k = 1.0
            while k <= 2.0001:
                d = dur_ms * k
                pts = [(t, y) for t, y in raw if t <= d * 1.05]
                if pts:
                    err = math.sqrt(sum((fn(min(1.0, max(0.0, t / d))) - y) ** 2 for t, y in pts) / len(pts))
                    if err < best_rmse:
                        best_rmse = err
                        best_dur = round(d)
                k += 0.05
            fits.append({
                "name": name,
                "css": css,
                "gsap": gsap,
                "rmse": round(best_rmse, 4),
                "durationMs": best_dur,
            })
        fits.sort(key=lambda r: r["rmse"])

    if overshoot > 0.02:
        verdict = f"spring-like / back easing (overshoots {overshoot * 100:.1f}%)"
    elif fits:
        f0 = fits[0]
        q = "(good fit)" if f0["rmse"] < 0.03 else ("(approximate)" if f0["rmse"] < 0.08 else "(poor fit: multi-step, spring, or scroll-linked)")
        verdict = f"{f0['name']} over ~{f0['durationMs']}ms {q}"
    else:
        verdict = "no motion"

    out = {
        "samples": len(series),
        "start": round(start, 3),
        "end": round(end, 3),
        "change": round(span, 3),
        "delayMs": round(delay_ms),
        "visibleDurationMs": round(dur_ms),
        "overshootPct": round(overshoot * 100, 1),
        "verdict": verdict,
        "recommendedCss": fits[0]["css"] if fits else None,
        "recommendedGsap": fits[0]["gsap"] if fits else None,
        "note": "visibleDurationMs = time until within 1% of final value; durationMs in bestFits is fitted declared duration",
        "bestFits": fits[:5],
    }
    return out


def diff_series(a: list[list[float]], b: list[list[float]]) -> dict:
    def at(s: list[list[float]], t: float) -> float:
        return min(s, key=lambda p: abs(p[0] - t))[1]

    diffs = [round(at(b, t) - v, 2) for t, v in a]
    step = max(1, math.ceil(len(diffs) / 20))
    return {
        "otherSamples": len(b),
        "maxAbsDiff": round(max(abs(d) for d in diffs), 3),
        "meanAbsDiff": round(sum(abs(d) for d in diffs) / len(diffs), 2),
        "sampledDiffs": diffs[::step],
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="Fit easing curve, delay, duration & overshoot from a track, series, or video ROI.")
    ap.add_argument("--series", help="inline JSON array of [t_ms, value]")
    ap.add_argument("--series-file", help="path to JSON array of [t_ms, value]")
    ap.add_argument("--track", help="track.json or gl-track.json path")
    ap.add_argument("--selector", default="", help="CSS selector inside track.json")
    ap.add_argument("--prop", default="y", help="property in track.json (default y)")
    ap.add_argument("--channel", default=None, help="channel name in gl-track.json")
    ap.add_argument("--video", help="MP4/GIF to sample directly via ffmpeg")
    ap.add_argument("--start", type=float, default=0.0, help="video start seconds (default 0)")
    ap.add_argument("--end", type=float, default=None, help="video end seconds")
    ap.add_argument("--roi", default=None, help="video crop x:y:w:h")
    ap.add_argument("--fps", type=float, default=30.0, help="video sample fps (default 30)")
    ap.add_argument("--metric", choices=["delta", "cx", "cy", "luma", "area"], default="delta",
                    help="video ROI metric to track (default delta = pixel change from frame 0)")
    ap.add_argument("--from-ms", type=float, default=-1e12, help="window start ms")
    ap.add_argument("--to-ms", type=float, default=1e12, help="window end ms")
    ap.add_argument("--save-series", help="optional JSON output path for extracted [t_ms, value] series")
    ap.add_argument("--compare-track", help="compare against another track.json / gl-track.json")
    ap.add_argument("--compare-channel", default=None, help="optional channel name in compare-track")
    ap.add_argument("--compare-video", help="compare against another MP4/GIF using same ROI & metric")
    ap.add_argument("--compare-start", type=float, default=0.0, help="start seconds in compare-video")
    a = ap.parse_args()

    if not any((a.series, a.series_file, a.track, a.video)):
        ap.print_help()
        sys.exit(1)

    if a.series:
        series = json.loads(a.series)
    elif a.series_file:
        with open(a.series_file, encoding="utf-8") as f:
            series = json.load(f)
    elif a.track:
        series = series_from_track(a.track, a.selector, a.prop, a.channel)
    else:
        series = series_from_video(a.video, a.start, a.end, a.roi, a.fps, a.metric)

    series = [[float(t), float(v)] for t, v in series if a.from_ms <= t <= a.to_ms]
    if len(series) < 4:
        sys.exit("not enough samples (need >= 4 in window)")

    if a.save_series:
        os.makedirs(os.path.dirname(os.path.abspath(a.save_series)), exist_ok=True)
        with open(a.save_series, "w", encoding="utf-8") as f:
            json.dump(series, f, indent=2)

    res = fit_series(series)
    if a.compare_track:
        other = series_from_track(a.compare_track, a.selector, a.prop, a.compare_channel or a.channel)
        res["compare"] = diff_series(series, other)
    elif a.compare_video:
        dur = (a.end - a.start) if a.end is not None else None
        other_end = (a.compare_start + dur) if dur is not None else None
        other = series_from_video(a.compare_video, a.compare_start, other_end, a.roi, a.fps, a.metric)
        res["compare"] = diff_series(series, other)

    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
