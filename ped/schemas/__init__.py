"""Schemas for incoming data: what a new pull must look like before we use it.

One file per kind of data. Each has `check(obj) -> Report`:
    stops  - the value is clearly broken; nothing from this pull goes in
    flags  - unusual but possibly real; it goes in and is shown to Mridhula

Applies to new pulls only. Data already held (bills to 31 Oct 2026, pulled
16 Nov) is not re-checked (Mridhula, 16 Dec 2026). Plain-words version:
docs/schemas.md.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Report:
    rows: int = 0
    stops: list = field(default_factory=list)   # (row index or None, field, message)
    flags: list = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.stops

    def summary(self) -> str:
        out = [f"{self.rows} rows: {len(self.stops)} stop, {len(self.flags)} flag"]
        for kind, items in (("STOP", self.stops), ("FLAG", self.flags)):
            for i, f, m in items[:50]:
                out.append(f"  {kind} row {i if i is not None else '-'} {f}: {m}")
            if len(items) > 50:
                out.append(f"  ... {len(items) - 50} more {kind.lower()}s")
        return "\n".join(out)


class SchemaError(ValueError):
    """Raised by `require` when a pull has any stop."""


def require(report: Report) -> Report:
    if not report.ok:
        raise SchemaError(report.summary())
    return report
