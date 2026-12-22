"""Company financials: load, check and query, in exact Decimal maths.

The data file is long format (symbol, fy, metric, value) in ₹ crore, in the layout of Screener.in's
annual tables, so a user can add any company by exporting the same rows.
Every load runs the accounting identities; a company that fails them is refused, not guessed at.
"""
from __future__ import annotations

import csv
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Context, Decimal, localcontext
from pathlib import Path

CTX = Context(prec=40, rounding=ROUND_HALF_UP)
ZERO = Decimal(0)

METRICS = ("sales", "expenses", "ebitda", "other_income", "interest", "depreciation", "pbt", "tax_pct", "net_profit", "eps",
           "equity_capital", "reserves", "borrowings", "other_liabilities", "total_liabilities", "fixed_assets", "cwip",
           "investments", "other_assets", "total_assets", "cfo", "cfi", "cff", "debtor_days", "inventory_days", "payable_days")


class DataError(ValueError):
    pass


@dataclass
class Company:
    symbol: str
    name: str
    sector: str
    price: Decimal
    market_cap: Decimal
    price_date: str
    data: dict[int, dict[str, Decimal]] = field(default_factory=dict)

    @property
    def years(self) -> list[int]:
        return sorted(self.data)

    @property
    def last(self) -> int:
        return self.years[-1]

    def v(self, metric: str, fy: int | None = None) -> Decimal:
        fy = fy or self.last
        try:
            return self.data[fy][metric]
        except KeyError as e:
            raise DataError(f"{self.symbol}: no {metric} for FY{fy}") from e

    def has(self, fy: int) -> bool:
        return fy in self.data

    # derived figures
    def equity(self, fy: int | None = None) -> Decimal:
        return self.v("equity_capital", fy) + self.v("reserves", fy)

    def shares_cr(self) -> Decimal:
        """Shares outstanding in crore, from market cap / price (the source gives no share count)."""
        return div(self.market_cap, self.price)

    def ev(self) -> Decimal:
        """Market cap + borrowings - investments (investments stand in for cash; the source has no cash line)."""
        return self.market_cap + self.v("borrowings") - self.v("investments")

    def margin(self, fy: int | None = None) -> Decimal:
        return div(self.v("ebitda", fy), self.v("sales", fy))

    def series(self, metric: str) -> list[tuple[int, Decimal]]:
        return [(y, self.data[y][metric]) for y in self.years]


def div(a: Decimal, b: Decimal) -> Decimal:
    if b == 0:
        raise ZeroDivisionError("division by zero in a financial ratio")
    with localcontext(CTX):
        return a / b


def q(v: Decimal, places: int = 2) -> Decimal:
    return v.quantize(Decimal(1).scaleb(-places), ROUND_HALF_UP)


def pct(v: Decimal, places: int = 1) -> str:
    return f"{q(v * 100, places)}%"


def crore(v: Decimal, places: int = 0) -> str:
    from finengine.numbers import group_indian
    sign = "−" if v < 0 else ""
    return f"{sign}₹{group_indian(q(abs(v), places), places)} cr"


def check(c: Company) -> list[str]:
    """Accounting identities each year. Source figures are rounded to ₹1 crore, so ±3 is allowed."""
    errs = []
    for y in c.years:
        m = c.data[y]
        tests = (("liabilities add up", m["equity_capital"] + m["reserves"] + m["borrowings"] + m["other_liabilities"], m["total_liabilities"]),
                 ("assets add up", m["fixed_assets"] + m["cwip"] + m["investments"] + m["other_assets"], m["total_assets"]),
                 ("balance sheet balances", m["total_liabilities"], m["total_assets"]),
                 ("PBT ties to EBITDA", m["ebitda"] + m["other_income"] - m["interest"] - m["depreciation"], m["pbt"]),
                 ("EBITDA = sales - expenses", m["sales"] - m["expenses"], m["ebitda"]))
        for name, a, b in tests:
            if abs(a - b) > 3:
                errs.append(f"FY{y}: {name} fails ({a} vs {b})")
    return errs


def load(data_dir: Path) -> dict[str, Company]:
    with open(data_dir / "companies.csv", newline="", encoding="utf-8") as f:
        cos = {r["symbol"]: Company(r["symbol"], r["name"], r["sector"], Decimal(r["price"]), Decimal(r["market_cap"]), r["price_date"])
               for r in csv.DictReader(f)}
    with open(data_dir / "financials.csv", newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            cos[r["symbol"]].data.setdefault(int(r["fy"]), {})[r["metric"]] = Decimal(r["value"])
    for c in cos.values():
        missing = [m for y in c.years for m in METRICS if m not in c.data[y]]
        if missing:
            raise DataError(f"{c.symbol}: missing {sorted(set(missing))}")
        errs = check(c)
        if errs:
            raise DataError(f"{c.symbol} fails accounting checks: {errs[:3]}")
    return cos
