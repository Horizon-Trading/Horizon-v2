"""Every served field must have a rights entry before it can reach a screen."""
from pathlib import Path
import re
import unittest

from src import domain


class DisplayRightsTests(unittest.TestCase):
    def test_every_served_column_is_in_the_inventory(self):
        text = (Path(__file__).resolve().parents[3] / "docs" / "display-rights.md").read_text(encoding="utf-8")
        listed = set()
        for line in text.splitlines():
            cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
            # Field tables have one name cell and one status for each of six uses.
            if len(cells) == 7 and cells[0].startswith("`"):
                self.assertTrue(set(cells[1:]) <= {"Pending", "Own", "Never", "Unused"}, line)
                listed.update(re.findall(r"`(\w+)`", cells[0]))
        served = set()
        for name, columns in vars(domain).items():
            if name.endswith("_COLUMNS"):
                served.update(re.findall(r"\w+", re.sub(r"\w+:\w+(!\w+)?\(", "", columns)))
        self.assertEqual(served - listed, set())


if __name__ == "__main__":
    unittest.main()
