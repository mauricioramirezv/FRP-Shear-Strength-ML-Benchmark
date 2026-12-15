"""Generate campaign-exclusion inputs from the frozen verified cohort.

Rows retain their original data-layer labels. Exclusion is a new analysis
scenario, not a correction to the experimental measurements.
"""
from pathlib import Path
import hashlib
import json

import pandas as pd


def main():
    data = Path(__file__).resolve().parent
    source = data / "verified_53.csv"
    df = pd.read_csv(source)
    assert len(df) == 53 and df.row_id.is_unique
    assert set(df.study_id) == {f"S{i}" for i in range(1, 9)}
    records = []
    for campaign, expected in (("S3", 49), ("S5", 45), ("S8", 47)):
        out = data / f"verified_without_{campaign}.csv"
        selected = df.loc[df.study_id.ne(campaign)].copy()
        assert len(selected) == expected and selected.study_id.nunique() == 7
        selected.to_csv(out, index=False)
        records.append({
            "file": out.name, "excluded_campaign": campaign,
            "n": len(selected), "n_campaigns": selected.study_id.nunique(),
            "excluded_row_ids": df.loc[df.study_id.eq(campaign), "row_id"].tolist(),
            "sha256": hashlib.sha256(out.read_bytes()).hexdigest(),
        })
    audit = data / "audit"
    audit.mkdir(parents=True, exist_ok=True)
    report = {
        "source": "data/verified_53.csv",
        "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "method": "Filter the verified data by campaign; preserve all remaining cells and row order.",
        "scenarios": records,
    }
    (audit / "campaign_exclusion_inputs.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
