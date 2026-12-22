"""Driver-based five-year plan, starting from a company's last reported year.

Cost structure is fitted from the company's own history: expenses = fixed + variable × sales (least squares over the years held),
which gives the operating leverage that drives every what-if. All other drivers start at the company's recent average.
The same arithmetic runs in the browser (cfocopilot/engine.js); a test checks the two agree.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, replace
from decimal import Decimal, localcontext

from .fin import CTX, Company, div

D = Decimal
ZERO = D(0)


@dataclass(frozen=True)
class Drivers:
    growth: Decimal              # yearly revenue growth
    variable_cost: Decimal       # expenses per rupee of sales that move with sales
    fixed_cost: Decimal          # ₹ crore a year in the base year
    fixed_inflation: Decimal     # yearly rise in fixed costs
    dep_rate: Decimal            # depreciation / opening fixed assets
    capex_pct: Decimal           # capex / sales
    wc_days: Decimal             # net working capital, in days of sales
    interest_rate: Decimal       # interest / average borrowings
    tax_rate: Decimal
    payout: Decimal              # dividends / net profit
    years: int = 5

    def as_floats(self) -> dict:
        return {k: (float(v) if isinstance(v, Decimal) else v) for k, v in asdict(self).items()}


@dataclass
class Fit:
    fixed: Decimal
    variable: Decimal
    r2: Decimal
    method: str


def fit_costs(c: Company) -> Fit:
    """Marginal cost ratio from year-on-year changes: Δexpenses = variable × Δsales (least squares through the origin).
    Fixed cost is what is left of last year's expenses. Falls back to all-variable if the split is not sensible."""
    ys = c.years
    ds = [c.v("sales", b) - c.v("sales", a) for a, b in zip(ys, ys[1:], strict=False)]
    de = [c.v("expenses", b) - c.v("expenses", a) for a, b in zip(ys, ys[1:], strict=False)]
    with localcontext(CTX):
        v = sum(x * y for x, y in zip(ds, de, strict=True)) / sum(x * x for x in ds)
        ss_tot = sum(y * y for y in de)
        ss_res = sum((y - v * x) ** 2 for x, y in zip(ds, de, strict=True))
        r2 = 1 - ss_res / ss_tot
    fixed = c.v("expenses") - v * c.v("sales")
    if not (D(0) < v < D(1)) or fixed < 0:
        return Fit(ZERO, div(c.v("expenses"), c.v("sales")), r2, "all costs treated as variable (the fitted split was not sensible)")
    return Fit(fixed, v, r2, f"marginal cost ratio from year-on-year changes, FY{ys[0]}-FY{c.last}")


def implied_wc_days(c: Company) -> Decimal:
    """Working capital absorbed per rupee of extra sales over the last five years, from cash flow, in days of sales:
    (Σ EBITDA − Σ tax − Σ operating cash flow) / (sales growth over the period) × 365."""
    ys = c.years[-6:]
    used = ys[1:]
    tax = sum(max(c.v("pbt", y), ZERO) * max(c.v("tax_pct", y), ZERO) / 100 for y in used)
    absorbed = sum(c.v("ebitda", y) for y in used) - tax - sum(c.v("cfo", y) for y in used)
    growth = c.v("sales", ys[-1]) - c.v("sales", ys[0])
    if growth <= 0:
        return c.v("debtor_days") + c.v("inventory_days") - c.v("payable_days")
    days = div(absorbed, growth) * 365
    return min(max(days, D(-60)), D(365)).quantize(D(1))


def base_drivers(c: Company) -> tuple[Drivers, Fit]:
    ys = c.years[-4:]
    g = div(c.v("sales", ys[-1]), c.v("sales", ys[0])) ** (D(1) / D(len(ys) - 1)) - 1 if c.v("sales", ys[0]) > 0 else ZERO
    g = min(max(g, ZERO), D("0.2"))
    f = fit_costs(c)
    # restate fixed cost at today's level so last year's expenses are matched exactly
    fixed, var = f.fixed, f.variable
    prev = c.years[-2]
    dep_rate = div(c.v("depreciation"), c.v("fixed_assets", prev)) if c.v("fixed_assets", prev) > 0 else ZERO
    capex = div(sum(-c.v("cfi", y) for y in ys[1:]), sum(c.v("sales", y) for y in ys[1:]))
    wc = implied_wc_days(c)
    avg_debt = (c.v("borrowings") + c.v("borrowings", prev)) / 2
    rate = div(c.v("interest"), avg_debt) if avg_debt > 0 else D("0.09")
    rate = min(rate, D("0.25"))     # finance costs include guarantee and LC charges, so this can exceed bank rates
    tax = c.v("tax_pct") / 100 if D(0) < c.v("tax_pct") < 50 else D("0.25")
    payout = D("0.25")
    return Drivers(g, var, fixed, D("0.05"), dep_rate, max(capex, ZERO), wc, rate, tax, payout), f


