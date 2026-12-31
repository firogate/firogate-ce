# Changelog

Current: **API v1.3** · **App 0.1.8**

---

## [0.1.8] 2026-12 App 0.1.8

### API
#### Added
- Receipt PDF endpoint for confirmed payments: `GET /api/payments/{payment_id}/receipt.pdf` (merchant API key, `read_invoice`) and public checkout-token receipt PDF endpoint.
- API docs updated for the receipt PDF endpoint.

### App
#### Added
- Node health monitor with Telegram alerts and checkout pause when the node is unhealthy.

#### Changed
- Payment receipt PDF redesigned to the v2 FIRO receipt layout (pure Python generation).
- Updated FiroGate logo assets and favicon.
- Landing page mobile product cards improved (swipe/scroll layout).
- Paylink minimum amount lowered to `0.00001` FIRO.

---

## [0.1.7] 2026-12 App 0.1.7

### App
#### Changed
- Refined checkout UI across themes with a clearer payment summary (Amount, Paid, Due, Expires in, Order value, Total Amount), clearer address label, and cleaner timer/status layout without changing payment processing logic.
- Removed duplicate/confusing partial-payment status text; amount details are shown in the summary while copy/QR/SSE/polling/status flows remain unchanged.
- Removed 12 old checkout themes and removed Stripe from selectable checkout themes; Fintech is the default (legacy `stripe` maps to Fintech for compatibility).
- Updated README and landing screenshots/references.

#### Fixed
- Checkout cancel action is now hidden/blocked when payment evidence exists (frontend + cancel API rejects non-pending or already-detected payments).

### API / Backend
#### Fixed
- Spark scan cursor now waits when coin metadata cannot be resolved, preventing the scanner from advancing past unresolved coins.
- Manual tx verification now tracks applied txids and blocks manual hash credit for transparent auto-detected addresses to prevent double-crediting.
- Removed unsafe Spark amount fallback from RPC `verify_tx` amount matching.


## [0.1.6] 2026-12 App 0.1.6

### App
#### Changed
- Finalized payment confirmation policy options to `0, 1, 2, 3` (removed `6`) across dashboard settings, checkout, backend validation/normalization, and i18n.
- Preserved `0` (instant) handling and mapped legacy/unsupported stored policy values to `3` for compatibility.
- Unverified Spark mempool sightings now show `Payment verifying... 0/<policy> Confirmation` in checkout (display-only; no credit/webhook behavior change).
- Updated checkout, auth, landing, and about templates and branding/icon assets.

#### Fixed
- Removed stray Playful theme progress dots under the cancel action.
- Fixed site worker build generation and made the generated `site/worker.js` readable.

---

## [0.1.5] 2026-12 App 0.1.5

### API
#### Added
- Webhook test endpoint: `POST /api/webhooks/test`. Using your API key, it sends one signed `webhook.test` event to the webhook URL saved in FiroGate, so you can check delivery and signatures without waiting for a real payment.
- Dashboard search now matches receiving addresses and amounts, not just payment ID, TxID, order and email. Short fragments of an ID or address work too.

#### Changed
- Event and test webhooks share the same delivery code, so both validate the destination URL and sign the raw body the same way.
- CMC price parsing tolerates both object and list response shapes and finds FIRO by symbol.

#### Fixed
- Live USD prices no longer disappear when the CMC v3 response format changes.

### App
#### Added
- Webhook page: a Test button that sends a sample event, plus a link to the webhook docs.
- Payments search box and an upgraded search modal: find payments by ID, TxID, address, order, email or amount, and open the payment directly.
- Revoked API keys now live in their own modal with a count, separate from active keys.
- Checkout theme preview runs inside the dashboard, with colour suggestions and a readability warning while editing.
- QR code is behind a button in every checkout theme, so all 25 styles stay clean.
- Section title bands across the dashboard.
- Fresh checkout theme thumbnails.

#### Changed
- Clearer Payment methods page: a short description for each method, a visible on/off state, and details shown as a small table.
- Tighter sidebar and simpler About page; the theme toggle is now a plain icon.
- Simpler sign-in and registration screens, with duplicate branding and unused links removed.
- Landing page uses the updated checkout screenshots.
- Filled in missing translations and removed unused strings for Arabic, German, Russian and Chinese.

