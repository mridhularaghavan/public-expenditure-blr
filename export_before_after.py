#!/usr/bin/env python3
"""
Export a before/after view of the road history deconstruction.

    python3 export_before_after.py

BEFORE = ped-map/data/works.json, Govindarajanagar set only.
         Work-centric. One row per work. Road identity taken from the
         page-1 header, which lists every street in the ward.

AFTER  = ped-map/data/roads.json + documents.json.
         Road-centric. Road identity from Segment_No cross-checked against
         section 3. Segments assigned to roads individually.

Writes ped-map/out/before_after.xlsx and one CSV per sheet.
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "out"
OUT.mkdir(exist_ok=True)


def load(name):
    """`works.json` moved to data/retired/ when the 62-work build was dropped.
    It is still the BEFORE column, so look there too."""
    for d in ("data", "data/retired"):
        p = ROOT / d / name
        if p.exists():
            return json.loads(p.read_text())
    raise SystemExit(f"{name} not found in data/ or data/retired/")


def main() -> None:
    works = [w for w in load("works.json")
             if w.get("source") == "Govindarajanagar set"]
    roads = load("roads.json")
    docs = load("documents.json")

    # ---------------------------------------------------------- BEFORE
    before = []
    for w in works:
        sid = w.get("street_id") or ""
        before.append({
            "job_number": w["job_number"],
            "ward_no": w.get("ward_no"),
            "ward_name": w.get("ward_name"),
            "street_id_as_stored": sid,
            "street_id_count": len([x for x in sid.split(",") if x.strip()]),
            "segment_no": w.get("segment_no") or "",
            "n_segments": w.get("n_segments"),
            "mapped_len_m": w.get("mapped_len"),
            "sanctioned": w.get("sanctioned"),
            "contractor": w.get("contractor"),
            "dlp_status": w.get("dlp_status"),
            "roads_this_work_touches": 1,
            "problem": ("street_id holds a list of streets — cannot group"
                        if "," in sid else
                        "street_id empty" if not sid else ""),
        })
    before_df = pd.DataFrame(before).sort_values("job_number")

    # ---------------------------------------------------------- AFTER: roads
    road_rows = []
    for r in roads["roads"]:
        s = r["summary"]
        road_rows.append({
            "road_id": r["road_id"],
            "road_name": r["name"],
            "name_from": r["name_method"],
            "identity_method": r["identity"]["method"],
            "identity_confidence": r["identity"]["confidence"],
            "ward_no": r["ward_no"],
            "ward_name": r["ward_name"],
            "zone": r["zone"],
            "n_works": s["n_works"],
            "n_segments": r["n_segments"],
            "length_m": r["length_m"],
            "first_work": s["first_work_date"],
            "last_work": s["last_work_date"],
            "years_between": (
                int(s["last_work_date"][:4]) - int(s["first_work_date"][:4])
                if s["first_work_date"] and s["last_work_date"] else None),
            "sanctioned_total_of_works": s["sanctioned_total_of_works"],
            "contractors": " | ".join(s["contractors"]),
            "work_types": " | ".join(s["work_types"]),
            "dlp_status": s["dlp_status"],
            "jobs": " | ".join(w["job_number"] for w in r["works"]),
        })
    roads_df = pd.DataFrame(road_rows).sort_values(
        ["n_works", "n_segments"], ascending=False)

    # ---------------------------------------------------------- AFTER: segments
    seg_rows = []
    for r in roads["roads"]:
        for w in r["works"]:
            for s in w["segments_here"]:
                seg_rows.append({
                    "road_id": r["road_id"],
                    "road_name": r["name"],
                    "identity_method": r["identity"]["method"],
                    "identity_confidence": r["identity"]["confidence"],
                    "job_number": w["job_number"],
                    "work_primary_street_id": w["primary_street_id"],
                    "is_primary_road_of_this_work":
                        w["primary_street_id"] == r["road_id"],
                    "seg_no": s["n"],
                    "length_m": s["len"],
                    "from_landmark": s["frm"],
                    "to_landmark": s["to"],
                    "work_done": s["work"],
                    "start_lng": s["a"][0], "start_lat": s["a"][1],
                    "end_lng": s["b"][0], "end_lat": s["b"][1],
                    "length_check_passed": s["length_check"],
                    "length_ratio": s["length_ratio"],
                    "work_order_date": w["work_order_date"],
                    "contractor": w["contractor"],
                    "sanctioned": w["sanctioned"],
                    "dlp_to": w["dlp_to"],
                    "dlp_status": w["dlp_status"],
                })
    segs_df = pd.DataFrame(seg_rows).sort_values(["road_id", "job_number", "seg_no"])

    # ---------------------------------------------------------- COMPARE
    per_work = {}
    for r in roads["roads"]:
        for w in r["works"]:
            d = per_work.setdefault(w["job_number"], {
                "roads": [], "primary": w["primary_street_id"], "segs": 0})
            d["roads"].append(r["road_id"])
            d["segs"] += len(w["segments_here"])

    cmp_rows = []
    for b in before:
        j = b["job_number"]
        a = per_work.get(j, {"roads": [], "primary": None, "segs": 0})
        cmp_rows.append({
            "job_number": j,
            "BEFORE_street_id": b["street_id_as_stored"] or "(empty)",
            "BEFORE_street_id_count": b["street_id_count"],
            "BEFORE_roads": 1,
            "BEFORE_segments": b["n_segments"],
            "AFTER_primary_street_id": a["primary"] or "(none on sheet)",
            "AFTER_roads": len(a["roads"]),
            "AFTER_segments": a["segs"],
            "AFTER_road_ids": " | ".join(sorted(a["roads"])),
            "street_id_was_wrong":
                bool(a["primary"]) and a["primary"] not in
                b["street_id_as_stored"].split(","),
            "segments_gained": a["segs"] - (b["n_segments"] or 0),
        })
    cmp_df = pd.DataFrame(cmp_rows).sort_values("job_number")

    # ---------------------------------------------------------- HISTORY
    # A work's total mapped length, across every road it touches. Needed to
    # say how much of a work landed on one particular road.
    work_total_m = {}
    for r in roads["roads"]:
        for w in r["works"]:
            work_total_m[w["job_number"]] = work_total_m.get(w["job_number"], 0.0) \
                + sum(s["len"] or 0 for s in w["segments_here"])

    hist_rows = []
    for r in roads["roads"]:
        if r["summary"]["n_works"] < 2:
            continue
        for w in r["works"]:
            m = docs["money"].get(w["job_number"], {})
            dl = docs["documents"].get(w["job_number"], [])
            hist_rows.append({
                "road_id": r["road_id"],
                "road_name": r["name"],
                "identity_confidence": r["identity"]["confidence"],
                "work_order_date": w["work_order_date"],
                "job_number": w["job_number"],
                "work_done": " | ".join(w["work_types"]),
                "contractor": w["contractor"],
                "sanctioned": w["sanctioned"],
                "paid_gross": m.get("gross_paid"),
                "paid_net": m.get("net_paid"),
                "n_bills": m.get("n_bills"),
                "dlp_from": w["dlp_from"],
                "dlp_to": w["dlp_to"],
                "dlp_status": w["dlp_status"],
                "n_documents": len(dl),
                # These are the segment NUMBERS printed on the sheet, not a
                # count. Segment numbers are not consecutive, so "13" means
                # row 13 of that work's table, not thirteen segments.
                "n_segments_on_this_road": len(w["segments_here"]),
                "segment_numbers_on_this_road":
                    " ".join(str(s["n"]) for s in w["segments_here"]),
                "length_on_this_road_m":
                    round(sum(s["len"] or 0 for s in w["segments_here"]), 1),
                "work_total_mapped_m": round(work_total_m[w["job_number"]], 1),
                "share_of_work_length_pct": (
                    round(100 * sum(s["len"] or 0 for s in w["segments_here"])
                          / work_total_m[w["job_number"]], 1)
                    if work_total_m.get(w["job_number"]) else None),
                # An ESTIMATE, not a figure from any document. It splits the
                # sanction by length. Real roads do not cost the same per
                # metre, so treat it as an order of magnitude only.
                "sanctioned_prorata_ESTIMATE": (
                    round(w["sanctioned"] * sum(s["len"] or 0 for s in w["segments_here"])
                          / work_total_m[w["job_number"]])
                    if w.get("sanctioned") and work_total_m.get(w["job_number"]) else None),
            })
    hist_df = pd.DataFrame(hist_rows).sort_values(
        ["road_id", "work_order_date"])

    sheets = {
        "1 BEFORE works": before_df,
        "2 AFTER roads": roads_df,
        "3 AFTER segments": segs_df,
        "4 COMPARE per work": cmp_df,
        "5 ROAD HISTORIES": hist_df,
    }
    xlsx = OUT / "before_after.xlsx"
    with pd.ExcelWriter(xlsx, engine="openpyxl") as xl:
        for name, df in sheets.items():
            df.to_excel(xl, sheet_name=name[:31], index=False)
            ws = xl.sheets[name[:31]]
            ws.freeze_panes = "A2"
            for col in ws.columns:
                width = max((len(str(c.value)) for c in col if c.value), default=8)
                ws.column_dimensions[col[0].column_letter].width = min(width + 2, 46)

    for name, df in sheets.items():
        df.to_csv(OUT / f"{name.replace(' ', '_').lower()}.csv", index=False)

    print(f"wrote {xlsx}")
    for name, df in sheets.items():
        print(f"  {name:<20} {len(df):>4} rows")
    print("\nheadline:")
    print(f"  BEFORE  {len(before_df)} works, each shown as one thing")
    print(f"  AFTER   {len(roads_df)} roads, "
          f"{int((roads_df.n_works > 1).sum())} with more than one work")
    print(f"  street id was wrong for {int(cmp_df.street_id_was_wrong.sum())} "
          f"of {len(cmp_df)} works")
    print(f"  segments recovered: {int(cmp_df.segments_gained.sum())}")


if __name__ == "__main__":
    main()
