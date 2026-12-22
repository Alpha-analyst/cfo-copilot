"""Interactive planning pages: drivers on the left, the plan, chart and copilot notes update as they move."""
from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path

from . import plan
from .fin import Company, crore, pct, q
from .web import CSS, e, table

HERE = Path(__file__).parent
FOOT = ("Base-year figures: Screener.in annual tables (compiled from company filings). Drivers start at each company's own recent record; "
        "projections are a planning tool, not a forecast or advice. "
        '<a href="https://github.com/Alpha-analyst/cfo-copilot">github.com/Alpha-analyst/cfo-copilot</a>')


def _f(v):
    return float(v) if isinstance(v, Decimal) else v


def company_payload(c: Company) -> dict:
    d, fit = plan.base_drivers(c)
    return {
        "symbol": c.symbol, "name": c.name, "sector": c.sector, "last": c.last,
        "base": {"sales": _f(c.v("sales")), "expenses": _f(c.v("expenses")), "fixed_assets": _f(c.v("fixed_assets") + c.v("cwip")),
                 "borrowings": _f(c.v("borrowings")), "investments": _f(c.v("investments")), "last": c.last,
                 "net_profit": _f(c.v("net_profit")), "ebitda": _f(c.v("ebitda"))},
        "drivers": d.as_floats(), "fit": {"method": fit.method, "r2": _f(fit.r2), "fixed": _f(fit.fixed), "variable": _f(fit.variable)},
        "scenarios": {k: {kk: _f(vv) for kk, vv in v.items()} for k, v in plan.SCENARIOS.items()},
        "history": [{"year": y, "sales": _f(c.v("sales", y)), "net_profit": _f(c.v("net_profit", y)), "borrowings": _f(c.v("borrowings", y))}
                    for y in c.years[-6:]],
    }