#### Fixed
- Telegram: the connection badge no longer resets to "Loading…", the notification label toggles the switch, and reopening a used connect link replies "already connected".
- Theme thumbnails get a cache-busting version, so new images show immediately.

---

## [0.1.2] 2026-11 App 0.1.2

[Live demo](https://demo.firogate.com) · [Demo source](https://github.com/firogate/demo)

### API
#### Added
- Spark mint check: `GET /api/spark-mints/status`, `GET /api/spark-mints/inputs`, `GET /api/spark-mints/payments/{id}` and `PATCH /api/spark-mints/settings`. Read-only; FiroGate never holds keys or mints. See [SPARK_MINTS.md](SPARK_MINTS.md).

#### Changed
- API v1.2. Webhook bodies are now sent exactly as they were signed, so you can verify the raw body in any language. Existing handlers keep working.

### App
#### Added
- New API docs: a page and link for every topic, search, code tabs and copy buttons. Old links still work.
- Spark mints page: see when transparent payments are minted to Spark in your own wallet, matched by the exact coins spent and checked with your Spark view key. Needs `addressindex=1` and `txindex=1` on the node.
- Payment page: a separate "Spark mint" section for transparent payments.
- [Live demo](https://demo.firogate.com): try the dashboard, checkout and API with fake FIRO. No install.
- Tips on hover explain pages, cards and settings. On phones, tap the ⓘ.
- Sidebar icons animate once when tapped.
- New landing page with real screenshots of the dashboard and checkout.

#### Changed
- Flat design: no shadows or glow.
- Shorter text: explanations moved into tips.
- The home status page is one simple list.
- Phones: titles and buttons fit, tables turn into cards, and the bottom bar floats.

#### Fixed
- The Changelog page no longer crashes.
- Checkout hides the empty price box when there is no live price, in all 25 styles.
- Pay links no longer get stuck on "Loading price…".
- Payment Activity opens on today, not on 2023.
- The folded sidebar shows the Settings and Account icons.

---

## [0.1.0] 2026-11 App 0.1.0

### API
#### Added
- Transparent payments from a wallet xpub. Connect it with `POST /api/xpub/connect`; each order gets its own Firo address.
- Choose payment methods with `PATCH /api/xpub/methods`: Spark, transparent or both, and which one checkout shows first.
- Payments list their available addresses in `methods`, and customers can switch on the checkout with `POST /api/payments/public/{id}/method`.
- Refunds: `POST /api/payments/{id}/refunds`, `GET /api/payments/{id}/refunds`, `DELETE /api/refunds/{id}`, `GET /api/refunds/summary`. Payments now include `refunded_firo`.
- Recurring payments: `GET/POST /api/recurring`, `PATCH /api/recurring/{id}`, `POST /api/recurring/{id}/send-now`, `DELETE /api/recurring/{id}`.
- Webhooks `payment.refunded` and `recurring.invoice_created`.
- API key permissions `manage_refunds` and `manage_recurring`.

#### Fixed
- API key permissions are now enforced. A key limited to reading could still create invoices or change the wallet.

### App
#### Added
- Payment methods page: turn Spark and transparent payments on or off, and pick what checkout shows first.
- Checkout lets customers switch between Spark and transparent when both are on.
- Recurring page: bill customers every week, month or year with an emailed pay link.
- Record refunds on confirmed payments and see the refunded total in Analytics.
- Diagnostics shows node, server, background jobs and payment health, with a copy report button.
- Full German, Russian and Chinese translations for the dashboard.

#### Changed
- New design: sidebar with sections, page titles with a short purpose line, colored stat cards and the FiroGate teal palette.
- Calmer checkout notice, and no blur effects in the dashboard.

#### Fixed
- The node status no longer says synced when the node is offline.
- The sidebar shows the real app version.
- Monthly recurring dates keep their day of the month.

#### Security
- Only one account can claim the operator role without a verified email, and auto-made usernames never match an operator name.
- Google sign-in no longer joins an existing password account whose email was never verified.
- 2FA is now required on Google, account number and wallet sign-in, not only password sign-in.
- Setting up 2FA can no longer silently turn off 2FA that is already on.
- Receipt emails escape store and product names.

---

## [0.0.9] 2026-09 — App 0.0.9

### API
_No API changes._

### App
#### Fixed
- Change Password: setting a new password identical to your current password is now rejected instead of silently accepted.

#### Security
- Webhook delivery now resolves and validates the destination host once and connects to that exact address, closing a DNS-rebinding path that could otherwise redirect a webhook to an internal service.
- DNS lookups performed during webhook URL validation now run with a bounded timeout off the main request path, so a slow or unresponsive domain can no longer stall the server.
- Tor/onion request detection now requires the request to actually originate from the local Tor proxy, so a spoofed Host header can no longer bypass login lockout, per-account rate limiting, or session binding.

### Security Acknowledgements

- Thanks to independent security researcher sbekk for responsibly
  disclosing security issues and providing detailed reproduction steps
  and recommendations.
---

## [0.0.8] 2026-08 — App 0.0.8

### API
_No API changes._

### App
#### Added
- Account number is now stored encrypted, not just hashed

#### Changed
- Arabic (RTL) layout now fully mirrors the sidebar and dashboard, not just text direction
- Shortened toast/status messages and updated translations
- Removed the "Network" label from the checkout page — no longer shown
- Removed a duplicate "USD" label next to the fiat value on checkout

#### Fixed
- FIRO amounts showing 8 trailing decimal zeros (e.g. "0.05500000") on the checkout page's partially-paid summary
- Webhook URL wasn't validated or saved when left empty, despite showing a success message
- Language/currency switcher popup wasn't closing automatically after a selection
- `database is locked` errors from the Spark payment scanner colliding with other writes

#### Security
- Reduced risk of secrets (RPC credentials, encryption keys, session data) leaking into server logs

---

## [0.0.7] 2026-08 — App 0.0.7

### API
_No API changes._

### App
#### Changed
- Login rate limit raised (20 → 60 requests/min per IP) so shared or NAT'd IPs behind a proxy aren't blocked; brute-force protection is unaffected since it's enforced separately per-account

#### Fixed
- Checkout page could stay on "waiting" after a payment was actually confirmed until the page was refreshed, if confirmation landed at the exact moment the live status connection opened

#### Security
- Wallet sign-in now uses the same rate limiting as every other authentication method
- Hardened webhook URL validation to apply consistently across all webhook event types
- Startup now warns if the database field-encryption salt is left at its default value, so operators can rotate it deliberately

---

## [0.0.6] 2026-07 — API v1.0

### API
_No API changes._

### App
#### Added
- Private Spark payments — connect a Spark view key instead of pushing pre-derived addresses; checkout addresses are derived offline per payment, no address pool to exhaust
- "Private (Spark)" badge on checkout

---

## [0.0.5] 2026-07 — API v1.0

### API
_No API changes._

### App
#### Added
- Scoped API key permissions
- Resend email provider support

#### Changed
- Rate limits raised across the board
- About page comparison section moved to its own page

#### Fixed
- Error when connecting a wallet in public mode
- API key permission panel errors on wildcard keys

---

## [0.0.1] 2026 — API v1.0

### API
#### Added
- `POST /api/payments/create`, payment status polling and tracking
- Webhook delivery with HMAC-SHA256 signatures, timestamp replay protection, and auto-retry
- Multi API key system, revokable

### App
#### Added
- Unique receiving address per payment
- Merchant dashboard with analytics and payment history
- Realtime checkout updates
- Payment Links — shareable no-code payment pages
- Checkout themes with live preview
- Multi-language support including Arabic RTL
- Tor hidden service support
- Docker deployment
- TOTP 2FA
- Firebase Google authentication (optional)

#### Security
- API keys stored as SHA-256 hashes only
- Checkout URLs include HMAC tokens
- PBKDF2 encryption for sensitive database fields
- bcrypt password hashing
