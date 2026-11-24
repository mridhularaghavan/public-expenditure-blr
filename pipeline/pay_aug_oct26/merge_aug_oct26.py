#!/usr/bin/env python3
"""Merge the Aug-Oct 2026 reads with the existing per-document CSVs.

    .venv/bin/python pipeline/pay_aug_oct26/merge_aug_oct26.py      (from ped-map)

Reads:  data/lists/extracted/0*.csv          (bills to 31 Jul 2026, v1 road jobs)
        pipeline/pay_aug_oct26/extracted_aug_oct26.csv   (bills 1 Aug - 31 Oct 2026)
Writes: pipeline/pay_aug_oct26/merged_to_oct26.xlsx   one tab per document type.
Does NOT touch data/lists/extracted/ or the site.

Rules
- New rows take the old column names where the field is the same.
  Fields only the new run has (asset_name, agreement_number ...) are appended.
- `batch` says where a row came from. `sector` is blank on old rows (all roads).
- A duplicate file on ANOTHER job is copied in from its original read
  (it is a real document for that job). A duplicate on the SAME job is dropped.
- An old "no document read" row is dropped when the job now has a new read
  of that document type.
- Key columns work_order_number / tender_number / tender_method /
  tender_confidence stay blank on new rows. They come from link steps not yet
  run on this batch. What the page prints is in the "(printed)" columns.
- Sanction and estimate amounts are not exported, same as export_doc_csvs.py.
- WO-9 has no old CSV, so its tab holds Aug-Oct reads only.
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
MAP = HERE.parent.parent
OLD = MAP / "data" / "lists" / "extracted"
NEW = HERE / "extracted_aug_oct26.csv"
OUT = HERE / "merged_to_oct26.xlsx"

OLD_BATCH = "bills to 31 Jul 2026"
NEW_BATCH = "bills 1 Aug - 31 Oct 2026"
KEYS = ["job_number", "work_name", "work_order_number",
        "tender_number", "tender_method", "tender_confidence"]

# new doc_ field -> old column name, per document type
RENAME = {
    "WB-CC": {"job_number": "job_number_on_page", "work_name": "work_name_on_page"},
    "WO-2": {"work_name": "work_name_on_page"},
    "WO-7": {"work_order_number": "work_order_number (printed)",
             "issuing_office": "office", "work_order_date": "wo_date",
             "contractor_name": "contractor",
             "tender_approved_amount": "approved_amount_rs",
             "percentage_above_below_sr": "percentage_vs_sr",
             "percentage_below_sr": "percentage_vs_sr",
             "tender_number": "tender_number_printed",
             "job_number": "job_on_page"},
    "WO-6": {"tender_number": "tender_number (printed)",
             "tender_indent": "work_indent",
             "work_name": "work_name_on_page",
             "job_number": "job_number_on_page"},
}
DROP = {"WO-2": {"sanctioned_amount", "estimate_amount", "ward"}}
TABS = [("01_road_history", "WB-RH"), ("02_completion_certificate", "WB-CC"),
        ("03_sanction", "WO-2"), ("04_work_order_wo7", "WO-7"),
        ("05_agreement_wo6", "WO-6"), ("06_tender_docs_wo9", "WO-9")]


def read_old(name: str) -> pd.DataFrame:
    p = OLD / f"{name}.csv"
    if not p.exists():
        return pd.DataFrame(columns=KEYS + ["read_status"])
    df = pd.read_csv(p, dtype=str, keep_default_na=False)
    # repeated headers (WO-7 work_order_number, WO-6 tender_number) -> "(printed)"
    df.columns = [c.replace(".1", " (printed)") if c.endswith(".1") else c
                  for c in df.columns]
    return df


def new_rows() -> pd.DataFrame:
    d = pd.read_csv(NEW, dtype=str, keep_default_na=False)
    # find each row's state key (job + url) so duplicates can reach their original
    state = json.loads((HERE / "state.json").read_text())
    by_url_job = {(v.get("url"), v.get("job")): k for k, v in state.items()}
    d["key"] = [by_url_job.get((u, j), "") for u, j in zip(d["url"], d["job"])]
    docs = d.set_index("key")
    doc_cols = [c for c in d.columns if c.startswith("doc_")]

    keep = []
    for _, r in d.iterrows():
        if r["read"] == "duplicate":
            orig = r["duplicate_of"]
            if orig.split("__")[0] == r["job"] or orig not in docs.index:
                continue                      # same job: same paper twice
            src = docs.loc[orig]
            if isinstance(src, pd.DataFrame):
                src = src.iloc[0]
            for c in doc_cols:
                r[c] = src[c]
            r["read"] = "ok (copy of " + orig.split("__")[0] + ")"
        keep.append(r)
    return pd.DataFrame(keep)


def base(r, read_status: str) -> dict:
    return {"job_number": r["job"], "work_name": r["name_of_work"],
            "work_order_number": "", "tender_number": "",
            "tender_method": "", "tender_confidence": "",
            "read_status": read_status, "batch": NEW_BATCH,
            "sector": r["sector"], "job_status": r["job_status"],
            "job_confidence": r["job_confidence"], "key_warning": r["key_warning"],
            "slot": r["slot"], "filename": r["filename"], "url": r["url"]}


def shape(slot: str, g: pd.DataFrame) -> list[dict]:
    out = []
    ren, drop = RENAME.get(slot, {}), DROP.get(slot, set())
    for _, r in g.iterrows():
        status = "read" if r["read"].startswith("ok") else r["read"]
        if r["read"].startswith("ok (copy"):
            status = r["read"].replace("ok", "read")
        if slot == "WB-RH":
            try:
                sheets = json.loads(r.get("doc_sheets") or "[]")
            except json.JSONDecodeError:
                sheets = []
            if not sheets:
                row = base(r, status)
                row["source_file"] = r["filename"]
                out.append(row)
            for i, s in enumerate(sheets, 1):
                row = base(r, status)
                row.update({"source_file": r["filename"], "sheet": i,
                            "work_name_on_sheet": s.get("work_name"),
                            "n_segments": len(s.get("segments") or [])})
                for k, v in s.items():
                    if k in ("work_name", "segments"):
                        continue
                    row[k] = json.dumps(v, ensure_ascii=False) if isinstance(v, (list, dict)) else v
                out.append(row)
            continue
        row = base(r, status)
        for c in [c for c in g.columns if c.startswith("doc_")]:
            k = c[4:]
            if k in drop or k == "error" or r[c] == "":
                continue
            row[ren.get(k, k)] = r[c]
        if slot == "WO-6":
            row["read_by"] = "model, Aug-Oct 2026 run (24 Nov 2026)"
        out.append(row)
    return out


def main():
    new = new_rows()
    summary = []
    with pd.ExcelWriter(OUT, engine="openpyxl") as xw:
        for tab, slot in TABS:
            old = read_old(tab)
            old.insert(old.columns.get_loc("read_status") + 1, "batch", OLD_BATCH)
            add = pd.DataFrame(shape(slot, new[new["slot"] == slot]))
            if add.empty:
                add = pd.DataFrame(columns=old.columns)
            read_jobs = set(add.loc[add["read_status"].str.startswith("read"), "job_number"])
            stale = (old["read_status"] == "no document read") & old["job_number"].isin(read_jobs)
            old = old[~stale]
            cols = list(old.columns) + [c for c in add.columns if c not in old.columns]
            merged = pd.concat([old, add], ignore_index=True)[cols].fillna("")
            merged.to_excel(xw, sheet_name=tab, index=False)
            summary.append({"tab": tab, "old rows": len(old), "dropped placeholders": int(stale.sum()),
                            "new rows": len(add), "total rows": len(merged),
                            "jobs": merged["job_number"].nunique()})
        s = pd.DataFrame(summary)
        s.to_excel(xw, sheet_name="00_read_me", index=False, startrow=len(__doc__.splitlines()) + 1)
        pd.DataFrame({"notes": __doc__.strip().splitlines()}).to_excel(
            xw, sheet_name="00_read_me", index=False)
    print(s.to_string(index=False))
    print(f"-> {OUT}")


if __name__ == "__main__":
    main()
