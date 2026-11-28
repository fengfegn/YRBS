#!/usr/bin/env python3
"""Two-step YRBS preprocessing: (1) semantic harmonization, (2) obesity-field selection.
Run: uv run python scripts/prepare_yrbs.py --raw-dir data/raw --mapping document/field_mapping.csv --out-dir data/processed
Optional: --merge
"""
import argparse
import csv
import re
from pathlib import Path

import pandas as pd

FILES = {
    2013: ("yrbs2013.dat", "YRBS_2013_SAS_Input_Program.sas"),
    2015: ("yrbs2015.dat", "YRBS_2015_SAS_Input_Program.sas"),
    2017: ("XXH2017_YRBS_Data.dat", "2017XXH_SAS_Input_Program.sas"),
    2019: ("XXH2019_YRBS_Data.dat", "2019XXH-SAS-Input-Program.sas"),
    2021: ("XXH2021_YRBS_Data.dat", "2021XXH-SAS-Input-Program.sas"),
    2023: ("XXH2023_YRBS_Data.dat", "2023XXH-SAS-Input-Program.sas"),
    2025: ("XXH2025_YRBS_Data.dat", "2025XXH-SAS-Input-Program.sas"),
}
FIELD_RE = re.compile(r"@\s*(\d+)\s+([A-Za-z_]\w*)\s+(\$?)(\d+)(?:\.(\d*))?", re.I)
# String literal escapes are corrected below after authoring.

def read_sas(path):
    text = path.read_text(encoding="latin1")
    block = re.search(r"^\s*input\s*\n(.*?);", text, re.I | re.M | re.S)
    if not block:
        raise ValueError(f"No SAS INPUT statement in {path}")
    fields = {}
    for m in FIELD_RE.finditer(block.group(1)):
        pos, name, char, width, decimals = m.groups()
        name = name.upper()
        if name in fields:
            raise ValueError(f"Duplicate SAS field: {name}")
        fields[name] = (int(pos) - 1, int(width), bool(char), int(decimals or 0))
    labels = {n.upper(): label.strip()
              for n, label in re.findall(
                  r'^\s*([A-Za-z_]\w*)\s*=\s*"([^"]+)"',
                  text, re.I | re.M)}
    if not fields:
        raise ValueError(f"No fixed-width fields in {path}")
    return fields, labels


def read_mapping(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        raise ValueError("Mapping is empty")
    if len([r for r in rows if r["original_common_field"] != "(semantic cross-year)"]) != 190:
        raise ValueError("Mapping must contain 190 original common-name audit rows")
    selected = [r for r in rows if r["include"].strip() == "1"]
    names = [r["standard_name"] for r in selected]
    if not selected or len(names) != len(set(names)):
        raise ValueError("No selected fields or duplicate standard names")
    for r in selected:
        for year in FILES:
            if not r.get(f"source_{year}") or not r.get(f"label_{year}"):
                raise ValueError(f"Missing source/label for {r['standard_name']} in {year}")
    return selected


def decode(line, definition):
    start, width, is_text, decimals = definition
    raw = line[start:start + width].decode("latin1").strip()
    if not raw or raw == "." or re.fullmatch(r"\.[A-Z_]", raw, re.I):
        return None
    if is_text:
        return raw
    try:
        return float(raw) if "." in raw else float(raw) / (10 ** decimals)
    except ValueError as exc:
        raise ValueError(f"Unexpected numeric code {raw!r}") from exc


def harmonize_fields(year, raw_dir, mapping):
    """Step 1: match the intended question semantics to the actual SAS field definitions."""
    data_name, sas_name = FILES[year]
    fields, labels = read_sas(raw_dir / sas_name)
    lookups = []
    for row in mapping:
        source = row[f"source_{year}"].upper()
        expected = row[f"label_{year}"].strip()
        if source not in fields:
            raise ValueError(f"{year}: missing SAS field {source}")
        if labels.get(source, "").strip() != expected:
            raise ValueError(
                f"{year}: SAS label changed for {source}; "
                "review field_mapping.csv before proceeding"
            )
        lookups.append((row["standard_name"], fields[source]))
    data = {name: [] for name, _ in lookups}
    n = 0
    with (raw_dir / data_name).open("rb") as f:
        for n, line in enumerate(f, 1):
            line = line.rstrip(b"\r\n")
            for name, definition in lookups:
                data[name].append(decode(line, definition))
    frame = pd.DataFrame(data)
    frame.insert(0, "survey_year", year)
    frame.insert(1, "source_row", range(1, n + 1))
    return frame


def select_obesity_fields(frame, mapping):
    """Step 2: keep only the obesity-related, explicitly selected columns."""
    wanted = ["survey_year", "source_row"] + [r["standard_name"] for r in mapping]
    if len(wanted) != len(set(wanted)):
        raise ValueError("Duplicate selected column names")
    return frame.loc[:, wanted].copy()


def run(raw_dir, mapping_path, out_dir, merge=False, fmt="parquet"):
    mapping = read_mapping(mapping_path)
    out_dir.mkdir(parents=True, exist_ok=True)
    frames = []
    expected = None
    for year in FILES:
        frame = select_obesity_fields(harmonize_fields(year, raw_dir, mapping), mapping)
        if expected is None:
            expected = frame.columns.tolist()
        if frame.columns.tolist() != expected:
            raise AssertionError(f"{year}: inconsistent schema")
        dest = out_dir / f"yrbs_{year}.{fmt}"
        if fmt == "parquet":
            frame.to_parquet(dest, index=False)
            check = pd.read_parquet(dest)
        else:
            frame.to_csv(dest, index=False)
            check = pd.read_csv(dest)
        if len(check) != len(frame):
            raise AssertionError(f"{year}: parquet row-count mismatch")
        print(f"{year}: {len(frame)} rows, {len(frame.columns)} columns -> {dest}")
        if merge:
            frames.append(frame)
    if merge:
        combined = pd.concat(frames, ignore_index=True)
        expected_rows = sum(len(f) for f in frames)
        if len(combined) != expected_rows:
            raise AssertionError("Merged row count mismatch")
        dest = out_dir / f"yrbs_merged.{fmt}"
        if fmt == "parquet":
            combined.to_parquet(dest, index=False)
        else:
            combined.to_csv(dest, index=False)
        print(f"Merged: {len(combined)} rows -> {dest}")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--raw-dir", type=Path, default=Path("data/raw"))
    p.add_argument("--mapping", type=Path, default=Path("document/field_mapping.csv"))
    p.add_argument("--out-dir", type=Path, default=Path("data/processed"))
    p.add_argument("--merge", action="store_true")
    p.add_argument("--format", choices=["parquet", "csv"], default="parquet")
    a = p.parse_args()
    run(a.raw_dir, a.mapping, a.out_dir, a.merge, a.format)


if __name__ == "__main__":
    main()
