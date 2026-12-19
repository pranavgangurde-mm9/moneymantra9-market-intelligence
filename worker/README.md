# MoneyMantra 9 Market Intelligence Worker 5.3.5

Use the full contents of `src/index.js` in the existing Cloudflare Worker.
The existing Worker address and environment settings can stay in place.
The website is in the separate GitHub folder. See START_HERE.txt in the
complete release for upload instructions.

## Check the deployment

- `GET /health` reports the version, watchlist limit and whether AI is configured.
- `GET /api/watchlist?symbols=RELIANCE.NS,INFY.NS` returns prices for the requested stocks when available.
- `GET /api/market-session` reports the cash market session used for quote checks.

The watchlist supports up to 16 NSE or BSE symbols in one request. Encode
an ampersand in a ticker as %26. Each quote includes a success flag.
The timestamp is in Unix seconds. The daily rupee change and percentage
use the same previous close when available. The website handles the
comparison with the preceding quote for that browser.

## Deployment settings

Preserve existing bindings and secrets. The bundled Wrangler configuration
is a project reference. Account-specific settings, secrets and KV namespace
IDs are external to this archive. If you use Wrangler, merge your deployed
configuration before publishing. For an existing dashboard deployment,
replacing the Worker source is sufficient.
