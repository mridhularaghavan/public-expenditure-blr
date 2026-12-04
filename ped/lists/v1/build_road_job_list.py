"""Frozen road-job list v1: every FY23-26 job in payments_live gets one status.

Statuses: Road / Mixed road package / Non-road / Unclear.
A job that also has drains, lights or buildings is Mixed, never removed.

Run from the project root:  python3 out/road_job_list/build_road_job_list.py
"""
import re, json, hashlib
import pandas as pd

SRC = "data/payments_live.parquet"
OUT = "out/road_job_list"
FYS = ["23", "24", "25", "26"]

# Old rule (build_targets.py, the ~2,105 list). Kept only to reconcile.
OLD_KW = r"road|pothole|footpath|asphalt|resurfac|white.?topping"
OLD_EX = r"street ?light|name ?board"

# Road work that names its own object. No address reading needed.
ROAD_WORK = re.compile(
    r"asphalt|re-?asphalt|resurfac|re-?carpet|pot ?holes?|white.?topp?ing|foot ?paths?|"
    r"kerb|bituminous|\bdbm\b|\bb\.?c\b|tarring|milling|mastic|carriage ?way|"
    r"road ?(works?|restor\w*|cutting|widen\w*|repair\w*|maint\w*|improve\w*|humps?|marking|"
    r"infra\w*|development|formation|network)|"
    r"\bc\.?c\.? roads?|cement concrete roads?|pavement|paver|road surface|walkways?|"
    r"junction improve\w*|\bmedians?\b|missing link|"
    r"\bsip\b|trench|dug ?up", re.I)

# Work that is not a road. Address words like "5th Main Road" are not here.
NON_ROAD = {
    "drain":      r"drains?|\bswd\b|culverts?|storm water|vented dam|\bslab drain",
    "light":      r"street ?lights?|lighting|light fittings|electrical|high ?mast|\bled\b|\bslm\b",
    "building":   r"buildings?|school|college|hospital|dispensar|maternity|community hall|"
                  r"anganwadi|library|office building|crematori|burial|toilet|e-?toilet|"
                  r"\bgym\b|compound wall|stadium|auditorium|hostel|\bphc\b|clinic|bhavan\w*|"
                  r"dhyana ?mandir\w*|tailoring|glass house|control room|premises|temple",
    # "Garden", "Lake" and "Tank" are often place names (S K Garden, Sarakki Lake).
    "park_lake":  r"\bparks?\b|playground|horticultur|tree (?:plant|prun|cut)\w*|plantation|"
                  r"(?:develop\w*|rejuvenat\w*|maint\w*|improve\w*|fencing|desilt\w*)"
                  r"(?: of| to| the| at){0,2} (?:\w+ ){0,3}lakes?\b",
    "water_waste":r"water supply|drinking water|borewell|bore ?well|sewer|sewage|\bugd\b|"
                  r"garbage|solid waste|\bswm\b|desilt|silt|pump ?set|\bstp\b|aquifer|rain ?water",
    "other":      r"name ?boards?|cctv|signage|statue|cattle|dog|mosquito|fogging",
}
NON_ROAD_RX = {k: re.compile(v, re.I) for k, v in NON_ROAD.items()}

# Words that make "X road" an address, not the thing being built.
ADDR_PREP = {"on", "at", "near", "in", "along", "behind", "opposite", "opp", "via",
             "from", "between", "adjacent", "beside", "off", "towards", "abutting", "nr",
             "including", "covering", "across", "throughout"}
# Flyovers and underpasses read like roads: object if a work verb leads to them.
ROAD_TOKENS = {"road", "roads", "rd", "flyover", "flyovers", "underpass", "underpasses"}
WORK_VERB = re.compile(
    r"^(improve\w*|develop\w*|asphalt\w*|maint\w*|repair\w*|construct\w*|restor\w*|"
    r"widen\w*|resurfac\w*|concret\w*|upgrad\w*|re-?construct\w*|strengthen\w*|"
    r"rehabilit\w*|formation|laying|providing|patch\w*|filling|black-?topp\w*|"
    r"comprehensive|re-?laying|beautif\w*|white-?topp\w*|tar\w*)$", re.I)
NON_ROAD_WORD = re.compile("|".join(NON_ROAD.values()), re.I)

ROAD_CATS = re.compile(r"pothole|arterial|road|flyover|white topping|\bsip\b", re.I)
NONROAD_CATS = re.compile(r"lake|\bslm\b|swd|electrical|building|horticulture|\bswm\b", re.I)


# "road dug up due to BWSSB water supply" is road work; drop the cause phrase.
CAUSE = re.compile(r"(?:due to|dug by|damaged by|cut by|caused by|by)\s+(?:the\s+)?"
                   r"(?:bwssb|bescom|gail|kptcl|bmrcl|ofc|telecom)[^,;|.]*", re.I)


def clean(text, ward_names):
    """Remove ward names and utility-cause phrases so they do not read as work."""
    for w in ward_names:
        if len(w) > 3:
            text = re.sub(re.escape(w), " ", text, flags=re.I)
    return CAUSE.sub(" ", text)


def road_as_object(text):
    """True if any 'road' in the text is the object of a work verb, not an address."""
    toks = re.findall(r"[A-Za-z][A-Za-z\-\.]*|\d+\w*", text)
    for i, t in enumerate(toks):
        low = t.lower().strip(".")
        if low not in ROAD_TOKENS:
            continue
        window = toks[max(0, i - 8):i][::-1]
        for k, back in enumerate(window):
            b = back.lower().strip(".")
            if b in ADDR_PREP:
                break                # "drain on 5th Main Road"
            after_and = k > 0 and window[k - 1].lower() in ("and", "&")
            if k > 0 and low != "roads" and not after_and and NON_ROAD_WORD.fullmatch(b):
                break                # "street light ... road"; "School road" is a name
            if WORK_VERB.match(b):
                return True          # "asphalting of 1st Main Road"
        else:
            if low == "roads":
                return True          # "Drains and Roads in ward 12": plural is the object
    return False


