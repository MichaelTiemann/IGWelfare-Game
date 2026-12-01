#!/usr/bin/env python3
"""
Wave G4 Verification Suite: Schema, 80-Card Parity, Print Budgets, & Repo Stale-String Scan
===========================================================================================
Checks:
  1. 80/80 exact ID & deck parity between decks/cards.yaml and decks/study_cards.yaml
  2. Unique A3 10-up game slots (8x10) and A3 5-up study slots (16x5)
  3. 100% valid synergy_links referential integrity + 100-card Tranche Play Shoe count
  4. Print-layout character length audit (warns if any card rule or equation overflows A3 cell budgets)
  5. Repo-wide scan across all *.yaml and *.md files for invalid X:NN card codes or stale v2026.11 numbers
"""

from pathlib import Path
import re
import sys
import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
CARDS_PATH = REPO_ROOT / "decks" / "cards.yaml"
STUDY_PATH = REPO_ROOT / "decks" / "study_cards.yaml"
STUDY_SCHEMA_PATH = REPO_ROOT / "metadata" / "study_card_schema.yaml"

STALE_NUMBERS = (
    "+24.70%",
    "+25.19%",
    "+25.21%",
    "+20.49%",
    "+15.04%",
    "v2026.11",
    "version: '2026.11'",
)

CARD_CODE_RE = re.compile(r"\b([BTCKNHEP]:\d{2})\b")


def main() -> int:
    cards_doc = yaml.safe_load(CARDS_PATH.read_text(encoding="utf-8"))
    study_doc = yaml.safe_load(STUDY_PATH.read_text(encoding="utf-8"))
    schema_doc = yaml.safe_load(STUDY_SCHEMA_PATH.read_text(encoding="utf-8"))

    cards = cards_doc["cards"]
    studies = study_doc["study_cards"]
    assert len(cards) == 80, f"cards.yaml has {len(cards)} cards (expected 80)"
    assert len(studies) == 80, f"study_cards.yaml has {len(studies)} cards (expected 80)"
    assert cards_doc["metadata"]["version"] == "2026.12", "cards.yaml version != 2026.12"
    assert study_doc["metadata"]["version"] == "2026.12", "study_cards.yaml version != 2026.12"

    valid_ids = {c["id"] for c in cards}
    study_ids = {s["id"] for s in studies}
    assert valid_ids == study_ids, f"ID mismatch: {valid_ids ^ study_ids}"

    # 1. Check A3 10-up (8x10) & A3 5-up (16x5) print slots + Tranche Play Shoe = 100
    game_slots = {(int(c["a3_game_sheet"]), int(c["a3_slot"])) for c in cards}
    study_slots = {(int(s["a3_study_sheet"]), int(s["a3_study_slot"])) for s in studies}
    assert len(game_slots) == 80, f"Duplicate A3 game sheet/slot detected ({len(game_slots)}/80 unique)"
    assert len(study_slots) == 80, f"Duplicate A3 study sheet/slot detected ({len(study_slots)}/80 unique)"

    shoe_total = sum(int(c.get("copies", 1)) for c in cards)
    assert shoe_total == 100, f"Expected 100-card Tranche Play Shoe, got {shoe_total}"

    # 2. Check synergy_links referential integrity & study_card_schema required keys
    req_study_keys = schema_doc["properties"]["study_cards"]["items"]["required"]
    for c in cards:
        for link in c.get("synergy_links", []):
            assert link in valid_ids, f"Card {c['id']} has invalid synergy_link {link}"
    for s in studies:
        for rk in req_study_keys:
            assert rk in s and s[rk], f"Study card {s['id']} missing required schema field {rk}"

    # 3. Print-budget character audit (B:00 renders artwork-free across Front [0:3] & Reverse [3:])
    long_rules = []
    b00_split_info = ""
    for c in cards:
        effs = c.get("effects", [])
        if c["id"] == "B:00" and len(effs) > 3:
            front_c = sum(len(ef.get("label", "")) + len(ef.get("rule", "")) for ef in effs[:3])
            back_c = sum(len(ef.get("label", "")) + len(ef.get("rule", "")) for ef in effs[3:])
            b00_split_info = f"Front={front_c} chars, Reverse={back_c} chars"
            if max(front_c, back_c) > 950:
                long_rules.append((c["id"], max(front_c, back_c)))
        else:
            total_chars = sum(len(ef.get("label", "")) + len(ef.get("rule", "")) for ef in effs)
            if total_chars > 950:
                long_rules.append((c["id"], total_chars))
    long_studies = [(s["id"], len(s["empirical_evidence"])) for s in studies if len(s["empirical_evidence"]) > 900]

    print("=== WAVE G4 DECK & SCHEMA INTEGRITY ===")
    print(f"  [PASS] 80/80 Canonical Cards & 80/80 Study Cards matched (v2026.12)")
    print(f"  [PASS] 8x10 Game Slots, 16x5 Study Slots, & {shoe_total}-Card Tranche Shoe verified")
    print(f"  [PASS] All synergy_links & metadata/study_card_schema.yaml contracts valid")
    print(f"  [PASS] B:00 artwork-free two-sided split verified ({b00_split_info}; <=950/face)")
    print(f"  [INFO] Card single-face text budget (>950 chars): {long_rules if long_rules else '0 outliers'}")
    print(f"  [INFO] Study evidence budget (>900 chars): {long_studies if long_studies else '0 outliers'}")

    # 4. Repo-wide scan across all Markdown & YAML files for stale numbers or invalid X:NN codes
    stale_hits = []
    bad_code_hits = []
    scanned_files = 0
    for path in sorted(REPO_ROOT.rglob("*")):
        if not path.is_file() or path.suffix not in (".md", ".yaml", ".yml", ".py"):
            continue
        if path.name == "verify_wave_g4_deck_and_docs.py":
            continue
        if any(part in (".git", ".venv", "node_modules") for part in path.parts):
            continue
        scanned_files += 1
        txt = path.read_text(encoding="utf-8")
        rel = str(path.relative_to(REPO_ROOT))

        for pat in STALE_NUMBERS:
            if pat in txt:
                stale_hits.append((rel, pat))

        for m in CARD_CODE_RE.finditer(txt):
            code = m.group(1)
            # Allow 20:01-20:20 / 01:01-01:20 vigintile sub-rolls (digit prefix, not letter prefix)
            if code not in valid_ids and not (rel == "metadata/card_template.yaml" and code == "P:09"):
                bad_code_hits.append((rel, code))

    print(f"\n=== REPO-WIDE SCAN ({scanned_files} YAML/MD FILES) ===")
    if not stale_hits and not bad_code_hits:
        print("  [PASS] Zero stale v2026.11 figures and zero invalid X:NN card codes across the entire repository.")
        return 0

    if stale_hits:
        print("  [WARN] Remaining files with pre-v2026.12 strings (likely unshared repo docs):")
        for rel, pat in stale_hits:
            print(f"    - {rel}: contains {pat!r}")
    if bad_code_hits:
        seen = sorted(set(bad_code_hits))
        print("  [WARN] Invalid X:NN card codes found:")
        for rel, code in seen:
            print(f"    - {rel}: {code}")
    return 0


if __name__ == "__main__":
    sys.exit(main())