"""Hand the client the format they asked for."""
from __future__ import annotations

from pathlib import Path

import pandas as pd


def export(rows: list[dict], path: str | Path, columns: list[str] | None = None) -> Path:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    frame = pd.DataFrame(rows, columns=columns)
    if target.suffix.lower() in (".xlsx", ".xlsm"):
        frame.to_excel(target, index=False)
        return target
    frame.to_csv(target, index=False, encoding="utf-8-sig")
    return target
