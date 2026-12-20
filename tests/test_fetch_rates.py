"""Tests for scripts/fetch_rates.py. Run: python3 -m unittest discover -s tests"""

import datetime as dt
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import fetch_rates as fr  # noqa: E402

TODAY = dt.date(2026, 12, 20)


def weekly(n, last=dt.date(2026, 12, 17), value="6.50"):
    return [{"date": (last - dt.timedelta(weeks=n - 1 - i)).isoformat(), "value": value}
            for i in range(n)]


class Parse(unittest.TestCase):
    def test_drops_missing_and_converts_to_decimal(self):
        obs = [{"date": "2026-12-03", "value": "6.25"},
               {"date": "2026-12-10", "value": "."},
               {"date": "2026-12-17", "value": "7.15"}]
        dates, rates = fr.parse(obs)
        self.assertEqual(dates, ["2026-12-03", "2026-12-17"])
        self.assertEqual(rates, [0.0625, 0.0715])

    def test_sorts_oldest_first_and_keeps_last_105(self):
        obs = list(reversed(weekly(120)))
        dates, rates = fr.parse(obs)
        self.assertEqual(len(dates), 105)
        self.assertEqual(dates, sorted(dates))
        self.assertEqual(dates[-1], "2026-12-17")


class Validate(unittest.TestCase):
    def ok(self, obs):
        d, r = fr.parse(obs)
        fr.validate(d, r, TODAY)

    def test_good_data_passes(self):
        self.ok(weekly(105))

    def test_too_few_points(self):
        with self.assertRaises(fr.ValidationError):
            self.ok(weekly(99))

    def test_stale_data(self):
        with self.assertRaises(fr.ValidationError):
            self.ok(weekly(105, last=dt.date(2026, 12, 5)))  # 15 days old

    def test_fourteen_days_old_is_allowed(self):
        self.ok(weekly(105, last=dt.date(2026, 12, 6)))

    def test_rate_out_of_range(self):
        obs = weekly(105)
        obs[50]["value"] = "15.5"
        with self.assertRaises(fr.ValidationError):
            self.ok(obs)
        obs[50]["value"] = "0.9"
        with self.assertRaises(fr.ValidationError):
            self.ok(obs)


class Output(unittest.TestCase):
    def test_shape_and_unchanged_check(self):
        dates, rates = fr.parse(weekly(105))
        data = fr.build(dates, rates, TODAY)
        self.assertEqual(set(data), {"updated", "series", "dates", "rates"})
        self.assertEqual(data["updated"], "2026-12-20")
        self.assertEqual(data["series"], "MORTGAGE30US")
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "data", "rates.json")
            self.assertFalse(fr.unchanged(path, dates, rates))
            fr.write(path, data)
            with open(path) as f:
                self.assertEqual(json.load(f), data)
            self.assertTrue(fr.unchanged(path, dates, rates))
            self.assertFalse(fr.unchanged(path, dates, rates[:-1] + [0.07]))


if __name__ == "__main__":
    unittest.main()
