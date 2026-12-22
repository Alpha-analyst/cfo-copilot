"""cfocopilot: command line.

    cfocopilot plan KEC                                   base plan in the terminal
    cfocopilot plan KEC --scenario Downside
    cfocopilot plan KEC --set growth=0.06 --set wc_days=150
    cfocopilot site                                       rebuild docs/ (interactive pages)
"""
from __future__ import annotations

import argparse
from dataclasses import fields, replace
from decimal import Decimal
from pathlib import Path

from . import plan, site
from .fin import crore, load, pct, q

ROOT = Path(__file__).resolve().parent.parent
DATA, DOCS = ROOT / "data", ROOT / "docs"


def build_site(out: Path = DOCS) -> list[Path]:
    cos = list(load(DATA).values())
    out.mkdir(parents=True, exist_ok=True)
    paths = []
    for c in cos:
        p = out / f"{c.symbol}.html"
        p.write_text(site.render_company(c), encoding="utf-8")
        paths.append(p)
    (out / "index.html").write_text(site.render_index(cos), encoding="utf-8")
    (out / ".nojekyll").write_text("", encoding="utf-8")
    return paths


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="cfocopilot", description="Driver-based plans and what-if scenarios.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("plan")
    p.add_argument("symbol")
    p.add_argument("--scenario", choices=list(plan.SCENARIOS), default="Base")
    p.add_argument("--set", action="append", default=[], help="driver=value, e.g. growth=0.06")
    sub.add_parser("site")
    a = ap.parse_args(argv)
    if a.cmd == "site":
        print(f"wrote {len(build_site()) + 1} pages to {DOCS}")
        return 0
    u = load(DATA)
    c = u.get(a.symbol.upper())
    if not c:
        raise SystemExit(f"{a.symbol} is not in the data ({', '.join(u)})")
    d, fit = plan.base_drivers(c)
    d = plan.scenario(d, a.scenario)
    names = {f.name for f in fields(plan.Drivers)}
    for kv in a.set:
        k, _, v = kv.partition("=")
        if k not in names:
            raise SystemExit(f"unknown driver {k!r}; choose from {', '.join(sorted(names))}")
        d = replace(d, **{k: int(v) if k == "years" else Decimal(v)})
    rows = plan.project(c, d)
    print(f"{c.name}: {a.scenario} plan from FY{c.last}  (growth {pct(d.growth)}, variable cost {pct(d.variable_cost)}, "
          f"fixed ₹{q(d.fixed_cost, 0)} cr, working capital {q(d.wc_days, 0)} days)")
    print(f"{'':10}" + "".join(f"{'FY' + str(r['year']):>14}" for r in rows))
    for label, k in (("Sales", "sales"), ("EBITDA", "ebitda"), ("Net profit", "net_profit"), ("Free cash", "free_cash"), ("Net debt", "net_debt")):
        print(f"{label:10}" + "".join(f"{crore(r[k]):>14}" for r in rows))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
