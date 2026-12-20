# Changelog

All notable changes to this project will be documented in this file.

This project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased](https://github.com/alexdlaird/amazon-orders/compare/6.0.4...HEAD)

### Added

- Optional `AmazonOrders.get_refund_statuses(order)` and offline `parse_refund_status` read product and destination details from supported US return/refund pages.
- `Order.refunds` lists the date and amount of each completed refund shown in the order details. JSON and YAML orders include a `refunds` list. Order CSV output gains `refunds_count` and `refunds` columns.

## [6.0.4](https://github.com/alexdlaird/amazon-orders/compare/6.0.3...6.0.4) - 2026-12-20

### Fixed

- `AmazonOrders.get_invoices()` includes the Printable Order Summary when Amazon's invoice list uses its new link, rather than leaving it out.

## [6.0.3](https://github.com/alexdlaird/amazon-orders/compare/6.0.2...6.0.3) - 2026-12-15

### Added

- `Transaction.order_numbers`, every Order number on a Transaction that combines several Orders.

### Fixed

- `Transaction.seller` is `None`, rather than an Order number, on a Transaction that combines several Orders, as it already was for a single Order.

## [6.0.2](https://github.com/alexdlaird/amazon-orders/compare/6.0.1...6.0.2) - 2026-12-08

### Fixed

- Stability and bug fixes.

## [6.0.1](https://github.com/alexdlaird/amazon-orders/compare/6.0.0...6.0.1) - 2026-12-03

### Fixed

- `Order.items` and `Shipment.items` from the Order history page include Items shown as a grid of images.
- `Item.title` and `Recipient.name` honor `warn_on_missing_required_field`.

## [6.0.0](https://github.com/alexdlaird/amazon-orders/compare/5.4.1...6.0.0) - 2026-11-11

### Added

- Support for Python 3.14 and 3.15.
- Documentation improvements.

### Removed

- The deprecated `AmazonOrders.parse_order_details()` and `parse_order_search()`, use `parse_order()` and `parse_search_orders()`.
- The deprecated `order-transactions` command, use `transactions --order-id`.
- The deprecated `AmazonOrders.get_family_members()` and `family-members` command, use `get_orders_page()`'s `household_members` and `orders`.
- The deprecated `amazonorders.forms`, `amazonorders.contrib`, `amazonorders.region_data`, and `amazonorders.session.IODefault`, use their `amazonauth` equivalents.
- The deprecated `amazonorders.util` `AmazonSessionResponse`, `cleanup_html_text`, `has_display`, `load_class`, `select`, and `select_one`, and `amazonorders.selectors` `Selector` and `SelectorsFromText`, use `amazonauth.util` and `amazonauth.selectors`.
- The `captcha` extra, since `amazon-auth` 1.1 no longer auto-solves the legacy image Captcha. To keep auto-solve, pin `amazon-auth[captcha]<1.1`.

## [5.4.1](https://github.com/alexdlaird/amazon-orders/compare/5.4.0...5.4.1) - 2026-11-11

### Changed

- Requires `amazon-auth` 1.0.

## [5.4.0](https://github.com/alexdlaird/amazon-orders/compare/5.3.2...5.4.0) - 2026-11-11

### Added

- Multiple Amazon accounts, each with its own sessions, chosen with `--account` or the `account` config key.
- `AmazonOrdersEncryptedPageError`, raised when Amazon serves an Order history page with its Order cards encrypted.

### Changed

- The `update-config` command saves only the key it's given, not the other options it's run with, and no longer prints the value it saved.

## [5.3.2](https://github.com/alexdlaird/amazon-orders/compare/5.3.1...5.3.2) - 2026-11-10

### Added

- `AmazonOrdersChallengeUnsolvedError`, raised when a sign-in challenge form can't handle the challenge it was given, so the next one registered for it is tried.
- `Item.subscription_frequency`, the Subscribe & Save delivery frequency of an Item (e.g. "Every 2 months").

### Changed

- Documentation improvements.

### Fixed

- `OutputFormatter.format()` raises an error for an unknown output format, instead of rendering CSV.
- Bug fixes and stability improvements.

## [5.3.1](https://github.com/alexdlaird/amazon-orders/compare/5.3.0...5.3.1) - 2026-11-09

### Deprecated

- `AmazonOrders.parse_order_details()` and `parse_order_search()`, renamed to `parse_order()` and `parse_search_orders()`.
- The `order-transactions` command, use `transactions --order-id`.

### Fixed

- Bug fixes and stability improvements.

## [5.3.0](https://github.com/alexdlaird/amazon-orders/compare/5.2.2...5.3.0) - 2026-11-09

### Changed

- Sign-in now builds on [`amazon-auth`](https://github.com/alexdlaird/amazon-auth), which `amazon-orders` depends on: `AmazonSession`, the sign-in forms, the WAF challenge solvers, browser sign-in, the exceptions, config, constants, selectors and region data. Every import, name, extra, CLI command, config key and environment variable keeps working.
- Log messages from that code come from `amazonauth` loggers (e.g. `amazonauth.session`), which `--debug` also shows, and tracebacks name `amazon-auth`'s classes (e.g. `AmazonAuthError`, which `AmazonOrdersError` is). Messages naming a class path give its `amazonauth` one (e.g. `amazonauth.contrib.browser.playwright.PlaywrightJSAuthForm`); the `amazonorders` path still works in `auth_forms_classes`.
- Documentation improvements.

### Deprecated

- `amazonorders.forms`, `amazonorders.contrib`, `amazonorders.region_data`, and `amazonorders.session.IODefault`, use their `amazonauth` equivalents.
- `amazonorders.util`'s `AmazonSessionResponse`, `cleanup_html_text`, `has_display`, `load_class`, `select`, and `select_one`, and `amazonorders.selectors`' `Selector` and `SelectorsFromText`, use `amazonauth.util` and `amazonauth.selectors`.

### Fixed

- Bug fixes and stability improvements.

## [5.2.2](https://github.com/alexdlaird/amazon-orders/compare/5.2.1...5.2.2) - 2026-11-09

### Fixed

- `parse_tracking()` parses the tracking page of a shipment that has not shipped yet, instead of raising.
- `Order.order_placed_date` is parsed on a Whole Foods Market in-store purchase's details page.
- `Tracking.carrier` is documented as `None` when the page names no carrier.

### Security

- The `Host` header is no longer pinned, which sent Amazon's session cookies to any host requested, including through an off-site redirect.

## [5.2.1](https://github.com/alexdlaird/amazon-orders/compare/5.2.0...5.2.1) - 2026-10-31

### Added

- `parse_failures` on every entity, the fields that failed to parse and were left `None`, to tell them apart from fields that are `None` by design.

### Changed

- `safe_simple_parse()`'s warning names the selector that failed, instead of `simple_parse`.

## [5.2.0](https://github.com/alexdlaird/amazon-orders/compare/5.1.0...5.2.0) - 2026-10-25

### Added

- `Orders`, which `get_orders_page()` now returns, with `household_members`: the Amazon Household members whose Orders the account can view, read from the same page, to pass as `family_member_id`. The `orders` command lists them after the Orders.

### Changed

- An account in an Amazon Household gets the whole household's Orders by default, as Amazon's Order history now does. Pass `family_member_id="self"` (or `--family-member-id self`) for only the account's own.

### Deprecated

- `AmazonOrders.get_family_members()`, use `get_orders_page()`'s `household_members`.
- The `family-members` command, use `orders`, which lists the Amazon Household members after the Orders.

### Fixed

- `get_family_members()` and `family_member_id` use Amazon's new `householdMembers` Order history filter, which replaced `familyMemberId`.

## [5.1.0](https://github.com/alexdlaird/amazon-orders/compare/5.0.0...5.1.0) - 2026-10-24

### Added

- `AmazonSession.check_session(verify=True)` and `check-session --verify`, to ask Amazon whether it still accepts the persisted session.

## [5.0.0](https://github.com/alexdlaird/amazon-orders/compare/4.12.0...5.0.0) - 2026-10-23

### Changed

- `AmazonOrders.get_invoices()` gets an Order's Printable Order Summary directly when the Order has no invoice list.
- A required field that can't be parsed now always raises `AmazonOrdersEntityError`.
- Renamed `Constants.INVOICE_PDFS_ROUTE`, `INVOICE_PDFS_URL`, and `INVOICE_PDFS_ORDER_ID_QUERY_PARAM` to `INVOICES_ROUTE`, `INVOICES_URL`, and `INVOICES_ORDER_ID_QUERY_PARAM`.

### Removed

- The deprecated `history`, `search`, `gift-card-balance`, `gift-card-activity`, `invoice`, and `invoice-pdfs` commands.
- The deprecated `AmazonOrders.get_order_history()`, `get_order_history_page()`, `parse_order_history()`, `get_invoice()`, `get_invoice_pdfs()`, `parse_invoice_pdfs()`, and `download_invoice_pdf()`, `AmazonGiftCards.get_balance()`, `get_gift_card_activity()`, and `parse_gift_card_activity()`, `InvoicePdf`, and `OutputFormatter.invoice_pdf_text()`.
- `next_page_data` on `get_transactions()` and `next_page_url` on `get_gift_cards()`, resume with the `cursor` of `get_transactions_page()` and `get_gift_cards_page()`.
- The deprecated `AMAZON_BASE_URL` environment variable, use `AMAZON_DOMAIN`.
- The deprecated `AwsWafForm._solve_token()` and `_solve_visual_captcha()`, use `solve_token()` and `solve_visual_captcha()`.

### Fixed

- Bug fixes and stability improvements.

## [4.12.0](https://github.com/alexdlaird/amazon-orders/compare/4.11.0...4.12.0) - 2026-10-23

### Added

- `AmazonGiftCards.get_gift_cards()`, `get_gift_cards_page()`, `parse_gift_cards()`, and the `gift-cards` command, for the Gift Card balance and activity.
- `AmazonOrders.get_invoices()`, `parse_invoices()`, `download_invoice()`, the `Invoice` entity, and the `invoices` command, for an Order's invoices, including the Printable Order Summary.

### Deprecated

- The `history` and `search` commands, renamed to `orders` and `search-orders`.
- `AmazonOrders.get_order_history()`, `get_order_history_page()`, and `parse_order_history()`, renamed to `get_orders()`, `get_orders_page()`, and `parse_orders()`.
- `AmazonGiftCards.get_balance()`, `get_gift_card_activity()`, `parse_gift_card_activity()`, and the `gift-card-balance` and `gift-card-activity` commands, use `get_gift_cards()`, `parse_gift_cards()`, and `gift-cards`.
- `AmazonOrders.get_invoice()`, `get_invoice_pdfs()`, `parse_invoice_pdfs()`, `download_invoice_pdf()`, `InvoicePdf`, `OutputFormatter.invoice_pdf_text()`, and the `invoice` and `invoice-pdfs` commands, use `get_invoices()`, `parse_invoices()`, `download_invoice()`, `Invoice`, `invoice_text()`, and `invoices`.

### Fixed

- An Order history page served with its Order cards encrypted is re-requested as its no-JavaScript fallback.
- Bug fixes and stability improvements.

## [4.11.0](https://github.com/alexdlaird/amazon-orders/compare/4.10.0...4.11.0) - 2026-10-23

### Added

- `AmazonOrders.search_orders()` and the `search` command, to search the Order history.
- `PlaywrightBrowserLogin` hooks, to customize the sign-in.

### Fixed

- Bug fixes and stability improvements.

## [4.10.0](https://github.com/alexdlaird/amazon-orders/compare/4.9.6...4.10.0) - 2026-10-21

### Added

- `amazonorders.util.has_display()`, the display check made before opening a browser window.

### Changed

- Each Amazon site keeps its own session (e.g. `cookies.amazon.de.json`), so signing in to one with `domain` no longer signs out of another.

### Fixed

- Akamai's interstitial JavaScript challenge is now detected, and `PlaywrightJSAuthForm` tries to resolve it in the browser.
- Bug fixes and stability improvements.

## [4.9.6](https://github.com/alexdlaird/amazon-orders/compare/4.9.5...4.9.6) - 2026-10-21

### Added

- `AmazonPrime`, the `PrimePayment` entity, and the `prime-payments` CLI command, for the Prime membership payment history.

### Fixed

- Bug fixes and stability improvements.

## [4.9.5](https://github.com/alexdlaird/amazon-orders/compare/4.9.4...4.9.5) - 2026-10-20

### Added

- `InvoicePdf` entity, `AmazonOrders.get_invoice_pdfs()`, `parse_invoice_pdfs()`, and `download_invoice_pdf()`, and the `invoice-pdfs` CLI command (with `--download`), for an Order's invoice PDFs, including credit notes.
- Parsing of `amazon.de` in English, with British English labels ("Postage & Packing", "Estimated VAT").

### Fixed

- `Recipient.address` keeps every line of the address, including the country.
- Bug fixes and stability improvements.

## [4.9.4](https://github.com/alexdlaird/amazon-orders/compare/4.9.3...4.9.4) - 2026-10-19

### Added

- `FamilyMember` entity, `AmazonOrders.get_family_members()` and `parse_family_members()`, `family_member_id` on `get_order_history()` and `get_order_history_page()`, and the `family-members` CLI command and `history --family-member-id`, for the Orders of Amazon Household members (e.g. linked Teen accounts).
- Support for Amazon's new passkey auth flow, continuing with the password.

### Fixed

- Bug fixes and stability improvements.

## [4.9.3](https://github.com/alexdlaird/amazon-orders/compare/4.9.2...4.9.3) - 2026-10-18

### Fixed

- Bug fixes and stability improvements.

## [4.9.2](https://github.com/alexdlaird/amazon-orders/compare/4.9.1...4.9.2) - 2026-10-15

### Added

- `Constants.BROWSER_HEADERS`, `REGION_CURRENCY_OVERRIDES`, `ZERO_DECIMAL_CURRENCY_SYMBOLS`, `region_auth_cookie()`, and `region_currency_symbol()`, so a `constants_class` can override a browser's headers, or a site's auth cookie or currency symbol.

### Deprecated

- `AwsWafForm`'s `_solve_token()` and `_solve_visual_captcha()`, renamed to `solve_token()` and `solve_visual_captcha()`.

### Fixed

- Sign-in on Amazon sites other than `.com`, `.ca`, `.co.jp`, `.co.uk`, `.com.au`, `.de`, `.in`, and `.it` now checks for that site's own auth cookie.
- Bug fixes and stability improvements.

## [4.9.1](https://github.com/alexdlaird/amazon-orders/compare/4.9.0...4.9.1) - 2026-10-14

### Added

- `--progress` and `--no-progress` CLI flags, to force the progress status on or off.
- Browser sign-in first tries Chrome, then Edge, and then falls back to downloading a browser.

### Fixed

- The CLI's progress spammed a newline for every update in `4.9.0` instead of animating, and now shows the overall total when known.
- Bug fixes and stability improvements.

## [4.9.0](https://github.com/alexdlaird/amazon-orders/compare/4.8.1...4.9.0) - 2026-10-14

### Added

- English pages on any Amazon site that offers them, whatever language the account is set to, including `amazon.com`, and with `domain` and no language package (e.g. `amazon.de`, `amazon.fr`, `amazon.co.jp`).
- Sign-in and currency symbols for more non-`.com` Amazon sites (e.g. `amazon.fr`, `amazon.co.za`).
- Browser sign-in with any browser Playwright supports, using the installed Chrome by default, with `browser` and `browser_executable_path`.
- `AMAZON_<KEY>` environment variables for every config value (e.g. `AMAZON_MAX_AUTH_ATTEMPTS`), which take precedence over `config.yml`.
- Progress status while the CLI fetches history, and a `progress` callback to do the same with the API.

### Changed

- To read another language on a site that offers English, set `REQUEST_COOKIES` or `Accept-Language` to it in your language package or `constants_class`. See [the docs](https://amazon-orders.readthedocs.io/language-packages.html#building-a-language-package).

### Deprecated

- `AMAZON_BASE_URL`, use `AMAZON_DOMAIN`.

### Removed

- `AMAZON_CURRENCY_SYMBOL`, superseded by full regional support.

### Fixed

- Bug fixes and stability improvements.

## [4.8.1](https://github.com/alexdlaird/amazon-orders/compare/4.8.0...4.8.1) - 2026-10-13

### Added

- `Constants.REQUEST_COOKIES`, to send cookies with every request.

### Fixed

- Bug fixes and stability improvements.

## [4.8.0](https://github.com/alexdlaird/amazon-orders/compare/4.7.1...4.8.0) - 2026-10-09

### Added

- `login --browser`, and `PlaywrightBrowserLogin`, to sign in on Amazon's own page in a browser window, so `amazon-orders` never needs to store your credentials.
- `Tracking` entity, `AmazonOrders.get_tracking()` and `parse_tracking()`, and `Shipment.shipment_id`, for a Shipment's carrier and tracking number.

### Fixed

- Bug fixes and stability improvements.

## [4.7.1](https://github.com/alexdlaird/amazon-orders/compare/4.7.0...4.7.1) - 2026-10-07

### Added

- `AmazonGiftCards`, the `GiftCardActivity` entity, and the `gift-card-balance` and `gift-card-activity` CLI commands, for the Gift Card balance and activity.

### Fixed

- Bug fixes and stability improvements.

## [4.7.0](https://github.com/alexdlaird/amazon-orders/compare/4.6.1...4.7.0) - 2026-10-06

### Added

- `parse_currency()`, `parse_date()`, `parse_count()`, and `parse_order_number()` on `Constants`, and page text attributes on `Selectors` (e.g. `FIELD_ORDER_GRAND_TOTAL_LABELS`), so every word and format the parsers use can be overridden.
- `TransactionsPage`, `Transaction.from_fields()`, and the `transactions_page_class` and `transaction_class` config keys, to override how the Transactions page and its Transactions are parsed.
- `language_package` config key, to use a separately published language package. See [the docs](https://amazon-orders.readthedocs.io/language-packages.html) for building one.
- Currency symbols for more non-`.com` Amazon sites (e.g. `amazon.pl`, `amazon.com.tr`, `amazon.ae`).

### Fixed

- Bug fixes and stability improvements.

## [4.6.1](https://github.com/alexdlaird/amazon-orders/compare/4.6.0...4.6.1) - 2026-10-03

### Added

- Improved sign-in, session, and currency and date parsing for non-`.com` Amazon sites, including `amazon.co.jp`.
- `DECIMAL_SEPARATOR`, `THOUSANDS_SEPARATOR`, and `CURRENCY_FORMAT` on `Constants`, and currency parsing for either decimal mark (e.g. `$1,234.56`, `1.234,56 €`, `12,99 €`, or `CHF 1'234.50`).

### Fixed

- Bug fixes and stability improvements.

## [4.6.0](https://github.com/alexdlaird/amazon-orders/compare/4.5.0...4.6.0) - 2026-09-10

### Added

- `Parsable.to_dict()`, serializing an entity and its nested entities to a `dict` of primitives.
- `OutputFormatter`, which renders entities as `text`, `json`, `yaml`, or `csv`, and the `output_class` config key to override it.
- CLI `--output` option on `history`, `order`, `transactions`, and `order-transactions`, for `text` (the default), `json`, `yaml`, or `csv` output.

### Changed

- Constructing an `AmazonOrdersConfig` no longer creates the config, output, or cookie jar directories. Each is now provisioned by the code that writes to it (`save()`, the session's debug page writes, and the session's cookie persistence), so a config built only to drive the `parse_*` methods has no filesystem side effects.

### Fixed

- Bug fixes and stability improvements.

## [4.5.0](https://github.com/alexdlaird/amazon-orders/compare/4.4.7...4.5.0) - 2026-09-02

### Added

- `AmazonOrders.parse_order_history()`, `AmazonOrders.parse_order_details()`, and `AmazonTransactions.parse_transactions()`, which parse already-fetched page HTML without a session.

### Changed

- **Breaking:** `Order.payment_method_last_4` is now a `str` rather than an `int`, preserving leading zeros and matching `Transaction.payment_method_last_4`. Numeric comparisons must become string comparisons (`== "1234"`).

### Fixed

- `Shipment.items` and `Order.items` from the Order history page no longer omit Items when a Shipment holds more than one.
- `get_order()` now parses the charge summary on digital (`D01-`) order details pages.
- `get_order_history()` no longer raises on empty Order history pages (a digital window with no Orders, or a `start_index` past the end), or on Order counts containing a thousands separator.

## [4.4.7](https://github.com/alexdlaird/amazon-orders/compare/4.4.6...4.4.7) - 2026-08-02

### Fixed

- `get_order()` now fetches Whole Foods Market orders via their dedicated details page instead of raising `AmazonOrdersNotFoundError` on redirect.

## [4.4.6](https://github.com/alexdlaird/amazon-orders/compare/4.4.5...4.4.6) - 2026-07-20

### Fixed

- `PlaywrightManualWafForm` alongside `PlaywrightAcicForm` now opens a visible browser to solve ACIC-embedded challenges manually.

## [4.4.5](https://github.com/alexdlaird/amazon-orders/compare/4.4.4...4.4.5) - 2026-07-15

### Fixed

- CLI `history` crash when using `--last-30-days` or `--last-3-months`.
- CLI `history --start-index` now validates non-numeric input.

## [4.4.4](https://github.com/alexdlaird/amazon-orders/compare/4.4.3...4.4.4) - 2026-07-07

### Added

- `Order.is_whole_foods`, identifying Whole Foods Market in-store and receipt orders.
- `Order.item_count`, for orders where Amazon shows an item count rather than a line-item list (e.g. Whole Foods Market, eGift orders).
- Full-details parsing for Whole Foods Market in-store (FOPO) orders via their dedicated `/fopo/order-details` page, populating `items`, `subtotal`, `estimated_tax`, and `payment_method`.
- `Item.asin`, the product ASIN parsed from `Item.link` (`None` when the link is not a product page).

### Changed

- `Order.grand_total` now populated for Whole Foods Market orders (previously skipped as unsupported).
- `Item.link` is now `Optional[str]` (`None` for items without an Amazon detail page).

## [4.4.3](https://github.com/alexdlaird/amazon-orders/compare/4.4.2...4.4.3) - 2026-07-06

## [4.4.2](https://github.com/alexdlaird/amazon-orders/compare/4.4.1...4.4.2) - 2026-07-05

### Added

- `request_timeout` config key (defaults to `None`) controlling the timeout passed to each HTTP request.
- `Order.is_whole_foods`, identifying Whole Foods Market purchases (in-store/FOPO purchases and Whole Foods receipt orders).
- `Order.item_count`, the number of items in a purchase when Amazon summarizes the count instead of listing the items (e.g. Whole Foods Market and eGift orders).
- Full-details support for Whole Foods Market in-store purchases: when `full_details=True`, these orders are fetched from their dedicated `/fopo/order-details` page (which the standard order-details endpoint does not serve) and populate `items` (title, price, image, link, and whole-unit `quantity`), `subtotal`, `estimated_tax`, `payment_method`, and `payment_method_last_4`.

### Changed

- `Order.order_number` now uses the caller-supplied value as a fallback when the order number cannot be parsed from the details page; previously documented but unintuitive behavior.
- `Order.grand_total` is now populated for Whole Foods Market orders from the order history page (previously skipped as an unsupported order type).
- `Item.link` is now optional (`None` for line items without an Amazon detail page, such as ASINLESS Whole Foods Market items) rather than raising when no link is present.

## [4.4.1](https://github.com/alexdlaird/amazon-orders/compare/4.4.0...4.4.1) - 2026-07-04

### Fixed

- Parsing of some `Order` fields on older order pages using the `chargeSummary` layout.

## [4.4.0](https://github.com/alexdlaird/amazon-orders/compare/4.3.1...4.4.0) - 2026-06-12

### Added

- `PlaywrightAcicForm` now solves visual grid Puzzles (e.g. "Choose all the buckets") automatically when a WAF solver extra is configured. Puzzles are detected and solved in a loop alongside the existing WAF token challenge, handling any combination Amazon presents.
- `AwsWafForm._solve_visual_captcha()` subclass hook for Puzzle classification. `CapSolverWafForm` implements this via the `AwsWafClassification` task type.
- `browser_timeout` config key (defaults to 30s) controlling how long the browser waits for challenge elements to appear.
- Build and stability improvements.

## [4.3.1](https://github.com/alexdlaird/amazon-orders/compare/4.3.0...4.3.1) - 2026-06-07

### Added

- `AmazonOrders.get_invoice()` to fetch an Order's print-friendly invoice page, returning the response (including its parsed HTML) for rendering or printing.
- `AmazonTransactions.get_transactions()` `order_id` parameter to scope results to a single Order server-side via Amazon's `transactionTag` filter, bypassing the `days` window.

## [4.3.0](https://github.com/alexdlaird/amazon-orders/compare/4.2.2...4.3.0) - 2026-06-07

### Added

- `[browser]` optional extra (`pip install amazon-orders[browser]`) for handling JavaScript-based authentication challenges via a headless browser. See [the docs](https://amazon-orders.readthedocs.io/browser.html) for setup.
  - `PlaywrightAcicForm` handles the ACIC challenge page. If an embedded WAF is present, it delegates automatically to any configured WAF solver extra.
  - `PlaywrightJSAuthForm` is a best-effort handler for the JS bot-detection page.
  - `PlaywrightManualWafForm` opens a **visible** browser window for you to solve the challenge yourself, suitable when a display is available.
- `browser` config key and `AMAZON_BROWSER` environment variable to select between `chromium` (default) and `firefox` browser user agents.
- `Transaction.payment_method_last_4`, the masked card digits parsed from `payment_method`, mirroring the existing field on `Order`.

### Changed

- JavaScript-based authentication challenge errors now direct users to the `[browser]` extra rather than reporting the challenge as unsolvable.
- All user-facing error messages that include install commands now wrap those commands in backticks.

## [4.2.2](https://github.com/alexdlaird/amazon-orders/compare/4.2.1...4.2.2) - 2026-06-06

### Fixed

- Improved error messaging for known JavaScript-based authentication challenges.

## [4.2.1](https://github.com/alexdlaird/amazon-orders/compare/4.2.0...4.2.1) - 2026-05-08

### Changed

- WAF solver API keys can now also be set via `AmazonOrdersConfig` (under the lowercased env var name, e.g. `capsolver_api_key`), matching the precedence pattern used for other credentials.

## [4.2.0](https://github.com/alexdlaird/amazon-orders/compare/4.1.0...4.2.0) - 2026-05-08

### Added

- Support for AWS WAF solving via third-party providers like CapSolver (`pip install amazon-orders[capsolver]`), Anti-Captcha (`pip install amazon-orders[anticaptcha]`), and 2Captcha (`pip install amazon-orders[2captcha]`). See [the docs](https://amazon-orders.readthedocs.io/waf.html) for setup.
- `auth_forms_classes` config option for plugging custom `AuthForm` subclasses into the auth chain without code changes.
- `AmazonSession.default_auth_forms()` static helper that returns the default form chain so callers can more easily extend it.
- Configurable Amazon domain for non-`.com` sites via the `domain` parameter on `AmazonSession`, the `domain` config field, and the `--domain` CLI flag.
- Improved currency parsing for English non-`.com` Amazon sites.

## [4.1.0](https://github.com/alexdlaird/amazon-orders/compare/4.0.19...4.1.0) - 2026-05-03

### Added

- Python 3.13 support.

### Changed

- `amazoncaptcha` is now an optional dependency. Install with `pip install amazon-orders[captcha]` to enable Captcha auto-solve (only compatible with Python <=3.12. When not installed, Captcha challenges fall back to manual entry.

### Deprecated

- Captcha auto-solve via `amazoncaptcha` is likely to be removed in the future, since Amazon has continued to phase out OCR-style Captchas in favor of WAF.

## [4.0.19](https://github.com/alexdlaird/amazon-orders/compare/4.0.18...4.0.19) - 2026-04-29

### Added

- Build and stability improvements.

## [4.0.18](https://github.com/alexdlaird/amazon-orders/compare/4.0.17...4.0.18) - 2025-12-06

### Added

- Order history can now be fetched by `last30` or `months-3` in addition to year-based filtering. Args added to CLI for this functionality are `--last-30-days` and `--last-3-months`.

## [4.0.17](https://github.com/alexdlaird/amazon-orders/compare/4.0.16...4.0.17) - 2025-11-23

### Added

- `warn_on_missing_required_field` to the config file, set to `True`  to log a warning message instead of raising an exception when a required fields are missing.

## [4.0.16](https://github.com/alexdlaird/amazon-orders/compare/4.0.15...4.0.16) - 2025-09-09

### Added

- Stability improvements to auth flow.

## [4.0.15](https://github.com/alexdlaird/amazon-orders/compare/4.0.14...4.0.15) - 2025-09-08

### Added

- Stability improvements to auth flow.

## [4.0.14](https://github.com/alexdlaird/amazon-orders/compare/4.0.13...4.0.14) - 2025-08-24

### Added

- Support for Amazon's new claim for in the auth flow.
- Stability improvements to auth flow.

### Fixed

- Issue printing cancelled orders in CLI.

## [4.0.13](https://github.com/alexdlaird/amazon-orders/compare/4.0.12...4.0.13) - 2025-07-28

### Fixed

- Parsing cancelled orders in history.
- Selector stability for parsing order ID and date.

## [4.0.12](https://github.com/alexdlaird/amazon-orders/compare/4.0.11...4.0.12) - 2025-07-24

### Added

- Documentation improvements.

## [4.0.11](https://github.com/alexdlaird/amazon-orders/compare/4.0.10...4.0.11) - 2025-07-14

### Added

- Support for automating Amazon's new Captcha solution that is pre-populated in the form field.

### Removed

- Support for Python 3.8.

## [4.0.10](https://github.com/alexdlaird/amazon-orders/compare/4.0.9...4.0.10) - 2025-07-12

### Added

- `Order.multibuy_discount`, `Order.amazon_discount`, `Order.gift_card`, and `Order.gift_wrap` fields, which are now parsed alongside other subtotals.

## [4.0.9](https://github.com/alexdlaird/amazon-orders/compare/4.0.8...4.0.9) - 2025-07-09

### Added

- Support for parsing shipping data from new `data-component` tag.
- `Order.reward_points` field, which is now parsed alongside other subtotals.

### Fixed

- Edge case where `Order.subscription_discount` was not populated.

## [4.0.8](https://github.com/alexdlaird/amazon-orders/compare/4.0.7...4.0.8) - 2025-06-27

### Fixed

- Edge case where, when `start_index` exceeds number of orders for the account, an exception was thrown. Now returns an empty list.

## [4.0.7](https://github.com/alexdlaird/amazon-orders/compare/4.0.6...4.0.7) - 2025-05-27

### Added

- Stability improvements.
- Documentation improvements.

### Fixed

- Edge cases where, when zero orders and/or zero transactions existed in the account, an exception was thrown. Now returns an empty list.

## [4.0.6](https://github.com/alexdlaird/amazon-orders/compare/4.0.5...4.0.6) - 2025-05-12

### Added

- Stability improvements for auth flow.

## [4.0.5](https://github.com/alexdlaird/amazon-orders/compare/4.0.4...4.0.5) - 2025-05-01

### Added

- Ability to pass `next_page_data` to [get_transactions()](https://amazon-orders.readthedocs.io/api.html#amazonorders.transactions.AmazonTransactions.get_transactions).
- Stability improvements.
- Documentation improvements (including adding [AmazonTransactions](https://amazon-orders.readthedocs.io/api.html#amazonorders.transactions.AmazonTransactions) to docs).

## [4.0.4](https://github.com/alexdlaird/amazon-orders/compare/4.0.3...4.0.4) - 2025-04-30

### Added

- Stability improvements and increased test coverage.
- Documentation improvements.

## [4.0.3](https://github.com/alexdlaird/amazon-orders/compare/4.0.2...4.0.3) - 2025-04-29

### Added

- Stability improvements for auth flow.
- Documentation improvements.

## [4.0.2](https://github.com/alexdlaird/amazon-orders/compare/4.0.1...4.0.2) - 2025-04-25

### Added

- Stability improvements for auth flow.
- Documentation improvements.

## [4.0.1](https://github.com/alexdlaird/amazon-orders/compare/4.0.0...4.0.1) - 2025-04-22

### Added

- Stability improvements around cookies, authentication, and logout.

## [4.0.0](https://github.com/alexdlaird/amazon-orders/compare/3.2.19...4.0.0) - 2025-04-21

### Added

- Improvements to error handling and logging when persisted session expires.
- Stability improvements.

### Changed

- `AmazonOrders.get_order_history()` now fetches each individual order using `asyncio` for 5-10x performance improvements.
- `AmazonOrders.request` now takes `persist_cookies`, which defaults to `False`. Cookies are now only persisted when the login form is submitted, rather than with every request.
- `AmazonSession` is now thread-safe.
- Support for Amazon's new login auth flow.
- Renamed `constants.Constants.TRANSACTION_HISTORY_LANDING_ROUTE` to `constants.Constants.TRANSACTION_HISTORY_ROUTE`.
- Renamed `constants.Constants.TRANSACTION_HISTORY_LANDING_URL` to `constants.Constants.TRANSACTION_HISTORY_URL`.
- Testing environment variables are now consistently prefixed with `AMAZON_`.

### Removed

- `AmazonSession.last_response` and `AmazonSession.last_response_parsed`. These variables forced `AmazonSession` in to a statefulness that means its underlying functionality cannot be made async. Use the response object [AmazonSessionResponse](https://amazon-orders.readthedocs.io/api.html#amazonorders.util.AmazonSessionResponse) instead.
- `constants.Constants.ORDER_HISTORY_LANDING_URL`.
- Evaluation of `OTP_SECRET_KEY`, use `AMAZON_OTP_SECRET_KEY`.
- Removed `SIGN_IN_REDIRECT_URL`, as it is no longer needed with the new auth flow.

## [3.2.19](https://github.com/alexdlaird/amazon-orders/compare/3.2.18...3.2.19) - 2025-04-21

### Added

- [`AmazonSession.otp_secret_key`](https://amazon-orders.readthedocs.io/api.html#amazonorders.session.AmazonSession.otp_secret_key) field.
- Values for `username`, `password`, and `otp_secret_key` stored in `AmazonOrdersConfig` will now be used in precedence chain.
- Stability improvements to authentication flows.

### Changed

- `OTP_SECRET_KEY` is replaced with `AMAZON_OTP_SECRET_KEY`. Evaluation of `OTP_SECRET_KEY` will be removed in the next major release.

## [3.2.18](https://github.com/alexdlaird/amazon-orders/compare/3.2.17...3.2.18) - 2025-04-16

### Added

- Documentation improvements.

### Changed

- Paging is more clear now, based on [the value of `keep_paging`](https://amazon-orders.readthedocs.io/api.html#amazonorders.orders.AmazonOrders.get_order_history) (`--single-page` from the CLI) rather than evaluating `start_index`.

## [3.2.17](https://github.com/alexdlaird/amazon-orders/compare/3.2.16...3.2.17) - 2025-04-15

### Added

- Authentication will now use environment variables `AMAZON_USERNAME` and `AMAZON_PASSWORD`, if present.
- OTP can now be auto-solved if environment variable `OTP_SECRET_KEY` is populated with a time-based secret key. 
- Documentation improvements.

## [3.2.16](https://github.com/alexdlaird/amazon-orders/compare/3.2.15...3.2.16) - 2025-04-09

### Added

- [`Order.index` field](https://amazon-orders.readthedocs.io/api.html#amazonorders.entity.order.Order.index).
- Fixes for parsing issues from orders made at physical Amazon Store.

## [3.2.15](https://github.com/alexdlaird/amazon-orders/compare/3.2.14...3.2.15) - 2025-03-09

### Fixed

- Issue where `AmazonOrdersConfig` could not be pickled.

## [3.2.14](https://github.com/alexdlaird/amazon-orders/compare/3.2.13...3.2.14) - 2025-03-08

### Added

- `Order.free_shipping` field.

### Fixed

- Duplicate currency symbol in CLI output for Order details.

## [3.2.13](https://github.com/alexdlaird/amazon-orders/compare/3.2.12...3.2.13) - 2025-03-02

### Fixed

- Broken parsing when `Transaction.order_number` is not selected from `<a>` tag.
- Parsing issue with `Transaction.seller` in pending Transactions.

## [3.2.12](https://github.com/alexdlaird/amazon-orders/compare/3.2.11...3.2.12) - 2025-02-24

### Fixed

- `Order.coupon_savings` and `Order.promotion_applied` may have multiple values, sum if so.

## [3.2.11](https://github.com/alexdlaird/amazon-orders/compare/3.2.10...3.2.11) - 2025-02-23

### Added

- `Order.coupon_savings` field, which is now parsed alongside other subtotals.

## [3.2.10](https://github.com/alexdlaird/amazon-orders/compare/3.2.9...3.2.10) - 2025-02-21

### Fixed

- When `full_details=True` is set and an Order's details page can't be parsed, the partial Order will still be returned (along with a warning that it's not fully populated).
- Broken parsing when Amazon renders a completely empty Transaction div.

## [3.2.9](https://github.com/alexdlaird/amazon-orders/compare/3.2.8...3.2.9) - 2025-02-19

### Added

- Further support for Amazon's new `data-component` tag on order ID and order date.

## [3.2.8](https://github.com/alexdlaird/amazon-orders/compare/3.2.7...3.2.8) - 2025-02-18

### Added

- Dependency and documentation improvements (including fixing links to BeautifulSoup entities).

## [3.2.7](https://github.com/alexdlaird/amazon-orders/compare/3.2.6...3.2.7) - 2025-02-17

### Added

- Fixes for parsing Amazon Fresh and Whole Foods Market orders, so they no longer need to be skipped (but their Items and Shipments will still be empty).

## [3.2.6](https://github.com/alexdlaird/amazon-orders/compare/3.2.5...3.2.6) - 2025-02-17

### Added

- Add generic integration tests for Transactions, now in weekly run.
- Other test improvements.

### Fixed

- Broken parsing when Transaction is pending.

## [3.2.5](https://github.com/alexdlaird/amazon-orders/compare/3.2.4...3.2.5) - 2025-02-12

### Fixed

- Parsing errors on gift cards totals and broken item links due to changes in Amazon.com DOM.

## [3.2.4](https://github.com/alexdlaird/amazon-orders/compare/3.2.3...3.2.4) - 2025-02-11

### Added

- `Order.promotion_applied` field, which is now parsed alongside other subtotals.

### Fixed

- Broken parsing of Whole Foods Market orders, these are now skipped.
- Parsing issue on `Order.order_number` and `Order.order_placed` due to changes in Amazon.com DOM.

## [3.2.3](https://github.com/alexdlaird/amazon-orders/compare/3.2.2...3.2.3) - 2025-02-06

### Added

- `bs4_parser` to the config file, which allows for overriding the parser used by BeautifulSoup, defaulting to the built-in `html.parser`.

## [3.2.2](https://github.com/alexdlaird/amazon-orders/compare/3.2.1...3.2.2) - 2025-01-28

### Added

- Stability improvements.

### Fixed

- Broken parsing of Amazon Fresh orders, these are now skipped.

## [3.2.1](https://github.com/alexdlaird/amazon-orders/compare/3.2.0...3.2.1) - 2024-11-08

### Fixed

- Issues with parsing Items and Shipments using the new `data-component`, selectors made more precise.
- Transactions use `util` selector methods, so consistent use of trying a list of selectors is maintained.

## [3.2.0](https://github.com/alexdlaird/amazon-orders/compare/3.1.0...3.2.0) - 2024-11-07

### Added

- Support for [Transactions](https://amazon-orders.readthedocs.io/api.html#amazonorders.entity.transaction.Transactions).
- Improvements for currency parsing.

### Changed

- Renamed `AmazonOrderError` to [`AmazonOrdersError`](https://amazon-orders.readthedocs.io/api.html#amazonorders.exception.AmazonOrdersEntityError).

## [3.1.0](https://github.com/alexdlaird/amazon-orders/compare/3.0.0...3.1.0) - 2024-11-04

### Added

- `python-dateutil` as a dependency is now used to parse dates, increasing the types of dates supported and eliminating manually splittings strings apart to find the date.
- `parse_date` to [`simple_parse`](https://amazon-orders.readthedocs.io/api.html#amazonorders.entity.parsable.Parsable.simple_parse).
- Cleanup for parsing payment method.
- Cleanup for parsing currency totals.
- Stability improvements.

### Changed

- Replaced `simple_parse`'s `link` arg with a more generic [`attr_name`](https://amazon-orders.readthedocs.io/api.html#amazonorders.entity.parsable.Parsable.simple_parse) (pass "href" or "src" as the value for the same behavior).
- `Order.payment_method_last_4` parses to an `int`, and now uses `safe_simple_parse`.

## [3.0.0](https://github.com/alexdlaird/amazon-orders/compare/2.0.3...3.0.0) - 2024-11-03

### Added

- Retry support to CLI when stale session fails to authenticate the first time.
- Improvements to exception messages on auth failures.
- Documentation improvements.

### Fixed

- Several parsing issues with the implementation of Amazon's new `data-component` tag.

### Removed

- `Order.order_shipped_date`, this cannot be consistently parsed from Amazon.
- `Order.refund_completed_date`, this cannot be consistently parsed from Amazon.

## [2.0.3](https://github.com/alexdlaird/amazon-orders/compare/2.0.2...2.0.3) - 2024-11-01

### Added

- Further support for Amazon's new `data-component` tag on order price, seller, and return eligibility, and fixing an issue with `Shipment` parsing.
- [`Parsable.to_date()`](https://amazon-orders.readthedocs.io/api.html#amazonorders.entity.parsable.Parsable.to_date) attempts multiple date formats.

### Fixed

- An issue with `Shipment`s parsing with Amazon's new `data-component`.

## [2.0.2](https://github.com/alexdlaird/amazon-orders/compare/2.0.1...2.0.2) - 2024-10-30

### Added

- `item_class` to the config file, which allows for overriding the `Item` class.
- Support for Amazon's new `data-component` tag on order subtotals.
- Build and stability improvements.

### Fixed

- The return value of `Order._parse_recipient()` is now optional, so parsing doesn't break digital goods without a shipping address.
- Redundant order ID logic to parse from the URI, simplified to consistently fetch from page.
- Support for order details selector on Amazon's legacy digital orders page.

## [2.0.1](https://github.com/alexdlaird/amazon-orders/compare/2.0.0...2.0.1) - 2024-10-27

### Added

Build and stability improvements.

## [2.0.0](https://github.com/alexdlaird/amazon-orders/compare/1.1.4...2.0.0) - 2024-10-26

### Added

- Support for Amazon's new `data-component` tags.
- `order_class` to the config file, which allows for overriding the `Order` class.
- `shipment_class` to the config file, which allows for overriding the `Shipment` class.
- Simplified integration tests to more quickly catch regressions.
- Bug fixes and stability improvements.

### Changed

- Removed global constants in `amazonorders.constants`. Now [`amazonorders.constants.Constants`](https://amazon-orders.readthedocs.io/api.html#amazonorders.constants.Constants) and [`amazonorders.selectors.Selectors`](https://amazon-orders.readthedocs.io/api.html#amazonorders.selectors.Selectors) classes are used, can be overridden with `constants_class` and `selectors_class` in the config file.

### Removed

- `session.AUTH_FORMS`. Pass [`auth_forms` when instantiating `AmazonSession`](https://amazon-orders.readthedocs.io/api.html#amazonorders.session.AmazonSession) instead.

## [1.1.4](https://github.com/alexdlaird/amazon-orders/compare/1.1.3...1.1.4) - 2024-06-07

### Added

- Improvements to helper functions for simple parsing support (`prefix_split`, parsing improvements, and more).
- Bug fixes and stability improvements.

## [1.1.3](https://github.com/alexdlaird/amazon-orders/compare/1.1.2...1.1.3) - 2024-06-05

### Added

- Config is now managed through a YAML file, with support for CLI overrides.
- Documentation improvements.

### Fixed

- Parsing issues due to change in Amazon.com DOM.
- Other minor bug fixes.

## [1.1.2](https://github.com/alexdlaird/amazon-orders/compare/1.1.1...1.1.2) - 2024-05-18

### Added

- Build improvements.
- Documentation improvements.
- Test improvements (Amazon no longer provides the `condition` field in many cases).

### Fixed

- Raise `AmazonOrdersNotFoundError` when Order is not found.
- Prices with thousands separator now parse properly.

### Changed

- [AmazonOrder.debug](https://amazon-orders.readthedocs.io/api.html#amazonorders.orders.AmazonOrders.debug)
  defaults to the value
  of [AmazonSession.debug](https://amazon-orders.readthedocs.io/api.html#amazonorders.session.AmazonSession.debug)
  if an override is not passed.

## [1.1.1](https://github.com/alexdlaird/amazon-orders/compare/1.0.16...1.1.1) - 2024-04-09

### Added

- Build improvements.
- Test improvements.

### Changed

- Renamed `kwarg` passed to `IODefault.prompt()` from `captcha_img_url` to `img_url`.
- Renamed `kwarg` passed to `IODefault.prompt()` from `mfa_device_select_choices` to `choices`.

## [1.0.16](https://github.com/alexdlaird/amazon-orders/compare/1.0.15...1.0.16) - 2024-03-24

### Added

- `constants.BASE_URL` will look for the environment variable `AMAZON_BASE_URL` before defaulting
  to "https://www.amazon.com".
- Build and stability improvements.

## [1.0.15](https://github.com/alexdlaird/amazon-orders/compare/1.0.14...1.0.15) - 2024-03-05

### Added

- Build and style improvements.
- Documentation improvements.
- `pytest` to streamline running unit and integration tests.

### Removed

- `conf.VERSION`, moved all version information to `amazonorders/__init__.py`. Get package version
  with `from amazonorders import __version__` instead.

## [1.0.14](https://github.com/alexdlaird/amazon-orders/compare/1.0.13...1.0.14) - 2024-02-26

### Added

- Build improvements.

### Changed

- Renamed `make check-style` to `make check`.

## [1.0.13](https://github.com/alexdlaird/amazon-orders/compare/1.0.12...1.0.13) - 2024-02-20

### Added

- `login` command to CLI.
- If `--username` or `--password` are not given and no stored session, CLI will prompt.
- Build improvements.

### Fixed

- Issue where `Parsable` objects could not be pickled due to BeautifulSoup `Tag` objects.

## [1.0.12](https://github.com/alexdlaird/amazon-orders/compare/1.0.11...1.0.12) - 2024-02-11

### Added

- Relative dependency pinning in `pyproject.toml`.
- Style and stability improvements (check `flake8` with `make check-style`).

### Removed

- `requirements.txt` files to streamline in to `pyproject.toml`.

## [1.0.11](https://github.com/alexdlaird/amazon-orders/compare/1.0.10...1.0.11) - 2024-02-09

### Changed

- `version` command now includes Python version and doesn't printer banner, for easy parsing.

## [1.0.10](https://github.com/alexdlaird/amazon-orders/compare/1.0.9...1.0.10) - 2024-02-08

### Added

- Migrated to `pyproject.toml`.

## [1.0.9](https://github.com/alexdlaird/amazon-orders/compare/1.0.8...1.0.9) - 2024-02-07

### Added

- [AuthForm](https://amazon-orders.readthedocs.io/api.html#amazonorders.forms.AuthForm)'s now
  passes `captcha_img_url` to its `prompt()` fallback for Captcha, useful for
  overriding [IODefault](https://amazon-orders.readthedocs.io/api.html#amazonorders.session.IODefault).
- [MfaDeviceSelectForm](https://amazon-orders.readthedocs.io/api.html#amazonorders.forms.MfaDeviceSelectForm)
  now passes `mfa_device_select_choices` to `prompt()`, useful for
  overrides [IODefault](https://amazon-orders.readthedocs.io/api.html#amazonorders.session.IODefault).
- Documentation improvements.

## [1.0.8](https://github.com/alexdlaird/amazon-orders/compare/1.0.7...1.0.8) - 2024-01-30

### Added

- Stability improvements.

## [1.0.7](https://github.com/alexdlaird/amazon-orders/compare/1.0.6...1.0.7) - 2024-01-29

### Added

- [AuthForm](https://amazon-orders.readthedocs.io/api.html#amazonorders.forms.AuthForm) abstract class, and
  migrated all auth flow items to subclasses of this class.
- [Parsable.simple_parse()](https://amazon-orders.readthedocs.io/api.html#amazonorders.entities.parsable.Parsable.simple_parse),
  which can handle most basic fields when parsed with CSS selectors.
- Stability improvements.
- Test improvements.

### Changed

- Moved all constant variables (URLs, CSS selectors, etc.) to `constants.py`.
- Migrated entities to use CSS selector constants.
- `constants.SIGN_IN_URL` is now the landing page for login, the old value has been moved
  to `constants.SIGN_IN_REDIRECT_URL`.

## [1.0.6](https://github.com/alexdlaird/amazon-orders/compare/1.0.5...1.0.6) - 2024-01-25

### Added

- Support for when local session data is stale (Amazon prompts us to login again).
- Documentation improvements.

### Fixed

- Regression in the Captcha flow introduced in `1.0.5`.

## [1.0.5](https://github.com/alexdlaird/amazon-orders/compare/1.0.4...1.0.5) - 2024-01-25

### Added

- [Item.image_link](https://amazon-orders.readthedocs.io/api.html#amazonorders.entity.item.Item.image_link).
- [Item.quantity](https://amazon-orders.readthedocs.io/api.html#amazonorders.entity.item.Item.quantity).
- `version` command to CLI.
- Test improvements.

### Changed

- Migrated to using CSS selectors
  in [`AmazonSession`](https://amazon-orders.readthedocs.io/api.html#amazonorders.session.AmazonSession)
- Migrated to using CSS selectors
  in [`AmazonOrders`](https://amazon-orders.readthedocs.io/api.html#amazonorders.orders.AmazonOrders)

## [1.0.4](https://github.com/alexdlaird/amazon-orders/compare/1.0.3...1.0.4) - 2024-01-24

### Added

- A new OTP auth flow from Amazon that can occur after Captcha.
- Parameters `--max-auth-attempts` and `--output-dir` to CLI.
- `DEFAULT_OUTPUT_DIR`, which defaults to `os.getcwd()`, but allows users to change where output files are written.
- [`Troubleshooting`](https://amazon-orders.readthedocs.io/troubleshooting.html) section to the docs.
- Test improvements, including the ability to run dynamic tests using private order data from JSON files.

### Changed

- Improved string representations of entities,
  including [`Order`](https://amazon-orders.readthedocs.io/api.html#amazonorders.entity.order.Order), moved
  string representation of all fields back to `cli.py` out of the `__str__` method.
- Moved `DEFAULT_COOKIE_JAR_PATH` to `conf.py`.

## [1.0.3](https://github.com/alexdlaird/amazon-orders/compare/1.0.2...1.0.3) - 2024-01-18

### Added

- CLI improvements.
- Documentation improvements.

## [1.0.2](https://github.com/alexdlaird/amazon-orders/compare/1.0.1...1.0.2) - 2024-01-18

### Added

- `IODefault` for I/O operations, which can be extended to use something other than `print()` and `input()`.
- Documentation improvements.
- Test improvements.

### Removed

- `Orders.print_output` variable, `cli.py` now handles output.

## [1.0.1](https://github.com/alexdlaird/amazon-orders/compare/1.0.0...1.0.1) - 2024-01-17

### Added

- Auth flow now also checks session cookies in addition to parsing the page for signs of login.
- All fields to string representation
  of [`Order`](https://amazon-orders.readthedocs.io/api.html#amazonorders.entity.order.Order), so they are not
  output on the CLI.
- `logout` command to CLI.
- Documentation improvements.
- Test improvements.

### Fixed

- Improvements to CLI, including error message cleanup on auth exceptions.
- [`Order.order_details_link`](https://amazon-orders.readthedocs.io/api.html#amazonorders.entity.order.Order.order_details_link)
  is now properly populated even on the details page.
- `.gitattributes` to HTML files are now ignore by Linguist.

## [1.0.0](https://github.com/alexdlaird/amazon-orders/releases/tag/1.0.0) - 2024-01-16

- First stable release of `amazon-orders`.
