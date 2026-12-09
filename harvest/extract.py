"""Turn HTML into rows. No network, no side effects, so it is cheap to test."""
from __future__ import annotations

import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

CURRENCY = re.compile(r"[$€£]|EGP|USD|SAR|AED|ج\.م|ر\.س")


def clean_text(value: str) -> str:
    return re.sub(r"\s+", " ", value or "").strip()


def to_number(text: str):
    if text is None:
        return None
    raw = CURRENCY.sub("", str(text))
    raw = re.sub(r"[^\d.,\-]", "", raw).replace(",", "")
    if not re.fullmatch(r"-?\d+(\.\d+)?", raw):
        return None
    number = float(raw)
    return int(number) if number.is_integer() else number


def extract_items(html: str, config, page_url: str) -> list[dict]:
    soup = BeautifulSoup(html, "html.parser")
    rows = []
    for node in soup.select(config.item_selector):
        row = {}
        for spec in config.fields:
            element = node.select_one(spec.selector)
            value = None
            if element is not None:
                if spec.attr in (None, "text"):
                    value = clean_text(element.get_text(" "))
                else:
                    raw = element.get(spec.attr)
                    if isinstance(raw, list):      # bs4 returns class= as a list
                        raw = " ".join(raw)
                    value = clean_text(raw) if raw else None
                    if value and spec.absolute:
                        value = urljoin(page_url, value)
            if value is not None and spec.kind == "number":
                value = to_number(value)
            row[spec.name] = value
        if any(v not in (None, "") for v in row.values()):
            rows.append(row)
    return rows


def next_page_url(html: str, config, page_url: str) -> str | None:
    if not config.pagination_selector:
        return None
    soup = BeautifulSoup(html, "html.parser")
    element = soup.select_one(config.pagination_selector)
    if element is None:
        return None
    attr = config.pagination_attr or "href"
    href = element.get(attr)
    return urljoin(page_url, clean_text(href)) if href else None
