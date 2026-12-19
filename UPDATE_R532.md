# MoneyMantra 9 Market Intelligence — Build 5.3.2

## Candlestick Pattern & Next-Candle Scenarios

The existing **Home → Choose what to watch → 15 Min / 30 Min / 1 Hour** screens now display a responsive candlestick chart and a pattern interpretation below the selected timeframe's Market Pulse.

The feature uses **actual OHLC values from completed five-minute chart bars**; the Cloudflare Worker aggregates them into 15-, 30- or 60-minute candles anchored to 09:15 IST. An incomplete five-minute component makes the derived candle ineligible. The hourly display only uses full hour windows (it does not pretend the last shorter trading interval is one hour).

For the *latest completed candle*, the app shows:

- Candle colour, open/high/low/close on touch or mouse hover
- Pattern classification: bullish/bearish engulfing, doji, hammer-type, shooting-star-type, rejection wick, inside bar, strong bullish/bearish candle, or no clear pattern
- A short interpretation and the relevant latest one-/two-candle high and low
- Conditional upside and downside follow-through scenarios, only **if a future completed candle closes beyond a trigger level**
- A neutral/pending zone when neither level is broken
- Selected symbol and observation date/time

Tap **any earlier candlestick** to inspect that candle's historical pattern and what could have been considered then. The result is explicitly marked **historical**, not a current forecast.

### What this feature is not

The app does not draw fictional future candles, issue guaranteed BUY/SELL signals, estimate hit-rate probabilities without a verified backtest or assume that a pattern predicts the next price. Interpretations depend on trend context, market breadth, liquidity, volume and volatility. Price data may be delayed or temporarily unavailable from the public chart provider.

### Why it sometimes shows *Awaiting candles*

To avoid false chart patterns, the app requires a complete OHLC set for each five-minute component of a derived candle. Missing bars, unverified OHLC, delays and weekends can result in no valid completed candle. The existing Pulse can continue to show its own verified observation separately. The app does not substitute a current last-traded quote for missing OHLC.

## Updating your existing GitHub Pages application

1. **Cloudflare first.** Deploy `worker/src/index.js` from **MM9_R5_3_2_Cloudflare_Worker.zip** into your existing `mm9-market-proxy` Worker. Keep current AI bindings, variables, and other integration settings. The existing `/api/pulse` endpoint now includes `candleInsights.m15`, `.m30`, `.h1` with completed OHLC bars and scenario details; its cache version changes to `r532`.
2. Open `https://mm9-market-proxy.pranav-gangurde1.workers.dev/api/pulse?symbol=%5ENSEI` and check whether `candleInsights` is present. If unavailable, the public market-data provider may be blocked or the deployment may still be serving an old Worker.
3. **GitHub second.** Replace only root-level `index.html` and `sw.js` from **MM9_R5_3_2_GitHub_2files.zip** in your existing `pranavgangurde-mm9/moneymantra9-market-intelligence` repository. Commit to `main` and verify GitHub Pages deployment.
4. In the app, verify **More → App Info → App version 5.3.2**, select **Home → Market (Nifty) or a stock → 15 Min / 30 Min / 1 Hour**, and view the new candlestick section. Touch a candle, then compare its pattern and levels with the Market Pulse.
5. If the old interface remains on your mobile device, use **More → App Info → Check for updates**, reload the site or clear its browser cache.

**No new repo, payment integration or subscription is required.** Razorpay is still inactive. Verify appropriate rights and licensing before selling exchange-derived market data. Public prices may be delayed and are not guaranteed real-time.

## Test coverage

Local tests verified:

- Real completed 15/30/60 minute grouping from 5-minute OHLC bars (including a missing-component rejection)
- Bullish engulfing, bearish engulfing, doji, and bullish momentum classifications
- Worker `/api/pulse` response with all three sets of candlestick observations
- Responsive mobile and desktop render at 360, 390, 480 and 1180 pixels
- Actual pointer click/tap on candles to inspect historical pattern, followed by the latest candle again
- No-data handling and hiding the panel for Daily
- No JavaScript page errors in the tested paths

**Not yet validated:** The live published provider feed on your specific deployed Cloudflare Worker; actual predictive accuracy of patterns, which must not be presumed. Browser screenshots in the test package use synthetic QA figures, not live exchange quotes.

### Further reading

- Fidelity: https://www.fidelity.com/learning-center/trading-investing/technical-analysis/what-is-technical-analysis
- CMC Markets: https://www.cmcmarkets.com/en-gb/technical-analysis/candlestick-patterns-explained
- StockCharts ChartSchool: https://chartschool.stockcharts.com/table-of-contents/chart-analysis/candlestick-charts/introduction-to-candlesticks
