# MoneyMantra 9 Market Intelligence — R5.3.3

## What's new (7 December 2026)

### SEBI/NSE CAS 2.0 market-session rules

SEBI's **15 October 2026** circular on the **Closing Auction Session (CAS)** is effective from **7 December 2026**. This is **not** the mutual-fund Consolidated Account Statement.

For the standard NSE equity session, the app now distinguishes:

| Session | IST |
|---|---|
| Continuous cash trading | 09:15–15:30 |
| Transition to auction | 15:30–15:31 |
| Closing auction for eligible cash securities | 15:31–15:40 (random closure in last two minutes) |
| Final-price processing | 15:40–15:50 |
| Post-closing cash session | 15:50–16:00 |
| Regular index & stock F&O trading | 09:15–15:45 |
| Expiring index/stock F&O contracts, on expiry day | Until 15:30 |
| Expiry-day F&O settlement reference | VWAP of underlying shares during 15:00–15:30 (not CAS closing price) |

These times apply **only** to a standard trading day from 7 December 2026 onward. Prior configured exceptions, Muhurat schedules, closures and weekend sessions continue to use the existing exchange-calendar mechanism. A future unusual session may need a confirmed schedule update in Cloudflare.

Changes in the application:
- Markets → Session Monitor: additional closing-auction and equity F&O cards.
- The India session detail explains the auction and the derivative timetable.
- Home market-state badge distinguishes closing auction, final-price processing and post-closing.
- Indian price checking remains active during the official closing-price process, but a public source may not publish live auction-indicative prices.
- Daily Pulse is marked as after closing when the closing-price window finishes, not prematurely at 15:30.
- More → Market Rules & Closing Auction: official NSE sources and a readable summary of the changes and implementation notices.

**Other relevant notices through 7 December:** NSE/CMTR/77754 (3 December, trading-system/auction implementation) and NSE/SURV/77779 (5 December, intraday futures-equivalent position monitoring changes). These are shown as reference notes, not a claim of continuously refreshed news.

Official sources:
- [NSE closing-auction details](https://www.nseindia.in/static/products-services/closing-auction-session)
- [NSE/CMTR/77754 — 3 December 2026](https://nsearchives.nseindia.com/content/circulars/CMTR77754.pdf)
- [NSE/SURV/77779 — 5 December 2026](https://nsearchives.nseindia.com/content/circulars/SURV77779.pdf)
- [SEBI circular listing, Closing Auction Session](https://www.sebi.gov.in/sebiweb/home/HomeAction.do?doListingAll=yes&search=Closing+Auction+Session)

### My Stock Watchlist — maximum 16 stocks

Find it on **Home**, directly below **Choose what to watch**.

1. Start typing a company name in the watchlist search, choose a listed suggestion, or enter its NSE/BSE ticker (e.g. `RELIANCE.NS`, `INFY.NS`, `TCS.NS`).
2. Tap **+ Add** or open a stock in Choose what to watch and tap **Add current**.
3. Each square card displays the latest available share price, rupee and percentage move, day high, day low, previous close and quote timestamp. Green indicates positive and red negative daily movement.
4. Tap any card to navigate to Home's detailed stock watch view (including Pulse and charts).
5. Tap **×** to remove it. The 17th stock is rejected until one is removed.
6. **Refresh prices** fetches a new batched quote check. Automatically, watchlist quotes are checked about every 45 seconds when the market is active, or about every five minutes when closed. The main index refresh remains separate at approximately 15 seconds.

Watchlist symbols and last successfully fetched prices are saved **locally on the same browser/device**. Switching browsers or clearing website storage removes local selections. This is not a brokerage or trading account; it does not place orders, monitor holdings or synchronise across devices.

**Data availability:** Public prices can be delayed, cached, temporarily unavailable or different from an official auction-indicative price. Missing prices remain blank rather than being estimated. Quote timestamps describe the actual data source observation, not the app's last check. The closing-auction card does not assert eligibility for any specific stock.

### Other app sections

Home, Radar, Markets, AI, Investor, More, 15/30/60-minute candlestick analysis, 20-day history, Nifty 50 advances/declines, industry drilldowns, India bullion, F&O participant positioning, report sharing and policy pages are retained. Razorpay access control remains **inactive**.

## Deploy into your existing accounts

**Cloudflare first:** Download `MM9_R5_3_3_Cloudflare_Worker.zip`. In Workers & Pages → `mm9-market-proxy` → Edit code, replace the existing Worker source with `worker/src/index.js`, then deploy. Keep existing Workers AI binding, configuration variables and secrets. New endpoint: `/api/watchlist?symbols=RELIANCE.NS,INFY.NS`.

**GitHub second:** Download `MM9_R5_3_3_GitHub_2files.zip`, extract it, and replace **only `index.html` and `sw.js`** in the root of your existing `pranavgangurde-mm9/moneymantra9-market-intelligence` repository. Commit to `main` and confirm the GitHub Pages deployment succeeds. Do not remove `config.js`, icons, manifest, branding, privacy, support or policy pages.

**Check:** Open the website, navigate to **More → App Info**, verify **5.3.3**. Then Home → My Stock Watchlist, add a valid stock and test the price card / charts. Check Markets → Market Session Monitor → India and More → Market Rules & Closing Auction. If your browser still shows an older version, use App Info → Check for updates or reload the website.

## Validation performed

- JavaScript syntax checks for the frontend and Cloudflare Worker: **PASS**.
- Local simulated Cloudflare watchlist API: correct price, change, day high/low, partial unavailable response and 16-symbol cap: **PASS**.
- Local NSE session state checks on 7 December 2026 at nine times (including continuous, auction, finalising, post-close, closed): **PASS**.
- Regular Sunday remains closed: **PASS**.
- Playwright browser tests on 360, 390, 768 and 1280 px screens; add 16, reject 17th, remove, open Home, display app version and CAS reference; no JS errors: **PASS**.

**Not yet verified:** live NSE market-status and price-provider delivery through your deployed Cloudflare Worker, actual after-hours/auction quote publication, broker-level order eligibility, and market-data redistribution rights for a paid commercial launch. Tests use synthetic quote figures solely for software verification; they are not actual NSE prices.
