"""Compare two native DGS exports made before and after one model option change.

The report is evidence for locating the exported selector. It does not decide
which equation branch is correct; that requires inspecting the PowerFactory
dialog and the corresponding DGS definition.
"""

from __future__ import annotations

import argparse
import csv
from pathlib import Path


def _read_rows(path: Path) -> dict[tuple[str, str], dict[str, str]]:
    """Read DGS table rows keyed by table name and exported FID."""
    csv.field_size_limit(10_000_000)
    rows: dict[tuple[str, str], dict[str, str]] = {}
    table = ""
    columns: list[str] = []

    with path.open(encoding="utf-8-sig", errors="replace", newline="") as stream:
        for line_number, line in enumerate(stream, start=1):
            if line.startswith("$$"):
                header = next(csv.reader([line[2:].rstrip("\r\n")], delimiter=";"))
                table = header[0]
                columns = [field.rsplit("(", 1)[0] for field in header[1:]]
            elif line.startswith("  ") and table:
                fields = next(csv.reader([line.strip()], delimiter=";"))
                if len(fields) != len(columns):
                    raise ValueError(
                        f"{path}:{line_number}: {table} has {len(fields)} values "
                        f"for {len(columns)} columns"
                    )
                row = dict(zip(columns, fields))
                fid = row.get("FID")
                if not fid:
                    raise ValueError(f"{path}:{line_number}: {table} has no FID")
                key = (table, fid)
                if key in rows:
                    raise ValueError(f"{path}:{line_number}: duplicate {table} FID {fid}")
                rows[key] = row
    return rows


def _display(value: str, limit: int) -> str:
    value = value.replace("\r", "\\r").replace("\n", "\\n")
    return value if len(value) <= limit else value[:limit] + "…"


def object_path(fid: str, by_id: dict, paths: dict[str, str], visiting: set[str], path: Path) -> str:
    if fid in paths:
        return paths[fid]
    if fid not in by_id:
        return fid
    if fid in visiting:
        raise ValueError(f"{path}: cyclic folder references at FID {fid}")
    visiting.add(fid)
    table, row = by_id[fid]
    parent = row.get("fold_id", "")
    name = row.get("loc_name", row.get("Descr", fid))
    result = f"{object_path(parent, by_id, paths, visiting, path)}/{table}:{name}" if parent else f"{table}:{name}"
    visiting.remove(fid)
    paths[fid] = result
    return result


def read_rows_by_path(path: Path) -> dict[tuple[str, str], dict[str, str]]:
    """Normalize native IDs and pointer columns using object hierarchy.

    PowerFactory can renumber FIDs between exports even when only one parameter
    changes. Resolve references before comparing, while rejecting ambiguous
    object paths instead of silently matching the wrong instances.
    """
    rows = _read_rows(path)
    reference_columns: dict[str, set[str]] = {}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        for line in stream:
            if line.startswith("$$"):
                header = next(csv.reader([line[2:].rstrip("\r\n")], delimiter=";"))
                reference_columns[header[0]] = {
                    field.rsplit("(", 1)[0] for field in header[1:]
                    if field.endswith("(p)")
                }
    by_id = {}
    for (table, fid), row in rows.items():
        if fid in by_id:
            raise ValueError(f"{path}: FID {fid} is not globally unique")
        by_id[fid] = (table, row)
    paths: dict[str, str] = {}
    visiting: set[str] = set()

    normalized = {}
    for (table, fid), row in rows.items():
        key = (table, object_path(fid, by_id, paths, visiting, path))
        if key in normalized:
            raise ValueError(f"{path}: ambiguous object path {key[1]}")
        normalized[key] = {
            column: object_path(value, by_id, paths, visiting, path) if column in reference_columns[table] else value
            for column, value in row.items() if column not in {"FID", "ID"}
        }
    return normalized


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path, help="Export with the option off")
    parser.add_argument("after", type=Path, help="Export with the option on")
    parser.add_argument(
        "--table", action="append", dest="tables", default=[],
        help="Restrict report to a DGS table; repeat for multiple tables",
    )
    parser.add_argument("--value-limit", type=int, default=160)
    parser.add_argument("--match-paths", action="store_true",
                        help="Match object paths and normalize renumbered pointer IDs")
    args = parser.parse_args()
    if args.value_limit < 1:
        parser.error("--value-limit must be positive")

    reader = read_rows_by_path if args.match_paths else _read_rows
    before = reader(args.before)
    after = reader(args.after)
    keys = sorted(set(before) | set(after))
    if args.tables:
        keys = [key for key in keys if key[0] in args.tables]

    identity_label = "path" if args.match_paths else "FID"
    changed_rows = 0
    for key in keys:
        table, fid = key
        old = before.get(key)
        new = after.get(key)
        if old is None or new is None:
            print(f"{table} {identity_label}={fid}: {'added' if old is None else 'removed'}")
            changed_rows += 1
            continue
        fields = sorted(set(old) | set(new))
        changes = [(field, old.get(field, ""), new.get(field, "")) for field in fields
                   if old.get(field, "") != new.get(field, "")]
        if not changes:
            continue
        changed_rows += 1
        print(f"{table} {identity_label}={fid} loc_name={new.get('loc_name', '')!r}")
        for field, old_value, new_value in changes:
            print(f"  {field}: {_display(old_value, args.value_limit)!r}"
                  f" -> {_display(new_value, args.value_limit)!r}")

    print(f"Changed rows: {changed_rows}")


if __name__ == "__main__":
    main()
