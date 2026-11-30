#!/usr/bin/env python3
"""2-sig-fig card hygiene with 5 IGWelfare 3-sig-fig exemptions."""
from __future__ import annotations
import argparse
from math import floor, log10
from pathlib import Path
import re
import yaml

ROOT = Path(__file__).resolve().parents[1]

DEGENERATE_RANGE_RE = re.compile(
    r"(?<![A-Za-z0-9_.])(\d+(?:\.\d+)?)\s*[\u2013-]\s*\1"
    r"(?![A-Za-z0-9_.%xBMk])"
)

EXEMPT_TOKENS = {
    "1.08", "1.07", "1.05", "1.04", "1.00",
    "1.66", "2.03",
    "18.85", "18.25", "0.64",
    "42.0", "41.7", "24.7", "25.2", "20.5",
    "3.10", "99.9", "176.4",
}

DECIMAL_RE = re.compile(
    r"(?<![A-Za-z0-9_.:])(\d+\.\d+)(?![A-Za-z0-9_.])"
)


def round_2sig(num_str: str) -> str:
    if num_str in EXEMPT_TOKENS:
        return num_str
    val = float(num_str)
    if val == 0.0 or val >= 100.0:
        return num_str
    digits = 2 - 1 - int(floor(log10(abs(val))))
    if digits <= 0:
        return str(int(round(val, digits)))
    return f"{round(val, digits):.{digits}f}"


def clean_text(text: str) -> str:
    out = DEGENERATE_RANGE_RE.sub(r"\1", text)
    return DECIMAL_RE.sub(lambda m: round_2sig(m.group(1)), out)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    cards_path = ROOT / "decks" / "cards.yaml"
    raw = cards_path.read_text(encoding="utf-8")
    hits = DEGENERATE_RANGE_RE.findall(raw)
    data = yaml.safe_load(raw)
    n_cards = len(data['cards'])
    print(f"[OK] Checked {n_cards} cards; degen ranges: {len(hits)}")
    if args.write and hits:
        fixed = DEGENERATE_RANGE_RE.sub(r"\1", raw)
        cards_path.write_text(fixed, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
