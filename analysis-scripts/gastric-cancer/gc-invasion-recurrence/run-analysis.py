"""Validate a local recurrence cohort and write an internal aggregate QC summary."""

import argparse
from collections import Counter
import csv
import json
from pathlib import Path
import re
import sys
from typing import NamedTuple


INPUT_COLUMNS = (
    "study_id",
    "pni",
    "lyi",
    "vi",
    "followup_days",
    "event_type",
    "first_recurrence_pattern",
)
INVASION_FIELDS = INPUT_COLUMNS[1:4]
INVASION_CODES = {
    "0": "negative",
    "1": "positive",
    "8": "not-assessed",
    "9": "cannot-determine",
}
EVENT_CODES = {"0": "censored", "1": "recurrence", "2": "death-before-recurrence"}
RECURRENCE_PATTERNS = (
    "locoregional",
    "peritoneal",
    "hematogenous",
    "distant-nodal",
    "multiple",
    "other",
    "unknown",
)
PHENOTYPES = ("any-positive", "all-negative", "indeterminate")
STUDY_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}")
HORIZON_DAYS = 1095
ANALYSIS_ID = "recurrence-qc-v0.1"


class InputError(ValueError):
    """A validation failure with a message safe to display without row values."""


class Observation(NamedTuple):
    invasion: tuple[str, str, str]
    followup_days: int
    event: str
    pattern: str


def read_cohort(input_file: Path) -> list[Observation]:
    observations = []
    seen_ids = set()
    with input_file.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        if next(reader, None) != list(INPUT_COLUMNS):
            raise InputError("CSV header must match analysis-input-template.csv.")
        for row in reader:
            position = f"CSV line {reader.line_num}"
            if len(row) != len(INPUT_COLUMNS):
                raise InputError(f"{position}: expected seven fields.")
            study_id, pni, lyi, vi, day_text, event, pattern = (
                value.strip() for value in row
            )
            if not STUDY_ID.fullmatch(study_id):
                raise InputError(f"{position}: invalid study_id format.")
            if study_id in seen_ids:
                raise InputError(f"{position}: duplicate study_id.")
            invasion = (pni, lyi, vi)
            if any(code not in INVASION_CODES for code in invasion):
                raise InputError(f"{position}: invalid invasion code.")
            if not (day_text.isascii() and day_text.isdecimal()):
                raise InputError(f"{position}: followup_days must be a non-negative integer.")
            try:
                followup_days = int(day_text)
            except ValueError:
                raise InputError(f"{position}: followup_days is too large.") from None
            if event not in EVENT_CODES:
                raise InputError(f"{position}: invalid event_type.")
            allowed_patterns = RECURRENCE_PATTERNS if event == "1" else ("not-applicable",)
            if pattern not in allowed_patterns:
                raise InputError(f"{position}: first_recurrence_pattern conflicts with event_type.")
            seen_ids.add(study_id)
            observations.append(Observation(invasion, followup_days, event, pattern))
    if not observations:
        raise InputError("CSV contains no observations.")
    return observations


def phenotype(invasion: tuple[str, str, str]) -> str:
    if "1" in invasion:
        return "any-positive"
    if invasion == ("0", "0", "0"):
        return "all-negative"
    return "indeterminate"


def recurrence_risk(
    observations: list[Observation], at_horizon: int
) -> float | None:
    """Use event-free survival immediately before each event day."""
    if at_horizon == 0:
        return None

    by_day = {}
    for row in observations:
        if row.followup_days <= HORIZON_DAYS:
            by_day.setdefault(row.followup_days, Counter())[row.event] += 1

    at_risk = len(observations)
    event_free = 1.0
    risk = 0.0
    for day in sorted(by_day):
        counts = by_day[day]
        risk += event_free * counts["1"] / at_risk
        event_free *= 1 - (counts["1"] + counts["2"]) / at_risk
        # Censoring on this day occurs after events in the risk set.
        at_risk -= sum(counts.values())
    return risk


def summarize(observations: list[Observation]) -> dict:
    groups = {label: [] for label in PHENOTYPES}
    for row in observations:
        groups[phenotype(row.invasion)].append(row)

    group_summaries = {}
    for label, rows in groups.items():
        events = Counter(row.event for row in rows)
        patterns = Counter(row.pattern for row in rows if row.event == "1")
        group_summary = {
            "n": len(rows),
            "event_counts": {name: events[code] for code, name in EVENT_CODES.items()},
            "first_recurrence_pattern_counts": {
                pattern: patterns[pattern] for pattern in RECURRENCE_PATTERNS
            },
        }
        if label != "indeterminate":
            at_horizon = sum(row.followup_days >= HORIZON_DAYS for row in rows)
            group_summary["at_risk_at_start_of_horizon_day"] = at_horizon
            group_summary["unadjusted_recurrence_risk"] = recurrence_risk(rows, at_horizon)
        group_summaries[label] = group_summary

    positive_risk = group_summaries["any-positive"]["unadjusted_recurrence_risk"]
    negative_risk = group_summaries["all-negative"]["unadjusted_recurrence_risk"]
    risk_difference = None
    if positive_risk is not None and negative_risk is not None:
        risk_difference = positive_risk - negative_risk

    invasion_counts = {}
    for index, name in enumerate(INVASION_FIELDS):
        codes = Counter(row.invasion[index] for row in observations)
        invasion_counts[name] = {label: codes[code] for code, label in INVASION_CODES.items()}
    return {
        "analysis_id": ANALYSIS_ID,
        "protocol_version": "0.1",
        "dictionary_version": "0.1",
        "disclosure_status": "internal-qc-pending-review",
        "n": len(observations),
        "horizon_days": HORIZON_DAYS,
        "invasion_counts": invasion_counts,
        "groups": group_summaries,
        "unadjusted_risk_difference_any_positive_minus_all_negative": risk_difference,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path, help="CSV outside the repository")
    parser.add_argument("--output-dir", required=True, type=Path, help="New output directory")
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parents[3]
    try:
        input_file = args.input.resolve()
        output_dir = args.output_dir.resolve()
        if input_file.is_relative_to(repo_root):
            raise InputError("Place the input CSV outside the repository.")
        if output_dir.is_relative_to(repo_root) and not output_dir.is_relative_to(
            repo_root / "outputs" / "generated"
        ):
            raise InputError("Within the repository, use outputs/generated for test output.")

        summary = summarize(read_cohort(input_file))
        output_dir.mkdir(parents=True)
        staging_file = output_dir / "qc-summary.tmp"
        staging_file.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
        staging_file.replace(output_dir / "qc-summary.json")
    except InputError as error:
        parser.exit(2, f"Error: {error}\n")
    except (UnicodeError, csv.Error):
        parser.exit(2, "Error: expected a valid UTF-8 CSV.\n")
    except FileExistsError:
        parser.exit(2, "Error: use a new output directory.\n")
    except OSError:
        parser.exit(2, "Error: could not read the input or write the output.\n")

    print("Wrote qc-summary.json. Internal quality control; disclosure review pending.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
