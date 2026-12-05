# PED: proposed folder structure

Proposal, not yet done (5 Dec 2026). Moves happen in P2, one small PR at a
time. Each move passes only when the refactor check shows the site unchanged:
`python3 -m ped.checks.golden_build`.

## The rule: one home per kind of file

| Question | Home |
|---|---|
| Does the live site serve it? | `web/` |
| Does the older site serve it? | top level for now (open question below) |
| Is it code? | `ped/` |
| Is it data a person made or froze? | `data/` |
| Is it data a model or script made, and small? | `data/extracted/` or `data/site/` |
| Is it big, or can it be downloaded again? | `cache/` (not in git) |
| Is it about the project? | `docs/` |

## The tree

```
ped-map/
├── web/                        the live site (public-expenditure-blr). DONE 5 Dec 2026
│   ├── index.html  work.html  work/*.json  img/
│   ├── fill_ours.py            fills the pages from data/site/
│   └── vercel.json  .vercelignore     must stay
│
├── index.html  site/  wiki/  api/     the older site (public-expenditure). Stays here for now
│
├── ped/                        all Python, one package
│   ├── config.py               every path in one place (PED_DATA_DIR). DONE
│   ├── rules.py  privacy.py  models.py                                DONE
│   ├── sources/                load and hash-check payments, tenders, job codes
│   ├── extract/
│   │   ├── lib/                shared: Gemini client, render, fetch, state, JSON repair
│   │   ├── prompts/            one file per document: rh, cc, wo6, wo7, wo9, sanction…
│   │   ├── schemas/            one Pydantic schema per document
│   │   └── runs/               one thin script per run: cc_wo6_all, wo9_scan, parks_lakes…
│   ├── lists/                  road job list, sectors, twin sectors, title cleaning (v1 DONE)
│   ├── link/                   tender links, tender→job, package check, awarded placing
│   ├── geo/                    ward overlap, roads, OSM match, places, map index
│   ├── build/                  build_site and the other build_*.py, review_gate
│   ├── export/                 CSV, workbook, processed release, DATA.md
│   └── checks/                 privacy scan, meaning check, refactor check (DONE); check_numbers
│
├── data/                       tracked; small; changes are reviewed
│   ├── site/                   BUILT by build_site.py; served by the older site, read by web/
│   ├── lists/                  frozen lists (road_job_list_v1.csv…), overrides
│   ├── corrections/            cc_, amount_, agreement_, origin_corrections.json (DONE 5 Dec 2026)
│   ├── extracted/<run>/        model outputs + that run's README
│   ├── intermediate/           roads.json, contracts.json, ward_overlap.json…
│   ├── boundaries/             ward maps
│   ├── processed/              CSV release, DATA.md, datapackage.json
│   ├── raw/MANIFEST.csv        names + SHA-256 only, no files
│   └── retired/
│
├── explainers/                 explainer pages and source PDFs. DONE 5 Dec 2026
├── cache/                      git-ignored: PDFs, PNGs, parquet, xlsx (about 5 GB)
├── tests/                      unit tests, meaning check tests (DONE); fixtures/
├── tools/chat/                 dev_server, run_tests, test_set
├── docs/
│   ├── engineering-plan.md  folder-structure.md
│   ├── architecture.md  runbook.md  contributing.md
│   ├── findings/               FINDINGS-*.md (one moved 5 Dec 2026)
│   ├── design/                 DESIGN.md, DESIGN-LOG.md (moved 5 Dec 2026); new-8-nov prototypes later
│   ├── product/                PRD notes
│   └── history/                SESSION-*, notes (moved 5 Dec 2026); nov8-facts-mac.md later
├── .github/workflows/checks.yml                                       DONE
└── README.md  CLAUDE.md  CONTEXT.md  NUMBERS.md  SITE_DATA.md
    pyproject.toml  requirements.txt  requirements-dev.txt                DONE
```

## What changes most

| Today | Problem | New home |
|---|---|---|
| `pipeline/<run>/` holds code, outputs and caches together | You cannot tell code from output | Code → `ped/extract/runs/`. Outputs → `data/extracted/<run>/`. Caches → `cache/<run>/` |
| About 15 `build_*.py` and helpers in the top folder | Mixed with site files and notes | `ped/build/`, `ped/geo/`, `ped/lists/` |
| Hand fixes spread across `pipeline/` | Easy to miss | `data/corrections/` |
| Notes (`FINDINGS-*`, `SESSION-*`, PRD) in the top folder | Hard to find what is current | `docs/` |
| `.gitignore` ignores every `*.md` by default | New docs are silently left out of git | Explicit rules; `docs/` tracked |

## Removed from `main`
- **Old road-first app:** `app.js`, `style.css`, `discover.*`, `landmarks.html`.
  Kept on branch `archive/road-first-2026-10-31`.
- **On one Mac only, not in git (owner decides):** `data/site 2/`,
  `data/site 3/` (Finder copies); `204-24-000002/` (sample PDFs, would go to `cache/samples/`).

## What stays the same
- Every public address on both sites.
- Site code inside `web/` and `site/`.
- The tech stack.

## Open questions
- **Where the older site goes.** Moving it into its own folder (for example
  `web-older/`) means changing that Vercel project's root folder too. Until
  then it stays at the top, kept tidy by `.vercelignore`.
- **The other-Mac run workflow.** Runs are sent through `pipeline/<name>/`
  today. After the move they use `ped/extract/runs/<name>.py`, with outputs in
  `data/extracted/<name>/`. `CLAUDE.md` needs a matching edit.

## Suggested move order
1. `docs/`
2. `data/corrections/`
3. `ped/`, one area at a time (build, geo, lists, link, export, extract)
4. `cache/`
5. The older site, last, and only after its Vercel setting is agreed.
