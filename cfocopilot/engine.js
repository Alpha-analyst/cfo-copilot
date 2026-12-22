// Same arithmetic as cfocopilot/plan.py `project`, so the page can recalculate as drivers move.
// tests/test_cfo.py runs this file in a browser and checks it against the Python result.
function project(base, d) {
  let sales = base.sales, fixed = d.fixed_cost;
  let fa = base.fixed_assets, debt = base.borrowings, cash = base.investments;
  let wc = sales * d.wc_days / 365;
  const rows = [];
  for (let t = 1; t <= d.years; t++) {
    sales = sales * (1 + d.growth);
    fixed = fixed * (1 + d.fixed_inflation);
    const expenses = fixed + d.variable_cost * sales;
    const ebitda = sales - expenses;
    const dep = fa * d.dep_rate;
    const interest = debt * d.interest_rate;
    const pbt = ebitda - dep - interest;
    const tax = pbt > 0 ? pbt * d.tax_rate : 0;
    const np = pbt - tax;
    const newWc = sales * d.wc_days / 365;
    const capex = sales * d.capex_pct;
    const cfo = ebitda - tax - (newWc - wc);
    const dividends = np > 0 ? np * d.payout : 0;
    const free = cfo - capex - interest - dividends;
    if (free >= 0) {
      const repay = Math.min(free, debt);
      debt -= repay;
      cash += free - repay;
    } else {
      const fromCash = Math.min(cash, -free);
      cash -= fromCash;
      debt += -free - fromCash;
    }
    fa = fa + capex - dep;
    wc = newWc;
    rows.push({year: base.last + t, sales, expenses, ebitda, margin: ebitda / sales, dep, interest, pbt, tax, net_profit: np, cfo, capex,
               dividends, free_cash: free, debt, cash, net_debt: debt - cash,
               net_debt_ebitda: ebitda > 0 ? (debt - cash) / ebitda : null, interest_cover: interest > 0 ? ebitda / interest : null});
  }
  return rows;
}
if (typeof module !== "undefined") module.exports = { project };
