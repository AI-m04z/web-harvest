"""Load and check a site config. A bad config should fail before any request is made."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path


class ConfigError(ValueError):
    pass


@dataclass
class Field:
    name: str
    selector: str
    attr: str | None = None
    absolute: bool = False
    kind: str = "text"          # text | number | raw
    required: bool = False


@dataclass
class SiteConfig:
    name: str
    start_urls: list[str]
    item_selector: str
    fields: list[Field]
    pagination_selector: str | None = None
    pagination_attr: str | None = None
    max_pages: int = 1
    delay_seconds: float = 1.0
    respect_robots: bool = True
    unique_by: list[str] = field(default_factory=list)
    timeout_seconds: int = 20
    retries: int = 3
    user_agent: str = "web-harvest/0.1 (portfolio demo; contact the site owner for removal)"


def load(path: str | Path) -> SiteConfig:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    for key in ("name", "start_urls", "item_selector", "fields"):
        if key not in raw:
            raise ConfigError(f"config is missing '{key}'")
    if not isinstance(raw["fields"], dict) or not raw["fields"]:
        raise ConfigError("'fields' must be a non-empty object of name -> selector")
    fields = []
    for name, spec in raw["fields"].items():
        if isinstance(spec, str):
            spec = {"selector": spec}
        if "selector" not in spec:
            raise ConfigError(f"field '{name}' has no selector")
        fields.append(Field(
            name=name,
            selector=spec["selector"],
            attr=spec.get("attr"),
            absolute=bool(spec.get("absolute", False)),
            kind=spec.get("type", "text"),
            required=bool(spec.get("required", False)),
        ))
    pagination = raw.get("pagination") or {}
    return SiteConfig(
        name=raw["name"],
        start_urls=list(raw["start_urls"]),
        item_selector=raw["item_selector"],
        fields=fields,
        pagination_selector=pagination.get("selector"),
        pagination_attr=pagination.get("attr"),
        max_pages=int(raw.get("max_pages", 1)),
        delay_seconds=float(raw.get("delay_seconds", 1.0)),
        respect_robots=bool(raw.get("respect_robots", True)),
        unique_by=list(raw.get("unique_by", [])),
        timeout_seconds=int(raw.get("timeout_seconds", 20)),
        retries=int(raw.get("retries", 3)),
        user_agent=raw.get("user_agent", SiteConfig.user_agent),
    )
