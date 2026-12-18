"""Create one Markdown grading report per student from an AWS re/Start (Canvas) grades CSV.

Every gradable item in the export (Knowledge Checks, Labs, Activities and other
scored items such as Portfolio or Attendance) is listed as completed or missing,
followed by the overall final score and the AWS graduation note.
"""

from __future__ import annotations

import argparse
import csv
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path

PASS_THRESHOLD = 70.0

# Order in which categories appear in the report.
CATEGORIES = ("KC", "Lab", "Activity", "Other")
CATEGORY_TITLES = {
    "KC": "Knowledge Checks (KC)",
    "Lab": "Labs",
    "Activity": "Activities",
    "Other": "Other Scored Items",
}

ITEM_COLUMN = re.compile(r"\(\d+\)\s*$")  # gradable items end with their Canvas ID, e.g. "(664297)"
EXCUSED_VALUES = {"ex", "excused"}

# Items left out of the reports entirely (matched by their display name, case-insensitive).
EXCLUDED_ITEMS = {
    "graduated",
    "leadership principles | learn and be curious",
    "roll call attendance",
}


@dataclass
class Item:
    column: str
    name: str
    category: str
    points_possible: float


@dataclass
class Result:
    item: Item
    raw: str

    @property
    def score(self) -> float | None:
        return parse_number(self.raw)

    @property
    def is_missing(self) -> bool:
        """No grade = not scored = missing."""
        return not self.raw

    @property
    def is_excused(self) -> bool:
        return self.raw.casefold() in EXCUSED_VALUES


# --------------------------------------------------------------------------- helpers


def parse_number(value: str | None) -> float | None:
    try:
        return float(value.strip()) if value and value.strip() else None
    except ValueError:
        return None


def fmt_number(value: float) -> str:
    """100.0 -> '100', 80.5 -> '80.5'."""
    return f"{value:.2f}".rstrip("0").rstrip(".")


def fmt_percent(value: float | None) -> str:
    return "–" if value is None else f"{value:.2f} %"


def md_escape(text: str) -> str:
    return text.replace("|", r"\|")


def categorize(column: str) -> str:
    if re.match(r"KC\s*[-–]", column):
        return "KC"
    if re.search(r"\]-Lab\b", column):
        return "Lab"
    if re.search(r"\]-Activity\b", column) or column.startswith("Activity"):
        return "Activity"
    return "Other"


def display_name(column: str, category: str) -> str:
    """'225-[LX]-Lab - Linux Command Line (664204)' -> '[LX] Lab - Linux Command Line'."""
    name = ITEM_COLUMN.sub("", column)
    name = re.sub(r"^\d+-", "", name)  # leading sort number
    name = name.replace("]-", "] ")
    if category == "KC":
        name = re.sub(r"^KC\s*[-–]\s*", "", name)
    return re.sub(r"\s+", " ", name).strip()


def is_skipped_row(student: str, include_test_student: bool = False) -> bool:
    normalized = re.sub(r"\s+", " ", student.casefold()).strip()
    if not normalized or normalized == "points possible":
        return True
    return not include_test_student and normalized in {"test student", "student, test"}


def safe_filename(student_name: str, student_id: str) -> str:
    base = re.sub(r"[^\w.-]+", "_", student_name, flags=re.UNICODE).strip("._")
    return f"{base or 'student'}_{student_id or 'unknown'}.md"


def readable_name(student: str) -> str:
    """'Doe, Jane' -> 'Jane Doe'."""
    if "," in student:
        last, first = (part.strip() for part in student.split(",", 1))
        return f"{first} {last}".strip()
    return student


def read_csv_rows(path: Path) -> list[list[str]]:
    for encoding in ("utf-8-sig", "cp1252"):
        try:
            with path.open("r", encoding=encoding, newline="") as handle:
                return list(csv.reader(handle))
        except UnicodeDecodeError:
            continue
    raise ValueError(f"Could not decode {path} (tried UTF-8 and Windows-1252).")


# --------------------------------------------------------------------------- parsing


def find_items(header: list[str], points_row: list[str]) -> list[Item]:
    """Every column that is a gradable item with more than 0 possible points."""
    items = []
    for index, column in enumerate(header):
        if not ITEM_COLUMN.search(column):
            continue
        possible = parse_number(points_row[index] if index < len(points_row) else "")
        if not possible or possible <= 0:
            continue  # ungraded / informational items cannot be scored
        category = categorize(column)
        name = display_name(column, category)
        if name.casefold() in EXCLUDED_ITEMS:
            continue
        items.append(Item(column, name, category, possible))
    return items


