from decimal import Decimal as D
from pathlib import Path

import pytest

from cfocopilot import plan
from cfocopilot.cli import build_site, main
from cfocopilot.fin import load

ROOT = Path(__file__).resolve().parent.parent
U = load(ROOT / "data")


def test_base_drivers_match_last_year():
    for c in U.values():
        d, _ = plan.base_drivers(c)
        assert abs(d.fixed_cost + d.variable_cost * c.v("sales") - c.v("expenses")) < D("0.0001")


def test_cost_fit_is_sensible_or_falls_back():
    for c in U.values():
        f = plan.fit_costs(c)
        assert D(0) < f.variable < D(1) and f.fixed >= 0


def test_implied_working_capital_by_hand():
    c = U["KEC"]
    ys = [2022, 2023, 2024, 2025, 2026]
    tax = sum(max(c.v("pbt", y), D(0)) * max(c.v("tax_pct", y), D(0)) / 100 for y in ys)
    absorbed = sum(c.v("ebitda", y) for y in ys) - tax - sum(c.v("cfo", y) for y in ys)
    assert plan.implied_wc_days(c) == (absorbed / (c.v("sales", 2026) - c.v("sales", 2021)) * 365).quantize(D(1))


def test_plan_ties_out():
    c = U["CENTURYPLY"]
    d, _ = plan.base_drivers(c)
    rows = plan.project(c, d)
    debt0, cash0 = c.v("borrowings"), c.v("investments")
    for r in rows:
        assert abs(r["ebitda"] - r["dep"] - r["interest"] - r["tax"] - r["net_profit"]) < D("1e-9")
        nd_change = (r["debt"] - r["cash"]) - (debt0 - cash0)
        assert abs(nd_change + r["free_cash"]) < D("1e-9")      # every rupee of free cash moves net debt one for one
        debt0, cash0 = r["debt"], r["cash"]


def test_scenarios_order():
    c = U["KAJARIACER"]
    d, _ = plan.base_drivers(c)
    np = {s: plan.project(c, plan.scenario(d, s))[-1]["net_profit"] for s in plan.SCENARIOS}
    assert np["Upside"] > np["Base"] > np["Downside"] > np["Stress"]


def test_sensitivity_signs():
    c = U["KPIL"]
    d, _ = plan.base_drivers(c)
    s = {r["driver"]: r for r in plan.sensitivity(c, d)}
    assert s["Revenue growth ±2 points"]["np_up"] > 0 > s["Revenue growth ±2 points"]["np_down"]
    assert s["Interest rate ±2 points"]["np_up"] <= 0
    assert s["Working capital ±15 days"]["nd_up"] > 0


def test_break_even_gives_zero_pbt():
    c = U["CERA"]
    d, _ = plan.base_drivers(c)
    be = plan.break_even(c, d)
    fixed = d.fixed_cost * (1 + d.fixed_inflation)
    pbt = be * (1 - d.variable_cost) - fixed - (c.v("fixed_assets") + c.v("cwip")) * d.dep_rate - c.v("borrowings") * d.interest_rate
    assert abs(pbt) < D("1e-9")


def test_browser_engine_matches_python(tmp_path):
    pw = pytest.importorskip("playwright.sync_api")
    build_site(tmp_path)
    c = U["KEC"]
    d, _ = plan.base_drivers(c)
    py = plan.project(c, d)
    with pw.sync_playwright() as p:
        try:
            b = p.chromium.launch()
        except Exception:
            pytest.skip("no browser")
        pg = b.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto((tmp_path / "KEC.html").as_uri())
        js = pg.evaluate("() => project(P.base, P.drivers)")
        assert not errs
        b.close()
    for a, r in zip(js, py, strict=True):
        for k in ("sales", "net_profit", "debt", "cash", "free_cash"):
            assert abs(a[k] - float(r[k])) < 0.01, (r["year"], k)


def test_cli(capsys):
    assert main(["plan", "kec", "--scenario", "Downside", "--set", "wc_days=150"]) == 0
    assert "Downside plan" in capsys.readouterr().out
    with pytest.raises(SystemExit):
        main(["plan", "KEC", "--set", "colour=1"])
