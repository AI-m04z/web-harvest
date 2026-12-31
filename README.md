# web-harvest

A config-driven scraper that collects a public website's listings into CSV or Excel, behaves itself
while doing it, and keeps a log of exactly what it fetched.

![A real run against books.toscrape.com](docs/screenshots/web-harvest-run.png)

## The problem this solves

A shop owner wants the prices of 800 products from a supplier's public catalogue in a spreadsheet. A
sales team wants every company in a directory with a phone number and a website. A researcher wants
2,000 rows from a listings site that only shows 20 per page. Copy-paste does not scale, and a
one-off script that someone else wrote breaks the first time the page changes.

Web scraping is one of the few programming jobs with steady demand and a clear deliverable: a file
with the rows the client asked for. Median posted budgets in the last month: $250 on Freelancer.com
for scraping/data work (1,327 jobs), $140 on Upwork (Pushbuild, freelance demand snapshot,
December 2026). It is also the least crowded of the common Upwork categories: 401 postings against
3,212 for general Python work.

## What this repo demonstrates

**A site is described in a config file, not in code.** Adding a new site means writing JSON, not
editing Python. A client's second site costs an hour, not a day.

```json
{
  "name": "books-demo",
  "start_urls": ["https://books.toscrape.com/catalogue/page-1.html"],
  "item_selector": "article.product_pod",
  "fields": {
    "title": {"selector": "h3 a", "attr": "title"},
    "price": {"selector": ".price_color", "type": "number"},
    "link":  {"selector": "h3 a", "attr": "href", "absolute": true}
  },
  "pagination": {"selector": "li.next a", "attr": "href"},
  "max_pages": 3,
  "delay_seconds": 1.5,
  "unique_by": ["link"]
}
```

**It does not hammer the site.** robots.txt is checked before the first request, every request is
delayed, and 429/5xx responses are retried with backoff that honours `Retry-After`.

**It can stop and resume.** Every page is recorded in SQLite before the next one starts. Kill the
process, run it again, and it skips what it already has and continues from the stored next-page
link. On a 50,000-page job this is the difference between a tool and a toy.

**Duplicates are dropped by the key you choose.** Same product on two pages, or the same page fetched
twice, lands once.

**There is a run log.** Every fetch, skip and error is timestamped in the database, so the client can
be shown what was collected, what was skipped and why.

## Demo run, real site

`books.toscrape.com` is a public sandbox site built for scraping practice, so it is safe to show:

```
$ python3 -m harvest run configs/books.example.json --db out/books.db --max-pages 2 --out out/books.csv
https://books.toscrape.com/catalogue/page-1.html -> 20 rows (20 new)
https://books.toscrape.com/catalogue/page-2.html -> 20 rows (20 new)
{"pages": 2, "items_seen": 40, "items_kept": 40, "duplicates_skipped": 0}

$ python3 -m harvest run configs/books.example.json --db out/books.db --max-pages 2
skip (already fetched): https://books.toscrape.com/catalogue/page-1.html
```

`samples/books_demo.csv` is the output of that run, 40 rows with price already numeric.

## Run it

```bash
pip install requests beautifulsoup4 pandas openpyxl
python3 -m harvest run configs/books.example.json --db out/books.db --max-pages 2 --out out/books.xlsx
python3 -m harvest export --db out/books.db --out out/books.xlsx
python3 -m harvest stats --db out/books.db
python3 -m unittest discover -s tests      # 10 tests, no network needed
```

## What it does not do

- **No login walls, no anti-bot bypass, no captcha solving.** If a site requires a session, hides
  data behind a bot check, or forbids scraping in its terms, this tool is the wrong answer and I say
  so before taking the job.
- **No JavaScript-rendered pages.** It parses the HTML the server returns. A site that fills its
  table with JavaScript needs a browser, which is a different build and a different price.
- **No detail-page crawling in this version.** One list page pattern per config; a two-level crawl
  (list page, then each item page) is the next piece.
- It stores raw text. Turning "£51.77" into a number is supported; normalising addresses, deduping
  fuzzy company names or matching products across sites is a data-cleaning job, not a scraping job.

## Who pays for this

E-commerce sellers tracking competitor prices, agencies collecting leads from public directories,
market researchers, and back-office teams that export from a supplier portal by hand every week. The
recurring version (a scheduled run plus a weekly Excel file) is the version worth selling.

## Author and license

Written by Moaz Mohamed Mostafa. Released under the MIT license; see [LICENSE](LICENSE).
