#!/usr/bin/env python3
"""Verify the 18 selected YRBS indicators against the seven official guides.

The script writes one row per year and standard field to the verification CSV.
It searches for keywords in whole guide texts. A match is not proof that the
correct code, definition, or cross-year meaning has been independently checked.
"""
import argparse
import re
from pathlib import Path

import pandas as pd
import pdfplumber

YEARS = [2013, 2015, 2017, 2019, 2021, 2023, 2025]
GUIDE_FILES = {
    2013: "YRBS_2013_National_User_Guide.pdf",
    2015: "2015_yrbs-data-users_guide_smy_combined.pdf",
    2017: "2017_YRBS_Data_Users_Guide.pdf",
    2019: "2019_National_YRBS_Data_Users_Guide.pdf",
    2021: "2021_YRBS_Data_Users_Guide_508.pdf",
    2023: "2023_National_YRBS_Data_Users_Guide508.pdf",
    2025: "2025-YRBS-Data-Users-Guide-Final.pdf",
}

PATTERNS = {
    "bmi_percentile": [r"BMIPCT", r"percentile for age and sex"],
    "psu": [r"\bPSU\b", r"primary sampling unit|PSUs consist of"],
    "age_code": [r"Q1\.\s*How old are you"],
    "sex_code": [r"Q2\.\s*What is your sex"],
    "grade_code": [r"Q3\.\s*In what grade are you"],
    "daily_pe_code": [r"QNDLYPE", r"physical education"],
    "obesity_code": [r"QNOBESE", r"obes"],
    "overweight_code": [r"QNOWT", r"overweight"],
    "inactive_7d_code": [r"QNPA0DAY", r"physical activity"],
    "active_7d_code": [r"QNPA7DAY", r"physical activity"],
    "soda_twice_daily_code": [r"QNSODA2", r"soda|pop"],
    "no_vegetables_code": [r"QNVEG0", r"vegetable"],
    "vegetables_daily_code": [r"QNVEG1", r"vegetable"],
    "vegetables_twice_daily_code": [r"QNVEG2", r"vegetable"],
    "stratum": [r"\bSTRATUM\b", r"strat"],
    "survey_weight": [r"\bWEIGHT\b", r"weight factor assigned|overall weight"],
    "height_value": [r"How tall are you without your shoes on", r"Data are in\s*meters|Height in feet,\s*inches|height are stored in meters|Height:\s*[0-9]"],
    "weight_value": [r"How much do you weigh without your shoes on", r"Data are in\s*kilograms|Weight in pounds|Weight:\s*[0-9].*kg"],
}

NOTES = {
    "bmi_percentile": "BMIPCT is BMI percentile for age and sex; 2025 warns that very-high-BMI continuous use may require CDC SAS regeneration.",
    "psu": "PSU is the primary sampling unit.",
    "age_code": "Q1 age question; observed codes 1-7 retain the official age categories.",
    "sex_code": "Q2 sex question; observed codes 1-2 retain the official categories.",
    "grade_code": "Q3 grade question; codes 1-5 include grades 9-12 and ungraded/other.",
    "daily_pe_code": "QNDLYPE is PE attendance on all 5 school days; 2013 wording daily is equivalent.",
    "obesity_code": "QNOBESE is at or above the 95th BMI percentile; wording changes do not change the threshold.",
    "overweight_code": "QNOWT is at or above the 85th and below the 95th BMI percentile.",
    "inactive_7d_code": "QNPA0DAY identifies zero days with at least 60 minutes of activity in the past seven days; verify the underlying response coding, not the ambiguous label alone.",
    "active_7d_code": "QNPA7DAY is qualifying activity at least 60 minutes on all 7 days.",
    "soda_twice_daily_code": "QNSODA2 is soda/pop two or more times per day during the past 7 days.",
    "no_vegetables_code": "QNVEG0 is no vegetable consumption; 2013 wording 0 times per day is equivalent.",
    "vegetables_daily_code": "QNVEG1 is vegetables one or more times per day.",
    "vegetables_twice_daily_code": "QNVEG2 is vegetables two or more times per day.",
    "stratum": "STRATUM is the sampling stratum assigned to the school.",
    "survey_weight": "WEIGHT is the overall weight factor assigned to each student record.",
    "height_value": "Height is stored in meters; source is Q6 through 2023 and Q5 in 2025.",
    "weight_value": "Weight is stored in kilograms; source is Q7 through 2023 and Q6 in 2025.",
}


def extract_text(path):
    with pdfplumber.open(path) as pdf:
        return "\n".join(page.extract_text() or "" for page in pdf.pages)


def verify(source_dir, mapping_path, output_path):
    mapping = pd.read_csv(mapping_path, dtype=str).fillna("")
    selected = mapping.loc[mapping["include"].eq("1")]
    if len(selected) != 18:
        raise ValueError(f"Expected 18 selected fields, found {len(selected)}")
    guide_text = {}
    for year in YEARS:
        guide_path = source_dir / GUIDE_FILES[year]
        if not guide_path.is_file():
            raise FileNotFoundError(guide_path)
        guide_text[year] = extract_text(guide_path)

    rows = []
    for _, mapping_row in selected.iterrows():
        field = mapping_row["standard_name"]
        for year in YEARS:
            text = guide_text[year]
            checks = [bool(re.search(pattern, text, re.IGNORECASE | re.DOTALL)) for pattern in PATTERNS[field]]
            rows.append({
                "year": year,
                "standard_name": field,
                "category": mapping_row["category"],
                "source_field": mapping_row[f"source_{year}"],
                "mapping_label": mapping_row[f"label_{year}"],
                "official_guide_section": "Data Analysis Variables / Appendix B / Appendix C",
                "status": "keywords_found_manual_review_needed" if all(checks) else "review",
                "guide_evidence_found": all(checks),
                "verification_note": NOTES[field],
            })
    result = pd.DataFrame(rows)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    result.to_csv(output_path, index=False, encoding="utf-8-sig")
    if not result["guide_evidence_found"].all():
        raise ValueError(result.loc[~result["guide_evidence_found"]].to_string(index=False))
    print(f"Keyword checks for {len(result)} year-field combinations: {result['status'].value_counts().to_dict()}")
    print(f"Wrote {output_path}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-dir", type=Path, default=Path("document/ProjectSource"))
    parser.add_argument("--mapping", type=Path, default=Path("document/field_mapping.csv"))
    parser.add_argument("--output", type=Path, default=Path("reports/indicator_guide_verification.csv"))
    args = parser.parse_args()
    verify(args.source_dir, args.mapping, args.output)


if __name__ == "__main__":
    main()
