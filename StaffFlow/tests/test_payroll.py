import unittest
from pathlib import Path


from staffflow.payroll import InvalidExport, MAX_FILE_BYTES, reconcile

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
HEADER = b"employee_id,pay_period,deduction_pence\n"


def export(*rows):
    return HEADER + "\n".join(rows).encode("utf-8")


def entry(employee="001", period="2026-11", amount=1200):
    return f"{employee},{period},{amount}"


class Rules(unittest.TestCase):
    def test_employees_swapped_with_equal_company_totals(self):
        result = reconcile((EXAMPLES / "expected.csv").read_bytes(),
                           (EXAMPLES / "payroll.csv").read_bytes())
        self.assertEqual((result["expected_total_pence"], result["recorded_total_pence"]), (6000, 6000))
        self.assertEqual(result["review_count"], 2)
        self.assertEqual([(r["employee_id"], r["issues"]) for r in result["rows"]],
                         [("ALICE", ["Amount mismatch"]), ("BEN", ["Amount mismatch"])])

    def test_corrected_payroll(self):
        result = reconcile((EXAMPLES / "expected.csv").read_bytes(),
                           (EXAMPLES / "corrected.csv").read_bytes())
        self.assertEqual(len(result["rows"]), 2)
        self.assertEqual(result["review_count"], 0)

    def test_month_is_part_of_the_key(self):
        rows = reconcile(export(entry()), export(entry(period="2026-12")))["rows"]
        self.assertEqual([row["issues"] for row in rows], [["Missing from payroll"], ["Unexpected in payroll"]])

    def test_zero_deduction_and_absent_employee_are_different(self):
        row = reconcile(export(entry(amount=0)), HEADER)["rows"][0]
        self.assertEqual((row["expected_pence"], row["recorded_pence"], row["issues"]), ([0], [], ["Missing from payroll"]))

    def test_employee_id_preserves_leading_zeroes(self):
        rows = reconcile(export(entry("001")), export(entry("1")))["rows"]
        self.assertEqual([row["employee_id"] for row in rows], ["001", "1"])
        self.assertTrue(all(row["issues"] for row in rows))

    def test_duplicates_on_both_sides_remain_visible(self):
        duplicates = export(entry(amount=10), entry(amount=15))
        report = reconcile(duplicates, duplicates)
        self.assertEqual(report["rows"][0]["issues"], ["Duplicate expected rows", "Duplicate payroll rows"])
        self.assertEqual(report["rows"][0]["recorded_pence"], [10, 15])
        self.assertEqual(report["recorded_total_pence"], 25)
        self.assertEqual(report["review_count"], 1)

    def test_split_payroll_rows_are_flagged_even_if_they_sum_correctly(self):
        row = reconcile(export(entry(amount=100)), export(entry(amount=40), entry(amount=60)))["rows"][0]
        self.assertEqual(row["issues"], ["Duplicate payroll rows"])

    def test_header_only_files(self):
        self.assertEqual(reconcile(HEADER, HEADER)["rows"], [])

    def test_row_order_and_header_order(self):
        left = export(entry("B"), entry("A"))
        right = b"pay_period,deduction_pence,employee_id\n2026-11,1200,A\n2026-11,1200,B"
        self.assertEqual(reconcile(left, right)["review_count"], 0)

    def test_utf8_bom_crlf_quoted_id(self):
        right = b'\xef\xbb\xbfemployee_id,pay_period,deduction_pence\r\n"A,1",2026-11,12\r\n'
        row = reconcile(right, right)["rows"][0]
        self.assertEqual((row["employee_id"], row["issues"]), ("A,1", []))

    def test_invalid_rows_have_source_and_line_number(self):
        for bad in (entry(amount="-1"), entry(amount="3.50"), entry(amount="1e2"),
                    entry(amount="1000000000"), entry(employee=" "), entry(period="2026-13"),
                    entry(period="0000-01"), entry() + ",spare", '"unterminated'):
            with self.subTest(bad=bad), self.assertRaisesRegex(InvalidExport, "Payroll export, line 2"):
                reconcile(HEADER, export(bad))

    def test_invalid_files(self):
        for bad in (b"", b"employee_id,employee_id,deduction_pence", b"\xff", b"x" * (MAX_FILE_BYTES + 1)):
            with self.subTest(size=len(bad)), self.assertRaisesRegex(InvalidExport, "Expected deductions"):
                reconcile(bad, HEADER)

    def test_row_limit(self):
        with self.assertRaisesRegex(InvalidExport, "row limit"):
            reconcile(export(*([entry()] * 10_001)), HEADER)

