# Swarnam4U
Kerala gold, silver and platinum rate website, with a browser-based rate calculator, historical trends and a daily poster generator.
Public site: https://swarnam4u.onrender.com

The repository's GitHub Pages setting is not enabled; the public site is served by its separate hosting configuration.

Pages: `index.html` (current rates), `trends.html`, `calculator.html`, `about.html`, `contact.html`.
Shared files: `assets/site.css`, `assets/site.js`. Data: `data/rates.json`.

## How rates update (no manual step)
`.github/workflows/update.yml` runs `scripts/fetch_rates.py` every 10 minutes (GitHub may delay scheduled starts). It writes the rates snapshot atomically and is intended to commit only meaningful rate/history/spot changes, avoiding timestamp-only redeploys. Overlapping runs are blocked (`concurrency`).
If a fetch fails, the previous file is kept and the run is marked failed (GitHub emails the repo owner).
Only validated fetched values and explicitly labelled calculations are stored. History contains actual observed daily snapshots; gaps are not filled with invented values.

## How rates are fetched (same method as the Asian Jewellery project)
Fetching runs **server-side**, never relying on the visitor's browser:
1. **GitHub Action** (`scripts/fetch_rates.py`, every 10 min) reads AKGSMA (`22K916 (1gm)`, `18K750 (1gm)`, `Silver (1gm)` and the rate date). If AKGSMA is unreachable it uses LiveGold Kerala (which relays the same board rate). Values are validated (plausible range, 18K/22K ratio, no >15% jump).
2. **24K and 14K are calculated** from the 22K board rate (22K x 24/22, 22K x 585/916) and labelled "calculated". AKGSMA publishes no 24K, 14K or platinum.
3. **Platinum** has no AKGSMA rate: it comes from Goodreturns/BankBazaar pages and carries an amber tag.
4. **Browser:** on open it shows the last known rates instantly and re-checks live (Worker API if configured, else AKGSMA/LiveGold via public relays), replacing them as soon as newer ones arrive. The Refresh button repeats this.
5. `data/rates.json` keeps the last saved snapshot so the site can show known rates while a new refresh is attempted. Each rate's own date/source should be checked, not inferred from the file timestamp alone.

## Fastest fetch (optional)
Deploy `worker/rates-worker.js` (adds a `?api=rates` JSON endpoint that parses AKGSMA server-side) to Cloudflare Workers and set `WORKER` in `assets/site.js` (see `worker/README.md`).

## Rate reliability checks
Browser refreshes publish verified quotes progressively, recheck backup prices on every refresh, and time out slow response bodies. Independent server-side sources run concurrently, with source priority retained when board dates match. Future-dated boards and invalid secondary quotes are rejected; older boards cannot replace newer saved entries. Imported history fills gaps without overwriting recorded board prices.

Run `node --test tests/rate-loading.test.cjs tests/rate-reliability.test.cjs tests/worker.test.cjs` and `python -m unittest discover -s tests -p test_rate_reliability.py -v` after installing `requirements-rates.txt`. These checks also run in website CI. Source outages, GitHub scheduling delays, and hosting failures remain external dependencies; saved quotes retain their dates when live checks fail.

## One-time setup
1. Confirm the separate host serving `https://swarnam4u.onrender.com` deploys the `main` branch and publishes the site files from the repository root.
2. Repo > Settings > Actions > General > Workflow permissions: **Read and write**.
3. Run `python scripts/fetch_rates.py --check` locally (or Actions > "Update rates" > Run workflow) and compare the
   printed values with akgsma.com. Check `parse_akgsma` and `parse_livegold` if the source layout changes.
4. Confirm akgsma.com permits automated access. The fetcher checks `robots.txt` before requesting the primary AKGSMA page and uses fallback sources when needed.

## YouTube Shorts automation for `@SWARANAM4U`