def render_company(c: Company) -> str:
    p = company_payload(c)
    d, fit = plan.base_drivers(c)
    tor = plan.sensitivity(c, d)
    tmax = max(max(abs(r["np_up"]), abs(r["np_down"])) for r in tor) or Decimal(1)
    tor_rows = "".join(f"""<tr><td>{e(r['driver'])}</td><td style="width:50%"><div style="position:relative;height:14px">
      <i style="position:absolute;left:50%;width:1px;top:-2px;bottom:-2px;background:var(--line)"></i>
      {_bar(r['np_down'], tmax)}{_bar(r['np_up'], tmax)}</div></td>
      <td class="n">{crore(r['np_down'])} / {crore(r['np_up'])}</td></tr>""" for r in tor)
    be = plan.break_even(c, d)
    dol = plan.operating_leverage(d, c.v("sales"))
    fit_note = (f"Costs fitted as ₹{q(fit.fixed, 0)} crore fixed + {pct(fit.variable)} of sales ({e(fit.method)}, R² {q(fit.r2, 2)})."
                if fit.fixed > 0 else
                f"Over FY{c.years[0]}-FY{c.last} this company's costs rose at least as fast as its sales, so annual figures show no fixed-cost base "
                f"({e(fit.method)}). Use the fixed-cost slider to explore operating leverage.")
    js = (HERE / "engine.js").read_text(encoding="utf-8")
    data = json.dumps(p).replace("</", "<\\/")
    sliders = [("growth", "Revenue growth", -0.2, 0.4, 0.005, "pct"), ("fixed_share", "Fixed share of costs", 0, 0.6, 0.01, "pct"),
               ("fixed_inflation", "Fixed-cost inflation", 0, 0.15, 0.005, "pct"), ("wc_days", "Working capital (days of extra sales)", -60, 365, 5, "days"),
               ("capex_pct", "Capex (% of sales)", 0, 0.2, 0.0025, "pct"), ("interest_rate", "Interest rate on debt", 0.04, 0.25, 0.0025, "pct"),
               ("payout", "Dividend payout", 0, 1, 0.05, "pct"), ("margin_shift", "Variable-cost change (points of sales)", -0.05, 0.08, 0.0025, "pts")]
    slider_html = "".join(f"""<label class="drv"><span>{e(lab)} <b id="v_{k}"></b></span>
      <input type="range" id="s_{k}" min="{lo}" max="{hi}" step="{st}" data-kind="{kind}"></label>""" for k, lab, lo, hi, st, kind in sliders)
    hist_rows = [[str(h["year"]), crore(Decimal(str(h["sales"]))), crore(Decimal(str(h["net_profit"]))), crore(Decimal(str(h["borrowings"])))] for h in p["history"]]
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(c.name)}: CFO Copilot plan</title><meta name="description" content="Driver-based plan and what-if scenarios for {e(c.name)}.">
<link rel="preconnect" href="https://fonts.googleapis.com"><link href="https://fonts.googleapis.com/css2?family=Instrument+Sans:wght@400;500;600&display=swap" rel="stylesheet">
<style>{CSS}
.layout{{display:grid;grid-template-columns:300px minmax(0,1fr);gap:24px;align-items:start}}
.side{{position:sticky;top:16px}}
.drv{{display:block;padding:10px 16px;border-bottom:1px solid var(--line)}}
.drv span{{display:flex;justify-content:space-between;font-size:13px;color:var(--ink-2)}}
.drv b{{color:var(--ink);font-weight:600}}
.drv input{{width:100%;accent-color:var(--primary)}}
.scen{{display:flex;gap:6px;flex-wrap:wrap;padding:12px 16px;border-bottom:1px solid var(--line)}}
button.sc{{font:inherit;font-size:13px;border:1px solid var(--line);background:#fff;border-radius:6px;padding:5px 10px;cursor:pointer}}
button.sc[aria-pressed=true]{{background:var(--primary-soft);border-color:var(--primary);color:var(--primary)}}
button.sc:focus-visible,input:focus-visible{{outline:2px solid var(--primary);outline-offset:2px}}
.notes li{{margin:4px 0}}
svg text{{font:12px "Instrument Sans",system-ui,sans-serif;fill:var(--muted)}}
@media (max-width:900px){{.layout{{grid-template-columns:1fr}}.side{{position:static}}}}
</style></head><body><div class="wrap">
<div class="crumb"><a href="index.html">CFO Copilot</a> / {e(c.symbol)}</div>
<h1>{e(c.name)}: five-year plan</h1>
<p class="lede">Starts from FY{c.last} reported figures. Move a driver or pick a scenario; the plan, chart and notes update at once.</p>
<div class="layout" style="margin-top:24px">
<aside class="panel side" style="margin-top:0"><div class="panel-head"><h2>Drivers</h2></div>
<div class="scen" role="group" aria-label="Scenario">{''.join(f'<button class="sc" data-s="{k}">{k}</button>' for k in plan.SCENARIOS)}</div>
{slider_html}<div class="pad"><button class="sc" id="reset">Reset to company record</button></div></aside>
<main>
<section class="panel" style="margin-top:0"><div class="kpis" id="kpis"></div></section>
<section class="panel"><div class="panel-head"><h2>Copilot notes</h2><p>Read from the plan as it stands</p></div><div class="pad"><ul class="notes" id="notes" style="margin:0;padding-left:18px"></ul></div></section>
<section class="panel"><div class="panel-head"><h2>Net profit and net debt</h2><p>₹ crore · history (grey) and plan</p></div><div class="pad"><svg id="chart" viewBox="0 0 760 260" width="100%" role="img" aria-label="Net profit and net debt by year"></svg></div></section>
<section class="panel"><div class="panel-head"><h2>Plan</h2><p>₹ crore</p></div><div class="scroll" id="plan"></div></section>
<section class="panel"><div class="panel-head"><h2>What matters most</h2><p>Change in FY{c.last + 3} net profit when one driver moves (base drivers)</p></div>
<div class="scroll"><table><thead><tr><th>Driver</th><th class="n" style="text-align:center">red: driver lower · green: driver higher</th><th class="n">lower / higher</th></tr></thead><tbody>{tor_rows}</tbody></table></div></section>
<section class="panel"><div class="grid2"><div class="pad"><h3>Cost structure</h3><p class="calc" style="margin:0">{fit_note}</p>
<p class="calc">Break-even sales next year: {crore(be) if be else 'n.m.'} (FY{c.last} sales {crore(c.v('sales'))}). Operating leverage: {q(dol, 2) if dol else 'n.m.'}x.</p></div>
<div><div class="panel-head"><h3 style="margin:0">Recent history</h3></div>{table(['FY', 'Sales', 'Net profit', 'Borrowings'], hist_rows)}</div></div></section>
<section class="panel"><div class="pad note">How the plan works: expenses = fixed costs (rising with inflation) + variable cost × sales. Depreciation is a share of
opening fixed assets; capex adds to them. Working capital grows with sales at the days shown, which start at what the last five years of
cash flow absorbed per rupee of extra sales. Surplus cash repays debt first, then builds cash; a shortfall is borrowed. Interest is charged
on opening debt. Starting drivers come from the company's own record; change them to plan.</div></section>
</main></div><footer>{FOOT}</footer></div>
<script id="data" type="application/json">{data}</script>
<script>{js}</script>
<script>{PAGE_JS}</script></body></html>"""


def _bar(v: Decimal, vmax: Decimal) -> str:
    w = float(abs(v) / vmax * 50)
    left = 50 if v >= 0 else 50 - w
    col = "var(--ok)" if v >= 0 else "var(--error)"
    return f'<i style="position:absolute;top:2px;height:10px;left:{left:.1f}%;width:{w:.1f}%;background:{col};border-radius:2px"></i>'


PAGE_JS = r"""
const P = JSON.parse(document.getElementById('data').textContent);
const B = P.base, D0 = P.drivers;
const cr = v => (v < 0 ? '−' : '') + '₹' + Math.abs(Math.round(v)).toLocaleString('en-IN') + ' cr';
const pc = v => (v * 100).toFixed(1) + '%';
const baseShare = D0.fixed_cost / B.expenses;
let st;
function reset(scen) {
  st = {growth: D0.growth, fixed_share: baseShare, fixed_inflation: D0.fixed_inflation, wc_days: D0.wc_days, capex_pct: D0.capex_pct,
        interest_rate: D0.interest_rate, payout: D0.payout, margin_shift: 0};
  const s = P.scenarios[scen] || {};
  if (s.growth) st.growth += s.growth;
  if (s.variable_cost) st.margin_shift += s.variable_cost;
  if (s.interest_rate) st.interest_rate += s.interest_rate;
  document.querySelectorAll('button.sc[data-s]').forEach(b => b.setAttribute('aria-pressed', b.dataset.s === scen));
  for (const k in st) document.getElementById('s_' + k).value = st[k];
  run();
}
function drivers() {
  const fixed = st.fixed_share * B.expenses;
  const variable = (B.expenses - fixed) / B.sales + st.margin_shift;
  return Object.assign({}, D0, {growth: st.growth, fixed_cost: fixed, variable_cost: variable, fixed_inflation: st.fixed_inflation,
    wc_days: st.wc_days, capex_pct: st.capex_pct, interest_rate: st.interest_rate, payout: st.payout});
}
function run() {
  for (const k in st) {
    const el = document.getElementById('s_' + k), v = st[k];
    document.getElementById('v_' + k).textContent = el.dataset.kind === 'days' ? Math.round(v) + ' days' : (el.dataset.kind === 'pts' ? (v >= 0 ? '+' : '') + (v * 100).toFixed(2) + ' pts' : pc(v));
  }
  const rows = project(B, drivers()), last = rows[rows.length - 1];
  const peak = rows.reduce((a, r) => r.net_debt > a.net_debt ? r : a, rows[0]);
  const minCov = rows.filter(r => r.interest_cover !== null).reduce((a, r) => a === null || r.interest_cover < a.interest_cover ? r : a, null);
  document.getElementById('kpis').innerHTML = [
    [cr(last.sales), 'FY' + last.year + ' sales'], [cr(last.net_profit), 'FY' + last.year + ' net profit'],
    [pc(last.margin), 'EBITDA margin'], [cr(last.net_debt), 'net debt at FY' + last.year],
    [minCov ? minCov.interest_cover.toFixed(1) + 'x' : 'no debt', 'lowest interest cover']].map(([v, l]) => `<div class="kpi"><b>${v}</b><span>${l}</span></div>`).join('');
  const notes = [];
  const rate = (B.net_profit > 0 && last.net_profit > 0) ? ` (${((Math.pow(last.net_profit / B.net_profit, 1 / rows.length) - 1) * 100).toFixed(1)}% a year)` : '';
  notes.push(`Net profit goes from ${cr(B.net_profit)} in FY${B.last} to ${cr(last.net_profit)} in FY${last.year}${rate} on ${pc(st.growth)} revenue growth.`);
  if (peak.net_debt > 0) notes.push(`Net debt peaks at ${cr(peak.net_debt)} in FY${peak.year}${peak.net_debt_ebitda !== null ? `, ${peak.net_debt_ebitda.toFixed(1)}x EBITDA` : ''}.`);
  else notes.push(`The plan stays net cash every year; by FY${last.year} cash exceeds debt by ${cr(-last.net_debt)}.`);
  const weak = rows.find(r => r.interest_cover !== null && r.interest_cover < 2);
  if (weak) notes.push(`Interest cover falls to ${weak.interest_cover.toFixed(1)}x in FY${weak.year}, below the 2x a lender would usually require.`);
  const lev = rows.find(r => r.net_debt_ebitda !== null && r.net_debt_ebitda > 3);
  if (lev) notes.push(`Net debt passes 3x EBITDA in FY${lev.year}: plan for a covenant waiver or new equity before then.`);
  const loss = rows.find(r => r.net_profit < 0);
  if (loss) notes.push(`The company makes a loss in FY${loss.year}.`);
  const neg = rows.filter(r => r.free_cash < 0);
  if (neg.length) notes.push(`Free cash flow after interest and dividends is negative in ${neg.length} of ${rows.length} years (working capital and capex outrun profit).`);
  const share = drivers().fixed_cost / (B.expenses);
  if (share > 0.05) notes.push(`With ${pc(share)} of costs fixed, a 1% change in sales moves EBITDA by about ${(B.sales * (1 - drivers().variable_cost) / (B.sales - B.expenses) ).toFixed(1)}%.`);
  document.getElementById('notes').innerHTML = notes.map(n => `<li>${n}</li>`).join('');
  const lines = [['Sales', 'sales'], ['EBITDA', 'ebitda'], ['EBITDA margin', 'margin', 'p'], ['Depreciation', 'dep'], ['Interest', 'interest'], ['Tax', 'tax'],
                 ['Net profit', 'net_profit'], ['Operating cash flow', 'cfo'], ['Capex', 'capex'], ['Dividends', 'dividends'], ['Free cash after interest and dividends', 'free_cash'],
                 ['Debt', 'debt'], ['Cash and investments', 'cash'], ['Net debt / EBITDA', 'net_debt_ebitda', 'x'], ['Interest cover', 'interest_cover', 'x']];
  document.getElementById('plan').innerHTML = '<table><thead><tr><th></th>' + rows.map(r => `<th class="n">FY${r.year}</th>`).join('') + '</tr></thead><tbody>' +
    lines.map(([l, k, f]) => `<tr><td>${l}</td>` + rows.map(r => `<td class="n">${r[k] === null ? '–' : f === 'p' ? pc(r[k]) : f === 'x' ? r[k].toFixed(2) + 'x' : cr(r[k])}</td>`).join('') + '</tr>').join('') + '</tbody></table>';
  chart(rows);
}
function chart(rows) {
  const H = P.history.map(h => ({year: h.year, np: h.net_profit, nd: null})), F = rows.map(r => ({year: r.year, np: r.net_profit, nd: r.net_debt}));
  const all = H.concat(F), vals = all.flatMap(p => [p.np, p.nd]).filter(v => v !== null);
  const lo = Math.min(0, ...vals), hi = Math.max(...vals) || 1, W = 760, Hh = 260, L = 64, R = 12, T = 12, Bm = 28;
  const x = i => L + i * (W - L - R) / (all.length - 1), y = v => T + (hi - v) * (Hh - T - Bm) / (hi - lo);
  const path = (pts, key) => pts.map((p, i) => p[key] === null ? '' : `${i === 0 || pts[i - 1][key] === null ? 'M' : 'L'}${x(p.i).toFixed(1)},${y(p[key]).toFixed(1)}`).join('');
  all.forEach((p, i) => p.i = i);
  let s = `<line x1="${L}" x2="${W - R}" y1="${y(0)}" y2="${y(0)}" stroke="#E4E7EC"/>`;
  [lo, (lo + hi) / 2, hi].forEach(v => s += `<text x="${L - 8}" y="${y(v) + 4}" text-anchor="end">${Math.round(v).toLocaleString('en-IN')}</text>`);
  all.forEach((p, i) => { if (i % 2 === 0 || i === all.length - 1) s += `<text x="${x(i)}" y="${Hh - 8}" text-anchor="middle">FY${String(p.year).slice(2)}</text>`; });
  s += `<rect x="${x(H.length - 1)}" y="${T}" width="${x(all.length - 1) - x(H.length - 1)}" height="${Hh - T - Bm}" fill="#F6F7F9"/>`;
  s += `<path d="${path(all.slice(0, H.length), 'np')}" fill="none" stroke="#98A2B3" stroke-width="2"/>`;
  s += `<path d="${path(all.slice(H.length - 1), 'np')}" fill="none" stroke="#1570EF" stroke-width="2.5"/>`;
  s += `<path d="${path(all.slice(H.length), 'nd')}" fill="none" stroke="#B42318" stroke-width="2.5" stroke-dasharray="6 4"/>`;
  s += `<text x="${L + 8}" y="${T + 14}" fill="#1570EF">— Net profit</text><text x="${L + 110}" y="${T + 14}" fill="#B42318">- - Net debt (plan)</text>`;
  document.getElementById('chart').innerHTML = s;
}
document.querySelectorAll('input[type=range]').forEach(el => el.addEventListener('input', () => { st[el.id.slice(2)] = parseFloat(el.value);
  document.querySelectorAll('button.sc[data-s]').forEach(b => b.setAttribute('aria-pressed', false)); run(); }));
document.querySelectorAll('button.sc[data-s]').forEach(b => b.addEventListener('click', () => reset(b.dataset.s)));
document.getElementById('reset').addEventListener('click', () => reset('Base'));
reset('Base');
"""


def render_index(cos: list[Company]) -> str:
    from .web import page
    rows = []
    for c in cos:
        d, fit = plan.base_drivers(c)
        r = plan.project(c, d)
        rows.append([f'<a href="{e(c.symbol)}.html"><b>{e(c.name)}</b></a><br><span class="muted">{e(c.sector)}</span>', crore(c.v("sales")),
                     pct(d.growth), f"{q(d.wc_days, 0)} days", crore(r[-1]["net_profit"]), crore(r[-1]["net_debt"]),
                     "yes" if fit.fixed > 0 else "no fixed base visible"])
    body = f"""<h1>CFO Copilot</h1>
<p class="lede">Driver-based five-year plans for Indian companies, starting from their last reported year. Each plan starts from the company's own
record (growth, cost structure, working capital, capex, financing cost), and every driver can be moved in the browser to see the effect on
profit, cash, debt and covenants, with plain-language notes.</p>
<section class="panel"><div class="panel-head"><h2>Companies</h2><p>Base-case plan on the company's own record. Open one to plan.</p></div>
{table(['Company', 'Last-year sales', 'Base growth', 'Working capital', 'Year-5 net profit', 'Year-5 net debt', 'Fixed-cost base'], rows)}</section>
<section class="panel"><div class="pad note">The base case simply carries each company's recent record forward. It is a starting point for planning,
not a forecast. "Working capital" is what the last five years of cash flow absorbed per rupee of extra sales, in days of sales.</div></section>"""
    return page("CFO Copilot: driver-based plans and what-if scenarios", body, "Interactive five-year plans for Indian companies.", FOOT)
