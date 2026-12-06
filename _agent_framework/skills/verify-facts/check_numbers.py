import csv
import re
import sys
from pathlib import Path

FRAMEWORK_FOLDER = Path(__file__).resolve().parents[2]
PROJECT_FOLDER = FRAMEWORK_FOLDER.parent
CITATION = re.compile(r"\(source:\s*(results/[\w.]+\.csv),\s*([^,]+),\s*([\w]+)\)")
NUMBER = re.compile(r"-?\d+(?:\.\d+)?")


def load_rows(relative_path, cache):
    if relative_path not in cache:
        with open(PROJECT_FOLDER / relative_path, newline="", encoding="utf-8") as csv_file:
            cache[relative_path] = list(csv.DictReader(csv_file))
    return cache[relative_path]


def find_row(rows, key_parts):
    matches = [row for row in rows if all(part in row.values() for part in key_parts)]
    return matches[0] if len(matches) == 1 else (None if not matches else "ambiguous")


def same_number(claimed, actual):
    decimals = len(claimed.split(".")[1]) if "." in claimed else 0
    try:
        return round(float(actual), decimals) == round(float(claimed), decimals)
    except ValueError:
        return False


def check_file(path, cache):
    findings = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        for match in CITATION.finditer(line):
            source_file, key_text, column = match.groups()
            before = line[: match.start()]
            numbers = NUMBER.findall(before)
            key_parts = [part.strip() for part in key_text.split("/")]
            try:
                rows = load_rows(source_file, cache)
            except FileNotFoundError:
                findings.append((path.name, line_number, "UNSOURCED", f"{source_file} not found"))
                continue
            row = find_row(rows, key_parts)
            if row is None or row == "ambiguous" or column not in row:
                problem = "no unique row" if row in (None, "ambiguous") else f"no column {column}"
                findings.append((path.name, line_number, "UNSOURCED", f"{key_text}: {problem}"))
                continue
            actual = row[column]
            if any(same_number(number, actual) for number in numbers[-3:]):
                findings.append((path.name, line_number, "MATCH", f"{key_text} {column} = {actual}"))
            else:
                findings.append((path.name, line_number, "MISMATCH", f"{key_text} {column}: source says {actual}, text has {numbers[-3:]}"))
    return findings


def main():
    cache = {}
    outline_paths = sorted((FRAMEWORK_FOLDER / "outputs").glob("Task*.md"))
    findings = [finding for path in outline_paths for finding in check_file(path, cache)]
    for status in ("MATCH", "MISMATCH", "UNSOURCED"):
        print(f"{status}: {sum(finding[2] == status for finding in findings)}")
    for file_name, line_number, status, detail in findings:
        if status != "MATCH":
            print(f"{status} {file_name}:{line_number} {detail}")
    if any(finding[2] != "MATCH" for finding in findings):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