The scheduled `Build Swarnam4U Shorts` workflow creates English and Malayalam 9:16 videos for the morning, midday and evening slots (10:10, 12:30 and 16:30 IST build starts for 10:30, 13:00 and 17:00 IST target times). It refreshes/validates the rate board first and attaches the generated MP4, audio, image and manifest as a downloadable artifact. Each MP4 is checked with `ffprobe` for exactly one H.264 video stream at 1080×1920 / 30 fps / yuv420p, exactly one AAC 48 kHz audio stream, a 5–60 second duration and a reasonable minimum file size. Build failures include command diagnostics; media that fails validation cannot reach the upload step.

- A manual run defaults to **build-only**. The `publish_now` input must be explicitly set to `true` to publish from a manual run.
- Scheduled uploads remain disabled until the repository variable `YOUTUBE_AUTO_PUBLISH` is set to `true` and the two Actions secrets below are configured.
- Required secrets: `YOUTUBE_CLIENT_SECRET_JSON` (the entire OAuth client JSON) and `YOUTUBE_REFRESH_TOKEN` (a refresh token issued for the channel-owner account).
- The refresh token must be authorized with both `https://www.googleapis.com/auth/youtube.upload` and `https://www.googleapis.com/auth/youtube.readonly`: upload scope alone is not enough for the channel-identity and recent-upload checks.
- Optional Actions variable: `YOUTUBE_EXPECTED_CHANNEL_HANDLE`; defaults to `@SWARANAM4U`.
- **One-time OAuth setup:** In [Google Cloud Console](https://console.cloud.google.com/), choose/create a project, enable **YouTube Data API v3**, configure the OAuth consent screen, then create an OAuth client of type **Desktop app** and download its JSON to your Downloads folder. Add the Google account that owns `@SWARANAM4U` as a test user if your consent screen is in Testing.
- From the repository folder on Windows, run `py -m pip install -r requirements-youtube-auth.txt`, then `py scripts/authorize_youtube.py "$env:USERPROFILE\Downloads\client_secret_....json"` (replace the filename with the one you downloaded). Approve access in the browser. The helper stores the refresh token outside the repository in your user profile and does not upload videos.
- In GitHub, open **Settings → Secrets and variables → Actions → New repository secret**. Add `YOUTUBE_CLIENT_SECRET_JSON` with the complete downloaded JSON file contents and `YOUTUBE_REFRESH_TOKEN` with the contents of the locally saved token file. Never paste either credential into chat or commit it.
- Run Actions > **Verify YouTube connection**. That workflow checks the OAuth account, expected handle and upload-history access without uploading anything. The uploader also re-checks the handle before each upload and refuses a mismatch.
  This is the canonical connection diagnostic; the duplicate inline OAuth-only workflow was removed.
- For unattended automation, do not leave an external OAuth consent screen in **Testing**: Google states those refresh tokens expire after 7 days. Move the consent screen to **Production** and complete any verification Google requires for the requested YouTube scopes before relying on long-running scheduling. See [Google's refresh-token expiry guidance](https://developers.google.com/identity/protocols/oauth2/).
- A scheduled/manual slot is serialized against the same slot to prevent overlapping uploads. Upload metadata is validated rather than silently truncating a title, and YouTube requests use bounded retries.

Never commit the OAuth JSON or refresh token to the repository, and never send them in chat. Review at least one generated MP4 from an artifact before enabling scheduled publication.

Scheduled workflows on public repos are paused after 60 days without repo activity; re-enable under Actions if that happens.
Local preview: `python -m http.server 8000`.

## Asian Jewellery rate poster (`poster.html`)
Overlays today's date and a rate table on one of the 10 supplied Asian Jewellery designs (`assets/posters/design-01..10.png`), in the browser (Canvas, no backend). Exports a PNG at the design's own pixel size (about 1028 x 1530), never stretched.
- **Daily rotation:** Design 1 on `anchorDate` (21 Oct 2026, IST), then 2, 3 ... 10, then back to 1. Pure IST calendar-date maths: same date = same design, refresh/redeploy never changes it. Design order = the order of files inside `asianposter.zip`. `?design=N` on the URL previews a specific design.
- **Per-design settings:** `data/poster-templates.json` holds each design's image path, panel/label/price/date colours, and the shared table layout (fractions of image width/height, so differing image sizes work).
- Rows: 22K 916, 18K 750 (AKGSMA board rates), 14K and 9K (calculated from 22K by purity, rounded to nearest Rs 10), silver 1 g / 10 g. Pavan = 8 g. "UNCHANGED" appears only when the data has a previous rate that is equal.
- The date pill is today's IST date. "RATES UPDATED" is the real rate timestamp; if older than 24 h it reads "LAST UPDATED" and the page shows a stale warning.
- Invalid or missing rates disable the poster; previous valid data is kept.
- Own rates: `{"overrides":{"14K":8570,"9K":5530}}` in `data/poster-config.json` (keys: 22K, 18K, 14K, 9K, SILVER).
- Share: Web Share API with the PNG where supported (choose WhatsApp > Status); otherwise the PNG downloads and a wa.me message opens. WhatsApp Status is never posted automatically.
- Tests: `node tests/poster.test.js`.

## Trends page (`trends.html`) - gold and silver only
- Series: Gold 22K 916, Gold 24K 999, Silver 999, Silver 925. Real daily snapshots are stored in `data/rates.json` under `series` (one point per day, added by `scripts/fetch_rates.py` on every run; nothing is back-filled or invented). Existing history (7 days of 22K) was kept; 24K history is the 22K record x 24/22 and is labelled "calculated". Silver has 1 recorded day so far, so its chips stay disabled ("needs more days") until 2+ days exist.
- Ranges 1 Week / 1 Month / 3 Months / 6 Months / 1 Year / 5 Years / All (plus From/To dates) filter the real records. If the range reaches back further than the records, the page says so instead of filling the gap.
- Select several series to compare. Gold and silver together are drawn as % change in the range (their prices are on different scales). Hover/touch shows the date and exact rate of each series.
- Platinum is not shown on this page (it is still on the home page and calculator).

## Favicon
Transparent crown-dollar symbol: `favicon.ico`, `assets/icons/favicon-16/32/48.png`, `icon-192/512.png`, `apple-touch-icon.png` (iOS needs a solid tile), referenced in every page's `<head>`.

## 5-year history (one-time backfill)
Actions > **Backfill history** > Run workflow (defaults 2021-10-21 to 2026-10-21). It reads GoodReturns' past-day Kerala
rate once per day (about 1,800 requests, 30-60 min), stores only prices actually returned, skips empty days and can be
re-run to resume. After it finishes, the **5 Years** button fills in. Until then the page says how far back the records go.
`fetch_rates.py` keeps up to 3,000 days per series, so history keeps growing every day.

Backfill now visits the public source page to initialize its session, sends normal same-origin date-picker headers, and verifies each returned date before storing prices. An access-denied/rate-limited response stops promptly and saves completed progress; it is never counted as an empty day. Use **Backfill history → mode: check** for a two-date source test without writes, or **mode: backfill** for resumable batches (250 missing days by default). Pushes that change the backfill code automatically run the source check. Existing prices are retained, and future end dates are clamped to today in IST. Persistent provider restrictions still require the provider to restore access or an authorized historical CSV; the workflow does not bypass them.

Both poster pages display small WebP previews first and fetch original PNG artwork on regenerate, download, or share. The production Instagram renderer also selects original artwork before export. The date rotation and exported dimensions remain unchanged.

## Upcoming-rate forecast on the trend graph
Toggle "Show upcoming rate (forecast)" and pick Next 1 Week / 1 Month / 3 Months. The dashed line is a damped trend fitted to
the last ~120 recorded days; the shaded band is the 90% likely range from normal day-to-day movement. It needs at least 10
recorded days, is labelled as an estimate everywhere, and is never written to `data/rates.json`.

