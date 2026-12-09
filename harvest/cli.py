"""Command line: run a config, then export what it collected."""
from __future__ import annotations

import argparse
import json
import sys

from . import config as config_module
from .export import export
from .extract import extract_items, next_page_url
from .fetch import BlockedByRobots, PoliteFetcher
from .store import Store


def run(config_path: str, db_path: str, max_pages: int | None, out: str | None) -> int:
    cfg = config_module.load(config_path)
    store = Store(db_path)
    fetcher = PoliteFetcher(cfg.user_agent, cfg.delay_seconds, cfg.timeout_seconds,
                            cfg.retries, cfg.respect_robots)
    budget = max_pages or cfg.max_pages
    seen = 0
    queue = list(cfg.start_urls)
    store.log("info", f"run start: {cfg.name}, budget {budget} pages")

    while queue and seen < budget:
        url = queue.pop(0)
        if store.page_done(url):
            store.log("info", f"skip (already fetched): {url}")
            print(f"skip (already fetched): {url}")
            following = store.next_url_after(url)
            if following and following not in queue:
                queue.append(following)
            continue
        try:
            status, html = fetcher.get(url)
        except BlockedByRobots as error:
            store.log("warn", str(error))
            print(f"robots.txt says no: {url}", file=sys.stderr)
            continue
        except Exception as error:
            store.log("error", f"{url}: {error}")
            print(f"failed: {url}: {error}", file=sys.stderr)
            continue
        rows = extract_items(html, cfg, url)
        added = store.add_items(rows, url, cfg.unique_by)
        following = next_page_url(html, cfg, url)
        store.record_page(url, status, len(rows), following)
        seen += 1
        print(f"{url} -> {len(rows)} rows ({added} new)")
        if following and following not in queue:
            queue.append(following)

    stats = store.stats()
    store.log("info", f"run end: {stats}")
    print(json.dumps(stats, indent=2))
    if out:
        print(f"wrote {export(store.items(), out)}")
    store.close()
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="harvest")
    sub = parser.add_subparsers(dest="command", required=True)

    p_run = sub.add_parser("run", help="fetch pages described by a config")
    p_run.add_argument("config")
    p_run.add_argument("--db", default="out/harvest.db")
    p_run.add_argument("--max-pages", type=int)
    p_run.add_argument("--out", help="export here when the run finishes (.csv or .xlsx)")

    p_export = sub.add_parser("export", help="export what a previous run collected")
    p_export.add_argument("--db", default="out/harvest.db")
    p_export.add_argument("--out", required=True)

    p_stats = sub.add_parser("stats", help="what is in the database")
    p_stats.add_argument("--db", default="out/harvest.db")

    args = parser.parse_args(argv)
    if args.command == "run":
        return run(args.config, args.db, args.max_pages, args.out)
    if args.command == "export":
        store = Store(args.db)
        print(export(store.items(), args.out))
        store.close()
        return 0
    store = Store(args.db)
    print(json.dumps(store.stats(), indent=2))
    for at, level, message in store.log_tail():
        print(f"{at} {level:5} {message}")
    store.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
