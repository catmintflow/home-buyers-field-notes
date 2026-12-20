#!/usr/bin/env python3
"""Pull the FRED series MORTGAGE30US and write data/rates.json.

Standard library only, so the GitHub Action needs no installs.

    FRED_API_KEY=... python3 scripts/fetch_rates.py [--out data/rates.json]

Exit codes:
  0  file written, or data unchanged (nothing written)
  1  fetch or validation failed; the existing file is left alone
"""

import argparse
import datetime as dt
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

SERIES = "MORTGAGE30US"
API = "https://api.stlouisfed.org/fred/series/observations"
KEEP_WEEKS = 105
MIN_POINTS = 100
MAX_AGE_DAYS = 14
MIN_RATE = 0.01
MAX_RATE = 0.15
LOOKBACK_DAYS = 2 * 365 + 14  # a little over two years, so 105 weeks always fits


class ValidationError(Exception):
    pass


def fetch_observations(api_key, start, retries=3):
    """Return FRED's raw observation list. The API key is never printed."""
    query = urllib.parse.urlencode({
        "series_id": SERIES,
        "api_key": api_key,
        "file_type": "json",
        "observation_start": start.isoformat(),
    })
    url = API + "?" + query
    last = None
    for attempt in range(1, retries + 1):
        try:
            with urllib.request.urlopen(url, timeout=30) as resp:
                return json.load(resp)["observations"]
        except urllib.error.HTTPError as e:
            # 4xx (bad key, bad series) will not fix itself; do not retry.
            if 400 <= e.code < 500:
                raise RuntimeError("FRED returned HTTP %d" % e.code) from None
            last = "HTTP %d" % e.code
        except (urllib.error.URLError, TimeoutError, KeyError, ValueError) as e:
            last = type(e).__name__
        if attempt < retries:
            time.sleep(5 * attempt)
    raise RuntimeError("FRED request failed after %d tries (%s)" % (retries, last))


def parse(observations):
    """FRED rows -> (dates, rates) oldest first, '.' dropped, rates as decimals."""
    rows = []
    for o in observations:
        v = o.get("value", ".").strip()
        if v in (".", ""):
            continue
        rows.append((o["date"], round(float(v) / 100, 6)))
    rows.sort(key=lambda r: r[0])
    rows = rows[-KEEP_WEEKS:]
    return [r[0] for r in rows], [r[1] for r in rows]


def validate(dates, rates, today):
    if len(dates) < MIN_POINTS:
        raise ValidationError("only %d points (need at least %d)" % (len(dates), MIN_POINTS))
    newest = dt.date.fromisoformat(dates[-1])
    age = (today - newest).days
    if age > MAX_AGE_DAYS:
        raise ValidationError("newest observation %s is %d days old (max %d)" % (dates[-1], age, MAX_AGE_DAYS))
    bad = [(d, r) for d, r in zip(dates, rates) if not (MIN_RATE <= r <= MAX_RATE)]
    if bad:
        raise ValidationError("rates outside %g-%g: %s" % (MIN_RATE, MAX_RATE, bad[:5]))


def build(dates, rates, today):
    return {
        "updated": today.isoformat(),
        "series": SERIES,
        "dates": dates,
        "rates": rates,
    }


def unchanged(path, dates, rates):
    try:
        with open(path) as f:
            old = json.load(f)
    except (OSError, ValueError):
        return False
    return old.get("dates") == dates and old.get("rates") == rates


def write(path, data):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(data, f, indent=2)
        f.write("\n")
    os.replace(tmp, path)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default="data/rates.json")
    args = ap.parse_args(argv)

    key = os.environ.get("FRED_API_KEY", "").strip()
    if not key:
        print("error: FRED_API_KEY is not set", file=sys.stderr)
        return 1

    today = dt.datetime.now(dt.timezone.utc).date()
    try:
        obs = fetch_observations(key, today - dt.timedelta(days=LOOKBACK_DAYS))
        dates, rates = parse(obs)
        validate(dates, rates, today)
    except (RuntimeError, ValidationError, ValueError, KeyError) as e:
        print("error: %s" % e, file=sys.stderr)
        return 1

    if unchanged(args.out, dates, rates):
        print("no change: %d weeks, latest %s at %.2f%%" % (len(dates), dates[-1], rates[-1] * 100))
        return 0

    write(args.out, build(dates, rates, today))
    print("wrote %s: %d weeks, %s to %s, latest %.2f%%" % (
        args.out, len(dates), dates[0], dates[-1], rates[-1] * 100))
    return 0


if __name__ == "__main__":
    sys.exit(main())
