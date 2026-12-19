# MoneyMantra 9 Market Intelligence — Version 5.3.4

## Improved navigation

The personal 16-stock watchlist is now located at **Radar → My Watchlist** rather than on Home. Radar has two compact views, **Market Radar** and **My Watchlist**, so the mobile navigation remains at six tabs. Saved watchlist symbols and last verified quotes remain in the browser under the existing storage keys; you do **not** need to select stocks again.

The Home screen retains its stock selector and now offers **Add selected stock to Watchlist** and **My Watchlist** shortcuts. The watchlist still supports up to 16 cards, sorting by existing watch order, and opening a card directly on Home for detailed stock analysis. Price cards display the provider's quote timestamp and may be delayed.

## Expanded Market Session Monitor

All eight session cards remain on **Markets → Market Session Monitor** and now expose consistent drill-down information:

| Session card | What the detail screen shows |
| --- | --- |
| India | Nifty 50, Bank Nifty, Sensex and India VIX: value, percentage change, available quote time, session hours |
| Closing Auction (CAS) | The same cash-market benchmarks as **references only**, with auction timing; **not** indicative auction prices |
| NSE Index & Stock F&O | Cash-market benchmarks as **references only**, with normal derivatives timing; **not** separate futures quotes or F&O settlement values |
| GIFT Nifty | Index quote, percentage change, status, quote time, previous close, high and low when supplied |
| US Markets | Nasdaq, S&P 500, plus Nikkei and Singapore context, with prices, changes and quote timestamps when supplied |
| Singapore · SGX | STI index level, move, session, quote time and OHLC when supplied |
| Gold · India benchmark | India daily gold reference and 18–24K derived rates with dated source |
| Silver · India benchmark | India 999 silver price per gram and kilogram with dated source |

If a provider does not supply a price or quote timestamp, the app shows a dash / unavailable message rather than an estimated live value. Market **status** can differ from quote **freshness**.

## Deploy to the existing GitHub Pages site

1. Download `MM9_R5_3_4_GitHub_2files.zip`.
2. In repository `pranavgangurde-mm9/moneymantra9-market-intelligence`, replace the root `index.html` and `sw.js` only.
3. Commit to `main` and confirm that the Pages Actions run succeeds.
4. Reload the HTTPS application. Navigate to **More → App Info** and confirm **5.3.4** and release ID `2026.12.07-r534-radar-watchlist-session-prices`.
5. Test **Radar → My Watchlist** and **Markets → Market Session Monitor → India**. Try the other seven session cards.

**Cloudflare Worker:** No update is required for this release. The frontend reuses the existing `/api/market`, `/api/watchlist`, bullion and other data endpoints, so your Worker bindings and API setup remain unchanged.

**Razorpay:** Remains inactive, as requested.

## Limits

Screens and interactions were tested using **illustrative synthetic quotes** in a mobile browser, not live exchange prices. Actual quote coverage and refresh timing still depend on the deployed public data sources. Market-data licensing should be checked before activating paid distribution.