def project(c: Company, d: Drivers) -> list[dict]:
    """Year-by-year plan. Surplus cash repays debt first, then builds cash; a shortfall is borrowed."""
    sales, fixed = c.v("sales"), d.fixed_cost
    fa = c.v("fixed_assets") + c.v("cwip")
    debt, cash = c.v("borrowings"), c.v("investments")
    wc = sales * d.wc_days / 365
    rows = []
    with localcontext(CTX):
        for t in range(1, d.years + 1):
            sales = sales * (1 + d.growth)
            fixed = fixed * (1 + d.fixed_inflation)
            expenses = fixed + d.variable_cost * sales
            ebitda = sales - expenses
            dep = fa * d.dep_rate
            interest = debt * d.interest_rate
            pbt = ebitda - dep - interest
            tax = pbt * d.tax_rate if pbt > 0 else ZERO
            np_ = pbt - tax
            new_wc = sales * d.wc_days / 365
            capex = sales * d.capex_pct
            cfo = ebitda - tax - (new_wc - wc)
            dividends = np_ * d.payout if np_ > 0 else ZERO
            free = cfo - capex - interest - dividends
            if free >= 0:
                repay = min(free, debt)
                debt -= repay
                cash += free - repay
            else:
                draw = -free - min(cash, -free)
                cash -= min(cash, -free)
                debt += draw
            fa = fa + capex - dep
            wc = new_wc
            rows.append({"year": c.last + t, "sales": sales, "expenses": expenses, "ebitda": ebitda, "margin": div(ebitda, sales), "dep": dep,
                         "interest": interest, "pbt": pbt, "tax": tax, "net_profit": np_, "cfo": cfo, "capex": capex, "dividends": dividends,
                         "free_cash": free, "debt": debt, "cash": cash, "net_debt": debt - cash,
                         "net_debt_ebitda": div(debt - cash, ebitda) if ebitda > 0 else None,
                         "interest_cover": div(ebitda, interest) if interest > 0 else None})
    return rows


SCENARIOS = {
    "Base": {},
    "Upside": {"growth": D("0.03"), "variable_cost": D("-0.01")},
    "Downside": {"growth": D("-0.05"), "variable_cost": D("0.02")},
    "Stress": {"growth": D("-0.10"), "variable_cost": D("0.04"), "interest_rate": D("0.02")},
}


def scenario(d: Drivers, name: str) -> Drivers:
    kw = {k: getattr(d, k) + v for k, v in SCENARIOS[name].items()}
    return replace(d, **kw)


def sensitivity(c: Company, d: Drivers, horizon: int = 3) -> list[dict]:
    """Change in year-`horizon` net profit and net debt when one driver moves; sorted by impact (a tornado)."""
    base = project(c, d)[horizon - 1]
    moves = [("growth", D("0.02"), "Revenue growth ±2 points"), ("variable_cost", D("0.01"), "Variable cost ±1 point of sales"),
             ("fixed_inflation", D("0.03"), "Fixed-cost inflation ±3 points"), ("wc_days", D("15"), "Working capital ±15 days"),
             ("capex_pct", D("0.01"), "Capex ±1 point of sales"), ("interest_rate", D("0.02"), "Interest rate ±2 points")]
    out = []
    for key, step, label in moves:
        up = project(c, replace(d, **{key: getattr(d, key) + step}))[horizon - 1]
        dn = project(c, replace(d, **{key: getattr(d, key) - step}))[horizon - 1]
        out.append({"driver": label, "np_up": up["net_profit"] - base["net_profit"], "np_down": dn["net_profit"] - base["net_profit"],
                    "nd_up": up["net_debt"] - base["net_debt"], "nd_down": dn["net_debt"] - base["net_debt"]})
    out.sort(key=lambda r: -max(abs(r["np_up"]), abs(r["np_down"])))
    return out


def break_even(c: Company, d: Drivers) -> Decimal | None:
    """Sales at which next year's profit before tax is zero, holding fixed costs, depreciation and interest."""
    margin = 1 - d.variable_cost
    if margin <= 0:
        return None
    fixed_next = d.fixed_cost * (1 + d.fixed_inflation)
    dep = (c.v("fixed_assets") + c.v("cwip")) * d.dep_rate
    interest = c.v("borrowings") * d.interest_rate
    return div(fixed_next + dep + interest, margin)


def operating_leverage(d: Drivers, sales: Decimal) -> Decimal | None:
    contribution = sales * (1 - d.variable_cost)
    ebitda = contribution - d.fixed_cost
    return div(contribution, ebitda) if ebitda > 0 else None
