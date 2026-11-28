import csv
import io
import re
from collections import defaultdict
from datetime import date

FIELDS = ("employee_id", "pay_period", "deduction_pence")
MAX_FILE_BYTES = 1_000_000
MAX_ROWS = 10_000
MAX_AMOUNT = 999_999_999
PERIOD = re.compile(r"[0-9]{4}-(0[1-9]|1[0-2])")


class InvalidExport(ValueError):
    """A file cannot be reconciled reliably."""


def parse_export(raw: bytes, label: str) -> dict[tuple[str, str], list[int]]:
    if len(raw) > MAX_FILE_BYTES:
        raise InvalidExport(f"{label} exceeds the 1 MB file limit.")
    try:
        data = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise InvalidExport(f"{label} must be a UTF-8 CSV file.") from exc

    reader = csv.reader(io.StringIO(data, newline=""), strict=True)
    groups = defaultdict(list)
    try:
        header = [cell.strip() for cell in next(reader, [])]
        if sorted(header) != sorted(FIELDS):
            raise InvalidExport(f"{label} needs exactly these columns: {', '.join(FIELDS)}.")
        count = 0
        for cells in reader:
            if not cells:
                continue
            count += 1
            where = f"{label}, line {reader.line_num}"
            if count > MAX_ROWS:
                raise InvalidExport(f"{label} exceeds the {MAX_ROWS:,}-row limit.")
            if len(cells) != len(header):
                raise InvalidExport(f"{where}: expected {len(header)} values.")
            row = dict(zip(header, (cell.strip() for cell in cells)))
            employee = row["employee_id"]
            if not employee or len(employee) > 80 or not employee.isprintable():
                raise InvalidExport(f"{where}: supply an employee ID of 1 to 80 printable characters.")
            period = row["pay_period"]
            if not PERIOD.fullmatch(period) or int(period[:4]) < date.min.year:
                raise InvalidExport(f"{where}: use a monthly pay period such as 2026-11.")
            amount = row["deduction_pence"]
            if not re.fullmatch(r"[0-9]{1,9}", amount):
                raise InvalidExport(f"{where}: deduction_pence must be 0 to {MAX_AMOUNT:,} whole pence.")
            groups[employee, period].append(int(amount))
    except csv.Error as exc:
        raise InvalidExport(f"{label}, line {reader.line_num}: invalid CSV ({exc}).") from exc
    return groups


def reconcile(expected_csv: bytes, recorded_csv: bytes) -> dict:
    expected = parse_export(expected_csv, "Expected deductions")
    recorded = parse_export(recorded_csv, "Payroll export")
    rows = []
    for employee, period in sorted(expected.keys() | recorded.keys()):
        left = expected.get((employee, period), [])
        right = recorded.get((employee, period), [])
        issues = []
        if not left:
            issues.append("Unexpected in payroll")
        if not right:
            issues.append("Missing from payroll")
        if len(left) > 1:
            issues.append("Duplicate expected rows")
        if len(right) > 1:
            issues.append("Duplicate payroll rows")
        if len(left) == len(right) == 1 and left[0] != right[0]:
            issues.append("Amount mismatch")
        rows.append({
            "employee_id": employee,
            "pay_period": period,
            "expected_pence": left,
            "recorded_pence": right,
            "issues": issues,
        })
    return {
        "expected_total_pence": sum(sum(amounts) for amounts in expected.values()),
        "recorded_total_pence": sum(sum(amounts) for amounts in recorded.values()),
        "review_count": sum(bool(row["issues"]) for row in rows),
        "rows": rows,
    }
