#!/usr/bin/env python3
"""YRBS 2013-2025 Phase 1: reproducible raw-data audit.
Usage: python audit_yrbs.py --input-dir ./data/raw --output-dir ./reports
Does not overwrite raw inputs. No multi-year merge is performed.
"""
import argparse
import csv
import hashlib
import json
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
FIELD_RE = re.compile(
    r"@\s*(\d+)\s+([A-Za-z_]\w*)\s+(\$?)(\d+)(?:\.(\d*))?", re.I
)
KEY_FIELDS = ("Q1", "Q2", "QNOBESE", "QNOWT", "BMIPCT", "WEIGHT", "STRATUM", "PSU")


def read_spec(path):
    text = path.read_text(encoding="latin1")
    match = re.search(r"^\s*input\s*\n(.*?);", text, re.I | re.M | re.S)
    if not match:
        raise ValueError(f"SAS INPUT block not found: {path}")
    fields = []
    for m in FIELD_RE.finditer(match.group(1)):
        pos, name, char, width, decimals = m.groups()
        fields.append({
            "name": name.upper(), "start": int(pos) - 1,
            "width": int(width), "text": bool(char),
            "decimals": int(decimals or 0),
        })
    names = [f["name"] for f in fields]
    if not fields or len(names) != len(set(names)):
        raise ValueError(f"Empty or duplicate field definitions: {path}")
    return fields


def parse_value(raw, field):
    s = raw.decode("latin1").strip()
    if not s or s == "." or re.fullmatch(r"\.[A-Z_]", s, re.I):
        return None
    if field["text"]:
        return s
    try:
        # SAS w.d input informat: implied decimals apply only without a dot.
        return float(s) if "." in s else float(s) / (10 ** field["decimals"])
    except ValueError:
        return None


def parse_file(path, fields):
    rows = []
    for line_number, line in enumerate(path.open("rb"), 1):
        line = line.rstrip(b"\r\n")
        record = {}
        for field in fields:
            start, width = field["start"], field["width"]
            record[field["name"]] = parse_value(line[start:start+width], field)
        rows.append(record)
    return pd.DataFrame(rows, columns=[f["name"] for f in fields])


def sha256(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def audit(input_dir, output_dir):
    output_dir.mkdir(parents=True, exist_ok=True)
    summary, missing, definitions, manifest = [], [], [], []
    field_sets = {}
    for year, (data_name, sas_name) in FILES.items():
        data_path, sas_path = input_dir / data_name, input_dir / sas_name
        for path in (data_path, sas_path):
            if not path.is_file():
                raise FileNotFoundError(path)
        spec = read_spec(sas_path)
        frame = parse_file(data_path, spec)
        field_sets[year] = set(frame.columns)
        record = {"year": year, "rows": len(frame), "columns": len(frame.columns)}
        for key in KEY_FIELDS:
            record[f"{key}_nonmissing"] = (
                int(frame[key].notna().sum()) if key in frame else None
            )
        summary.append(record)
        for f in spec:
            definitions.append({"year": year, **f})
        for col in frame.columns:
            n_missing = int(frame[col].isna().sum())
            missing.append({
                "year": year, "field": col, "nonmissing": len(frame)-n_missing,
                "missing": n_missing,
                "missing_pct": round(n_missing * 100 / len(frame), 3),
            })
        for path in (data_path, sas_path):
            manifest.append({
                "year": year, "file": path.name, "size_bytes": path.stat().st_size,
                "sha256": sha256(path),
            })
        print(f"{year}: {len(frame)} rows x {len(frame.columns)} columns")
    all_fields = sorted(set.union(*field_sets.values()))
    common = sorted(set.intersection(*field_sets.values()))
    presence = [{"field": f, **{str(y): int(f in field_sets[y]) for y in FILES},
                 "year_count": sum(f in field_sets[y] for y in FILES)}
                for f in all_fields]
    pd.DataFrame(summary).to_csv(output_dir / "year_summary.csv", index=False)
    pd.DataFrame(missing).to_csv(output_dir / "field_missingness.csv", index=False)
    pd.DataFrame(definitions).to_csv(output_dir / "sas_field_definitions.csv", index=False)
    pd.DataFrame(presence).to_csv(output_dir / "field_presence_matrix.csv", index=False)
    pd.DataFrame({"field": common}).to_csv(output_dir / "common_field_names.csv", index=False)
    pd.DataFrame(manifest).to_csv(output_dir / "file_manifest_sha256.csv", index=False)
    overview = {
        "total_rows": sum(x["rows"] for x in summary),
        "common_field_name_count": len(common),
        "union_field_name_count": len(all_fields),
        "note": "Same names are NOT evidence of identical question meaning.",
    }
    (output_dir / "overview.json").write_text(
        json.dumps(overview, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps(overview, ensure_ascii=False))
    return overview


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, default=Path("reports"))
    args = parser.parse_args()
    audit(args.input_dir, args.output_dir)


if __name__ == "__main__":
    main()
