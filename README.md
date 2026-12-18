# AWS re/Start – Student Grading Reports

A small Python tool that turns the grades export from the **AWS re/Start Portal** into **one individual report per student**.
Each report lists everything the student has completed (KCs, Labs, Activities and other scored items), everything they missed, and their overall final score, so you can send each student a quick overview of their progress.

> [!WARNING]
> **Reports contain personal grading data. Never share them publicly** (no group channels, no public repos, no shared drives).
> Send each report **only to the student it belongs to, via direct message (DM) on Discord**.

---

## Requirements

- Python **3.8 or newer** (no extra packages needed, only the standard library)
- A grades export (`.csv`) from the AWS re/Start Portal

Check your Python version:

```bash
python3 --version
```

---

## Step-by-step guide

### 1. Download the current grades from the AWS re/Start Portal

1. Log in to the **AWS re/Start Portal** and open your class.
2. Go to **Grades**.
3. *(Optional, but recommended)* **Filter by module** so the export only contains the module(s) you want to report on. This keeps the reports short and focused.
4. Click **Export** and download the grades as a **`.csv` file**
   (e.g. `2026-10-05T1143_Grades-DEHAM38.csv`).

> [!TIP]
> Always export a **fresh** file right before creating the reports, so the students get their current status.

### 2. Place the CSV next to the program

Copy the downloaded `.csv` file into the **same directory** as `generate_student_reports.py`:

```
GradingPythonTool/
├── generate_student_reports.py
└── 2026-10-05T1143_Grades-DEHAM38.csv   ← your export
```

### 3. Run the program

Open a terminal in that directory and run:

```bash
python3 generate_student_reports.py <GRADES_FILE>.csv
```

Example:

```bash
python3 generate_student_reports.py 2026-10-05T1143_Grades-DEHAM38.csv
```

> On Windows, use `python` or `py` instead of `python3` if `python3` is not available.

The program asks who is creating the report:

```
Who is creating the report? (AWS Instructor name): Jane Instructor
```

The name is used to sign every report at the end ("Best regards, **Jane Instructor**, AWS re/Start Instructor").

When it finishes, you will see something like:

```
   Doe, Jane                                   80.31 %
!! Roe, Richard                                65.10 %

Created 18 student report(s) in student_reports.
```

#### Optional: choose a different output folder

```bash
python3 generate_student_reports.py <GRADES_FILE>.csv -o reports_module_3
```

| Option | Description | Default |
| --- | --- | --- |
| `<GRADES_FILE>.csv` | Path to the exported grades CSV (required) | – |
| `-o`, `--output-directory` | Folder where the reports are written | `student_reports` |
| `-i`, `--instructor` | Name of the AWS Instructor who signs the reports (skips the question) | asked when the program runs |
| `--include-test-student` | Also create a report for the *Test Student* account (normally skipped) | off |

### 4. Share the reports – individually!

The program creates one Markdown file per student in the `student_reports/` folder, named `<Last>_<First>_<StudentID>.md`.

Send each file **only to the matching student via Discord DM**. 🔒

---

## What a report contains

> [!TIP]
> See [examples/Student_Test_000000.md](examples/Student_Test_000000.md) for a complete sample report. It's built from the fake data in [examples/sample_grades.csv](examples/sample_grades.csv):
>
> ```bash
> python3 generate_student_reports.py examples/sample_grades.csv -o examples -i "Sample Instructor" --include-test-student
> ```

Every item with points in the export is included: **Knowledge Checks (KC)**, **Labs**, **Activities** and **other scored items** (Portfolio, SimuLearn, Attendance, ...). Items worth 0 points are ignored.

Each report includes:

- **Student name, ID and section**
- **Overview**: completed / missing items and points per category
- **❌ Missing**: one table with every item that is not scored – not scored means missing
- **✅ Completed**: one table per category with score and status
- **🎯 Overall Final Score**: the portal's *Final Score* (missing items count as 0), the *Current Score* (graded items only) and whether the student is above 70 %
- A note about the **AWS graduation requirements** (at least 70 % and all items completed)
- A **signature** with the name of the AWS Instructor who created the report

Example (shortened):

```markdown
# Grading Report: Jane Doe

## Overview

| Category | Completed | Missing | Points | Score |
| --- | ---: | ---: | ---: | ---: |
| Knowledge Checks (KC) | 82 / 96 | 14 | 8180 / 9600 | 85.21 % |
| Labs | 58 / 59 | 1 | 58 / 59 | 98.31 % |

## ❌ Missing (2)

| # | Category | Item | Points possible |
| ---: | --- | --- | ---: |
| 1 | KC | Cloud Economics | 100 |
| 2 | Lab | [AI] Lab- Amazon SageMaker - Training a machine-learning model | 1 |

## 🎯 Overall Final Score

| | Score |
| --- | ---: |
| **Final Score** (missing items count as 0) | **80.31 %** |
```

When it runs, the program also prints every student's Final Score; students below 70 % are marked with `!!`.

The program automatically skips the *Points Possible* row and the *Test Student* account.

---

## Privacy & data protection

- `*.csv` exports and the `student_reports/` folder are listed in `.gitignore`, so they are **not committed** to Git. Keep it that way.
- Do **not** upload exports or reports anywhere public.
- Share reports **only one-to-one via Discord DM**.
- Delete old exports and reports when you no longer need them.

---

## Troubleshooting

| Problem | Solution |
| --- | --- |
| `error: the following arguments are required: input_csv` | Add the CSV filename to the command (see step 3). |
| `FileNotFoundError` | Check that the CSV is in the same folder and the filename is spelled correctly. |
| `The CSV file contains no scored items (KC, Lab, ...).` | The export (or your module filter) contains no items with points. Export again with a different filter. |
| `The CSV file has no 'Points Possible' row.` | Use the unmodified CSV export from the portal. |
| `python3: command not found` (Windows) | Use `python` or `py` instead. |
