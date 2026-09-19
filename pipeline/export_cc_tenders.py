"""Flatten the completion-certificate and tender-link reads into CSVs.

Reads  pipeline/cc/completion.json, pipeline/tender_link/links.json
       and data/contracts.json
Writes out/6_completion.csv, out/7_tender_links.csv and out/8_contracts.csv

All amounts are integers in rupees.
"""
import csv, json, pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "out"


def rupees(v):
    """Amounts are integers in rupees. The vision reads come back as floats."""
    return "" if v is None else int(round(float(v)))


def blank(v):
    return "" if v is None else v


def completion():
    cc = json.loads((ROOT / "pipeline/cc/completion.json").read_text())
    cols = ["job_number", "sanctioned", "agreed", "final_cost", "paid_net",
            "excess", "saving", "completion_date", "statement", "verdict", "note"]
    rows = []
    for w in cc["works"]:
        rows.append({
            "job_number": w["job"],
            "sanctioned": rupees(w["sanctioned"]),
            "agreed": rupees(w["agreed"]),
            "final_cost": rupees(w["final_cost"]),
            "paid_net": rupees(w["paid_net"]),
            "excess": rupees(w["excess"]),
            "saving": rupees(w["saving"]),
            "completion_date": blank(w["completion_date"]),
            "statement": blank(w["statement"]),
            "verdict": w["verdict"],
            "note": blank(w["note"]),
        })
    rows.sort(key=lambda r: r["job_number"])
    write(OUT / "6_completion.csv", cols, rows)
    return len(rows), cc["counts"]


def tender_links():
    tl = json.loads((ROOT / "pipeline/tender_link/links.json").read_text())
    cols = ["job_number", "indent", "method", "confidence", "tender_number",
            "title", "estimated_value", "published", "status"]
    rows = []
    for job, v in sorted(tl.items()):
        for t in v.get("tenders", []):
            rows.append({
                "job_number": job,
                "indent": v["indent"],
                "method": v["method"],
                "confidence": v["confidence"],
                "tender_number": t["tender_number"],
                "title": " ".join(t["title"].split()),
                "estimated_value": rupees(t["estimated_value"]),
                "published": blank(t["published"]),
                "status": blank(t["status"]),
            })
    write(OUT / "7_tender_links.csv", cols, rows)
    return len(rows), len(tl)


def contracts():
    c = json.loads((ROOT / "data/contracts.json").read_text())
    cols = ["job_number", "sanctioned", "contract_value", "discount_pct", "agreement_date",
            "contractor_on_agreement", "contractor_on_road_history",
            "tender_notification_numbers", "tender_indent", "paid_net", "paid_gross",
            "net_vs_contract", "payment_flag", "method", "confidence", "n_candidates"]
    rows = []
    for job, v in sorted(c["contracts"].items()):
        rows.append({
            "job_number": v["job_number"],
            "sanctioned": rupees(v["sanctioned"]),
            "contract_value": rupees(v["contract_value"]),
            "discount_pct": blank(v["discount_pct"]),
            "agreement_date": blank(v["agreement_date"]),
            "contractor_on_agreement": joined(v["contractor_on_agreement"]),
            "contractor_on_road_history": blank(v["contractor_on_road_history"]),
            "tender_notification_numbers": joined(v["tender_notification_numbers"]),
            "tender_indent": blank(v["tender_indent"]),
            "paid_net": rupees(v["paid_net"]),
            "paid_gross": rupees(v["paid_gross"]),
            "net_vs_contract": blank(v["net_vs_contract"]),
            "payment_flag": blank(v["payment_flag"]),
            "method": v["method"],
            "confidence": v["confidence"],
            "n_candidates": len(v.get("candidates") or []),
        })
    write(OUT / "8_contracts.csv", cols, rows)
    return len(rows), c["counts"]


def joined(v):
    """A list field becomes one cell. The pipe survives a CSV reader; a comma does not."""
    return " | ".join(str(x) for x in v) if v else ""


def write(path, cols, rows):
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    n, counts = completion()
    print(f"6_completion.csv    {n} works  {counts}")
    n, jobs = tender_links()
    print(f"7_tender_links.csv  {n} tender rows across {jobs} jobs")
    n, counts = contracts()
    print(f"8_contracts.csv     {n} jobs  {counts}")