def load_gradebook(
    path: Path, include_test_student: bool = False
) -> tuple[list[Item], list[dict[str, str]]]:
    rows = read_csv_rows(path)
    if not rows:
        raise ValueError("The CSV file is empty.")
    header = [cell.strip() for cell in rows[0]]

    points_row = next(
        (row for row in rows[1:] if row and row[0].strip().casefold() == "points possible"),
        None,
    )
    if points_row is None:
        raise ValueError("The CSV file has no 'Points Possible' row.")

    items = find_items(header, points_row)
    if not items:
        raise ValueError("The CSV file contains no scored items (KC, Lab, ...).")

    students = []
    for row in rows[1:]:
        record = dict(zip(header, (cell.strip() for cell in row)))
        if not is_skipped_row(record.get("Student", ""), include_test_student):
            students.append(record)
    return items, students


# --------------------------------------------------------------------------- report


def category_summary(results: list[Result]) -> tuple[int, int, float, float]:
    """(completed, missing, points earned, points possible) – excused items are ignored."""
    counted = [r for r in results if not r.is_excused]
    completed = sum(1 for r in counted if not r.is_missing)
    earned = sum(r.score or 0.0 for r in counted)
    possible = sum(r.item.points_possible for r in counted)
    return completed, len(counted) - completed, earned, possible


def status_of(result: Result) -> str:
    if result.is_missing:
        return "❌ Missing"
    if result.is_excused:
        return "➖ Excused"
    if result.score == 0:
        return "⚠️ 0 points"
    return "✅ Completed"


def score_cell(result: Result) -> str:
    possible = fmt_number(result.item.points_possible)
    if result.score is None:
        return f"{md_escape(result.raw) or '–'} / {possible}"
    return f"{fmt_number(result.score)} / {possible}"


