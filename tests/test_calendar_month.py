import ast
import unittest
from calendar import monthrange
from datetime import datetime
from pathlib import Path

tree = ast.parse((Path(__file__).resolve().parents[1] / "main.py").read_text(encoding="utf-8"))
fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "add_calendar_month")
scope = {"datetime": datetime, "monthrange": monthrange}
exec(compile(ast.Module(body=[fn], type_ignores=[]), "main.py", "exec"), scope)
add_calendar_month = scope["add_calendar_month"]

class CalendarMonthTests(unittest.TestCase):
    def test_month_end(self):
        self.assertEqual(add_calendar_month(datetime(2026, 1, 31)), datetime(2026, 2, 28))
    def test_leap_year(self):
        self.assertEqual(add_calendar_month(datetime(2028, 1, 31)), datetime(2028, 2, 29))
    def test_year_rollover(self):
        self.assertEqual(add_calendar_month(datetime(2026, 12, 31, 12, 30)), datetime(2027, 1, 31, 12, 30))
    def test_regular_month(self):
        self.assertEqual(add_calendar_month(datetime(2026, 4, 15)), datetime(2026, 5, 15))

if __name__ == "__main__":
    unittest.main()
