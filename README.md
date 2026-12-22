# CFO Copilot

**Live plans:** https://alpha-analyst.github.io/cfo-copilot/

Driver-based five-year plans for Indian companies, starting from their last reported year. Every plan begins on the company's own
record, and every driver can be moved in the browser: the plan, chart and plain-language notes update at once
("Interest cover falls to 0.8x in FY2027, below the 2x a lender would usually require").

![KEC International plan](docs/screenshot.png)

## What it does

* **Drivers from the company's record:** revenue growth (3-year CAGR), cost structure, depreciation rate, capex share, working capital,
  financing cost and tax rate, all calculated from 12 years of reported figures.
* **Cost structure:** the marginal cost ratio is fitted from year-on-year changes (Δexpenses = variable × Δsales); fixed cost is the
  remainder. For five of the six companies, costs rose at least as fast as sales, so annual figures reveal no fixed-cost base. The page says
  so and offers a "fixed share of costs" slider to explore operating leverage, instead of inventing a split.
* **Working capital from cash flow:** what the last five years of operating cash flow absorbed per rupee of extra sales, in days.
  For KEC that is 200 days, which explains its negative operating cash flow despite rising profit. (Screener's debtor/inventory/payable
  days give −200 days for EPC firms, because customer advances inflate payables.)
* **Scenarios:** Base, Upside (+3 points growth, −1 point variable cost), Downside (−5, +2) and Stress (−10, +4, rates +2 points).
* **Funding:** surplus cash repays debt first, then builds cash; shortfalls are borrowed, with net debt / EBITDA and interest cover
  tracked against typical covenant levels.
* **What matters most:** a tornado chart of how each driver moves year-3 net profit, plus break-even sales and operating leverage.

## Base cases (each company's own record carried forward)

| Company | Growth | Working capital | Year-5 net profit | Year-5 net debt |
|---|---|---|---|---|
| Kajaria Ceramics | 3.3% | 38 days | ₹558 cr | net cash ₹857 cr |
| Cera Sanitaryware | 10.0% | 59 days | ₹370 cr | net cash ₹1,505 cr |
| Somany Ceramics | 4.0% | −40 days | ₹141 cr | net cash ₹164 cr |
| Century Plyboards | 14.0% | 87 days | ₹377 cr | ₹4,873 cr |
| KEC International | 10.8% | 200 days | ₹808 cr | ₹11,408 cr |
| Kalpataru Projects | 18.4% | 84 days | ₹3,286 cr | ₹4,164 cr |

These carry the past forward; they are starting points for planning, not forecasts.

## How it is built

* `cfocopilot/plan.py`: the plan engine in exact `Decimal` maths (fit, drivers, projection, scenarios, sensitivity, break-even).
* `cfocopilot/engine.js`: the same projection in JavaScript, so the page recalculates as sliders move. A test loads the page in a
  browser and checks the JavaScript plan against Python to within ₹0.01 crore.
* Base-year data: Screener.in annual tables (compiled from company filings), checked on load (balance sheet balances, PBT ties to EBITDA).

## Run it

```bash
pip install -e ".[dev]"
cfocopilot plan KEC
cfocopilot plan KEC --scenario Downside --set wc_days=150 --set growth=0.06
cfocopilot site                     # rebuild docs/
pytest -q                           # 9 tests (the browser test needs `playwright install chromium`)
```

## Limits

* Annual, consolidated, single-segment: no product mix, price/volume split or monthly cash.
* Cash is approximated by investments (the source has no separate cash line).
* Finance costs include guarantee and LC charges, so the implied interest rate can exceed bank lending rates.

MIT licence. Not investment advice.
