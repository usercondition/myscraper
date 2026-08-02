"""Write scrape results to JSON or CSV."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any


def export_results(items: list[dict[str, Any]], path: str | Path) -> Path:
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    suffix = output.suffix.lower()

    if suffix == ".csv":
        _write_csv(items, output)
    elif suffix in {".json", ".jsonl"}:
        _write_json(items, output, jsonl=suffix == ".jsonl")
    else:
        # Default to JSON for unknown extensions.
        _write_json(items, output, jsonl=False)

    return output


def _write_json(items: list[dict[str, Any]], path: Path, *, jsonl: bool) -> None:
    with path.open("w", encoding="utf-8") as fh:
        if jsonl:
            for item in items:
                fh.write(json.dumps(item, ensure_ascii=False) + "\n")
        else:
            json.dump(items, fh, ensure_ascii=False, indent=2)
            fh.write("\n")


def _stringify(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, list):
        return "; ".join("" if v is None else str(v) for v in value)
    return str(value)


def _write_csv(items: list[dict[str, Any]], path: Path) -> None:
    fieldnames: list[str] = []
    seen: set[str] = set()
    for item in items:
        for key in item:
            if key not in seen:
                seen.add(key)
                fieldnames.append(key)

    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames or ["_empty"])
        writer.writeheader()
        for item in items:
            writer.writerow({k: _stringify(item.get(k)) for k in fieldnames})
