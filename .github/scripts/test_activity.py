import unittest
from datetime import date, timedelta
from xml.etree import ElementTree

from activity import render


class ActivityTest(unittest.TestCase):
    def setUp(self):
        self.last = date(2024, 3, 1)
        self.days = [
            {"date": str(self.last - timedelta(days=i)), "contributionCount": 0}
            for i in reversed(range(365))
        ]
        self.calendar = {"weeks": [{"contributionDays": self.days}], "totalContributions": 0}
        self.data = {"totalCommitContributions": 0, "contributionCalendar": self.calendar}

    def test_empty_year(self):
        svg = ElementTree.fromstring(render(self.data, self.last))
        self.assertEqual(len(svg.findall("{*}rect")), 57)  # background plus 56 days
        self.assertIn("streak of 0 days", svg.find("{*}desc").text)

    def test_full_year_and_recent_window_are_separate(self):
        self.data["totalCommitContributions"] = 2
        for index in (0, 1, 2, -2, -1):
            self.days[index]["contributionCount"] = 4
        self.calendar["totalContributions"] = 20
        svg = render(self.data, self.last)
        self.assertIn("20 contributions, 2 public commits and a longest streak of 3 days", svg)
        self.assertIn("2024-02-29 · 4", svg)
        self.assertEqual(svg.count(" · 4</title>"), 2)

    def test_incomplete_response(self):
        self.days.pop()
        with self.assertRaises(ValueError):
            render(self.data, self.last)


if __name__ == "__main__":
    unittest.main()
