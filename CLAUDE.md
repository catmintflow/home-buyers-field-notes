# Home Buyers Field Notes (working title)

A small static website for new homeowners. `index.html` is a working prototype built in Claude chat. This brief describes how to turn it into a maintained project.

## What the page does
- Hero: line chart of weekly Freddie Mac 30-year fixed mortgage rates (about two years), current rate, high/low/average, change vs. a year ago.
- "Compare two loans": shared home price; per-scenario down payment, rate, term; monthly P&I box; summary sentence; comparison table; chart (balance or cumulative interest); key-years table with a "show all years" toggle.
- Exercise: "Does half a point matter?" with fixed numbers (not tied to live rates).
- Light and dark mode via CSS variables. Single file, no build step, no frameworks.

## Goals for this project
1. **Live data.** Replace the rate arrays embedded in `index.html` (variables `D` and `R`) with `data/rates.json`, loaded with `fetch`. Show a clear error if it fails to load.
2. **Weekly refresh.** A GitHub Action pulls the FRED series `MORTGAGE30US` and commits an updated `data/rates.json`.
3. **Hosting + custom domain.** Static hosting (GitHub Pages or Cloudflare Pages), HTTPS, custom domain.
4. Keep the page a single static file plus data. No server, no database.

## Data pull spec
- Source: FRED API, series `MORTGAGE30US` (Freddie Mac PMMS, weekly, percent).
  `https://api.stlouisfed.org/fred/series/observations?series_id=MORTGAGE30US&api_key=$FRED_API_KEY&file_type=json&observation_start=<2 years ago>`
- Store the API key as a GitHub Actions secret named `FRED_API_KEY`. Never commit it.
- Output `data/rates.json`: `{ "updated": "YYYY-MM-DD", "series": "MORTGAGE30US", "dates": [...], "rates": [...] }` with rates as decimals (0.0715), oldest first, last ~105 weeks.
- FRED marks missing values as ".". Drop them.
- Validation before commit: fail the job (do not commit) if there are fewer than 100 points, the newest observation is more than 14 days old, or any rate is outside 1%-15%.
- Schedule: Freddie Mac publishes Thursdays around noon ET and FRED updates after. Run Thursday evening UTC, plus a Friday morning retry. Only commit when the data changed. Also allow manual `workflow_dispatch`.

## Page changes needed
- Load `data/rates.json` instead of the embedded arrays. Everything derived from the series (current rate, high/low/average, share of weeks below, change vs. a year ago, chart axis range, "week of" label) should be computed from the loaded data. The y-axis currently assumes 5.5%-7.75%; make it fit the data with padding.
- Set Scenario A's default rate to the latest rate; set Scenario B's default to about 0.5 points lower. Down payment defaults stay as they are.
- Replace the hardcoded "105 weeks through December 17, 2026" footer text with the data's actual range and update date.
- Keep the source line: Freddie Mac PMMS via FRED series MORTGAGE30US. Check the FRED terms and Freddie Mac's attribution requirements and make sure the footer meets them.
- Add basic `<meta>` description and Open Graph tags once the brand name is final.

## Guardrails
- Do not change the calculation logic (`pmt`, `amort`) without tests. Add a small test file that checks known values, for example $360,000 at 7.15% over 30 years gives a payment of about $2,431.46.
- Do not hand-edit rate numbers. They come only from the data job.
- Keep disclaimers: educational use only, not financial, tax or lending advice, principal and interest only, example numbers not a quote.
- Keep accessibility: labeled inputs, visible focus, readable in light and dark mode, works on a phone.
- Do not add trackers or third-party scripts without asking.

## Running tests
- Data script: `python3 -m unittest discover -s tests -v`
- Loan math (`pmt`, `amort`, read straight from `index.html`): `node tests/calc.test.js`, or with no Node on macOS: `/System/Library/Frameworks/JavaScriptCore.framework/Versions/Current/Helpers/jsc tests/calc.test.js`
- Both run in GitHub Actions on every push (`.github/workflows/tests.yml`).
- Local preview: `python3 -m http.server 8765 --bind 127.0.0.1` from the project root (the page's `fetch` does not work from `file://`).

## Setup checklist (some steps are the owner's)
1. Owner: get a free FRED API key from fred.stlouisfed.org (account, then API keys).
2. Create a GitHub repo, add the files, add the `FRED_API_KEY` secret.
3. Turn on hosting (Pages) from the main branch.
4. Owner: choose the final name, check the domain and social handles, register the domain.
5. Add the DNS records the host asks for, enable HTTPS, and confirm the domain.
6. Test the Action manually once, then confirm the next scheduled run.

## Ideas for later
- "Questions to ask your lender" box.
- Points calculator (cost of a buy-down vs. interest saved).
- Property tax, insurance, and maintenance "true monthly cost" section.
- Monthly Substack issue that links to the live page.