def classify(text, cats, ward_names):
    text = clean(text, ward_names)
    road_hits = sorted({m.group(0).lower() for m in ROAD_WORK.finditer(text)})
    obj = road_as_object(text)
    non = sorted(k for k, rx in NON_ROAD_RX.items() if rx.search(text))
    has_road = bool(road_hits) or obj
    has_road_word = bool(re.search(r"\broads?\b|\brd\b", text, re.I))
    road_cat = any(ROAD_CATS.search(c) for c in cats)
    nonroad_cat = any(NONROAD_CATS.search(c) for c in cats)

    if has_road and non:
        return ("Mixed road package", "description", "high" if obj or road_hits else "medium",
                f"road work ({', '.join(road_hits) or 'road as object'}) + {', '.join(non)}")
    if has_road:
        return ("Road", "description", "high",
                f"road work ({', '.join(road_hits) or 'road as object'})")
    if non:
        why = "road only as address" if has_road_word else "no road work"
        # "road only as address" is the call most worth a human check.
        return ("Non-road", "description", "medium" if has_road_word else "high",
                f"{', '.join(non)}; {why}")
    # Description says nothing usable. Fall back to the budget line.
    if road_cat and not nonroad_cat:
        return ("Road", "category", "low", "description silent; road budget line: " + "; ".join(cats))
    if nonroad_cat and not road_cat:
        return ("Non-road", "category", "low", "description silent; non-road budget line: " + "; ".join(cats))
    return ("Unclear", "none", "none",
            "road word only as address" if has_road_word else "description names no work type")


def main():
    p = pd.read_parquet(SRC)
    p["fy"] = p.job_number.str.split("-").str[1]
    s = p[p.fy.isin(FYS)].copy()
    s["gross_amount"] = pd.to_numeric(s.gross_amount, errors="coerce")

    def uniq(x):
        return " || ".join(dict.fromkeys(v.strip() for v in x.dropna().astype(str) if v.strip()))

    g = s.groupby("job_number")
    j = pd.DataFrame({
        "fy": g.fy.first(),
        "ward_number": g.ward_number.agg(uniq),
        "ward_scheme": g.ward_scheme.agg(uniq),
        "ward_name": g.ward_name.agg(uniq),
        "zone": g.zone.agg(uniq),
        "ddo_names": g.ddo_name.agg(uniq),
        "n_ddo": g.ddo_name.nunique(),
        "contractors": g.contractor_name.agg(uniq),
        "categories": g.category.agg(uniq),
        "n_bills": g.size(),
        "gross_paid_rs": g.gross_amount.sum().round().astype("int64"),
        "first_rtgs": g.rtgs_date.min(),
        "last_rtgs": g.rtgs_date.max(),
        "descriptions": g.work_description.agg(uniq),
        "work_order_titles": g.work_order_title.agg(uniq),
    })
    old_txt = g.work_description.agg(lambda x: " ".join(x.dropna().astype(str)))
    j["in_old_2105"] = old_txt.str.contains(OLD_KW, case=False) & ~old_txt.str.contains(OLD_EX, case=False)

    res = [classify(d + " || " + t, [c for c in cats.split(" || ") if c], wn.split(" || "))
           for d, t, cats, wn in zip(j.descriptions, j.work_order_titles, j.categories, j.ward_name)]
    j[["status", "method", "confidence", "reason"]] = pd.DataFrame(res, index=j.index)
    # One job number can be two works in two ward schemes. Flag, do not split yet.
    j["key_warning"] = (j.ward_scheme.str.contains(r"\|\|") | (j.n_ddo > 1)).map(
        {True: "job number has >1 office or ward scheme; may be 2 works", False: ""})

    j = j.reset_index()
    order = ["job_number", "status", "method", "confidence", "reason", "in_old_2105",
             "fy", "ward_number", "ward_scheme", "ward_name", "zone", "ddo_names", "n_ddo",
             "key_warning", "contractors", "categories", "n_bills", "gross_paid_rs",
             "first_rtgs", "last_rtgs", "descriptions", "work_order_titles"]
    j = j[order].sort_values(["status", "job_number"])
    j.to_csv(f"{OUT}/road_job_list_v1.csv", index=False)

    src_sha = hashlib.sha256(open(SRC, "rb").read()).hexdigest()
    summary = {
        "version": "v1",
        "source": SRC, "source_sha256": src_sha,
        "source_last_rtgs": str(s.rtgs_date.max()),
        "fy_prefixes": FYS,
        "jobs": len(j),
        "status_counts": j.status.value_counts().to_dict(),
        "status_by_method": j.groupby(["status", "method"]).size().rename("n").reset_index().to_dict("records"),
        "old_2105_by_status": j[j.in_old_2105].status.value_counts().to_dict(),
        "new_road_or_mixed_not_in_old": int(((j.status.isin(["Road", "Mixed road package"])) & ~j.in_old_2105).sum()),
        "paid_rs_by_status": j.groupby("status").gross_paid_rs.sum().to_dict(),
        "key_warnings": int((j.key_warning != "").sum()),
    }
    json.dump(summary, open(f"{OUT}/summary_v1.json", "w"), indent=2, default=int)
    print(json.dumps(summary, indent=2, default=int))


if __name__ == "__main__":
    main()