def build_report(
    student: dict[str, str], items: list[Item], instructor: str
) -> tuple[str, float | None]:
    results = [Result(item, student.get(item.column, "")) for item in items]
    by_category = {c: [r for r in results if r.item.category == c] for c in CATEGORIES}
    by_category = {c: rs for c, rs in by_category.items() if rs}

    # Overall score: prefer the portal's own calculation, fall back to our own.
    _, _, total_earned, total_possible = category_summary(results)
    computed_final = 100 * total_earned / total_possible if total_possible else None
    final_score = parse_number(student.get("Final Score"))
    final_source = "AWS re/Start Portal"
    if final_score is None:
        final_score, final_source = computed_final, "calculated from all scored items"
    current_score = parse_number(student.get("Current Score"))
    verdict = (
        "–"
        if final_score is None
        else ("✅ Above 70 %" if final_score >= PASS_THRESHOLD else "⚠️ Below 70 %")
    )

    name = student.get("Student", "Unknown")
    lines = [
        f"# Grading Report: {readable_name(name)}",
        "",
        "> ⚠️ **IMPORTANT – AWS Graduation Requirements**",
        ">",
        "> 1. **Reach a final score of at least 70%.** Please aim higher to be on the safe "
        "side: we don't know exactly how AWS calculates the final grade, and attendance and "
        "other factors count too. The score in this report is a helpful guide, not a guarantee.",
        "> 2. **Complete ALL activities, assessments, labs and knowledge checks (KCs).** "
        "Everything listed under \"❌ Missing\" below still needs to be done.",
        "",
        f"## 🎯 Final Score: {fmt_percent(final_score)} – {verdict}",
        "",
        f"- **Student ID:** {student.get('ID') or 'Unknown'}",
        f"- **Section:** {student.get('Section') or 'Unknown'}",
        f"- **Report date:** {date.today():%Y-%m-%d}",
        "",
        "## Overview",
        "",
        "| Category | Completed | Missing | Points | Score |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    for category, cat_results in by_category.items():
        done, missing, earned, possible = category_summary(cat_results)
        lines.append(
            f"| {CATEGORY_TITLES[category]} | {done} / {done + missing} | {missing} "
            f"| {fmt_number(earned)} / {fmt_number(possible)} "
            f"| {fmt_percent(100 * earned / possible if possible else None)} |"
        )
    done, missing, _, _ = category_summary(results)
    lines.append(
        f"| **Total** | **{done} / {done + missing}** | **{missing}** "
        f"| **{fmt_number(total_earned)} / {fmt_number(total_possible)}** "
        f"| **{fmt_percent(computed_final)}** |"
    )
    lines += [
        "",
        "_The total above is a plain sum of points. The official Final Score "
        "(see the end of this report) is weighted by the AWS re/Start Portal._",
    ]

    # Missing items
    missing_results = [r for r in results if r.is_missing]
    lines += ["", f"## ❌ Missing ({len(missing_results)})", ""]
    if missing_results:
        lines += ["| # | Category | Item | Points possible |", "| ---: | --- | --- | ---: |"]
        lines += [
            f"| {i} | {r.item.category} | {md_escape(r.item.name)} "
            f"| {fmt_number(r.item.points_possible)} |"
            for i, r in enumerate(missing_results, 1)
        ]
    else:
        lines.append("Nothing missing – everything has been completed. 🎉")

    # Completed items, one table per category
    lines += ["", "## ✅ Completed"]
    for category, cat_results in by_category.items():
        completed = [r for r in cat_results if not r.is_missing]
        done, missing, _, _ = category_summary(cat_results)
        lines += ["", f"### {CATEGORY_TITLES[category]} ({done} / {done + missing})", ""]
        if not completed:
            lines.append("_None completed yet._")
            continue
        lines += ["| # | Item | Score | Status |", "| ---: | --- | ---: | --- |"]
        lines += [
            f"| {i} | {md_escape(r.item.name)} | {score_cell(r)} | {status_of(r)} |"
            for i, r in enumerate(completed, 1)
        ]

    # Final score
    lines += [
        "",
        "## 🎯 Overall Final Score",
        "",
        "| | Score |",
        "| --- | ---: |",
        f"| **Final Score** (missing items count as 0) | **{fmt_percent(final_score)}** |",
        f"| Current Score (only graded items) | {fmt_percent(current_score)} |",
        f"| Status | {verdict} |",
        "",
        f"_Final Score source: {final_source}._",
        "",
        "---",
        "",
        "Best regards,",
        "",
        f"**{instructor}**  ",
        "AWS re/Start Instructor",
        "",
    ]
    return "\n".join(lines), final_score


def generate_reports(
    input_csv: Path,
    output_directory: Path,
    instructor: str,
    include_test_student: bool = False,
) -> list[tuple[str, float | None]]:
    items, students = load_gradebook(input_csv, include_test_student)
    output_directory.mkdir(parents=True, exist_ok=True)
    summary = []
    for student in students:
        report, final_score = build_report(student, items, instructor)
        path = output_directory / safe_filename(student.get("Student", ""), student.get("ID", ""))
        path.write_text(report, encoding="utf-8")
        summary.append((student.get("Student", "Unknown"), final_score))
    return summary


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate one Markdown grading report per student from a grades CSV."
    )
    parser.add_argument("input_csv", type=Path, help="Path to the grades CSV export.")
    parser.add_argument(
        "-o",
        "--output-directory",
        type=Path,
        default=Path("student_reports"),
        help="Directory for generated reports (default: student_reports).",
    )
    parser.add_argument(
        "-i",
        "--instructor",
        help="Name of the AWS Instructor who signs the reports (asked for if omitted).",
    )
    parser.add_argument(
        "--include-test-student",
        action="store_true",
        help="Also create a report for the 'Test Student' account (skipped by default).",
    )
    return parser.parse_args()


def ask_instructor() -> str:
    """Ask who is creating the reports until a name is entered."""
    while True:
        try:
            name = input("Who is creating the report? (AWS Instructor name): ").strip()
        except EOFError:
            raise SystemExit(
                "No instructor name given. Use --instructor \"Your Name\" when running "
                "without a terminal."
            ) from None
        if name:
            return name
        print("Please enter a name.")


def main() -> None:
    args = parse_args()
    instructor = (args.instructor or "").strip() or ask_instructor()
    summary = generate_reports(
        args.input_csv, args.output_directory, instructor, args.include_test_student
    )
    for name, score in summary:
        flag = "  " if score is not None and score >= PASS_THRESHOLD else "!!"
        print(f"{flag} {name:<40} {fmt_percent(score):>10}")
    print(f"\nCreated {len(summary)} student report(s) in {args.output_directory}.")


if __name__ == "__main__":
    main()
