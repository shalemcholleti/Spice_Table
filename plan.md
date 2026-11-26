# SpiceTable — implementation plan

## Scope and constraints

The attached project repository contained only an empty initial scaffold; no Django source, cart handler, or existing UI was present. Restore the project as a runnable Django demo and deliver the requested ordering workflow rather than pretending to patch unavailable code.

This iteration is a functional multi-business prototype. It will demonstrate tenant-separated sample businesses, QR-linked table menus, orders visible to the owner and kitchen, live order-state/ETA updates, waiter calls, GST-style receipts, and cash/online payment selection. The project's managed database is currently disabled, so this build uses a local SQLite demo database and explicit sample data. No real payment is captured; an online payment choice is recorded as pending. Do not present the prototype as a production-ready commercial SaaS: before launch it needs durable managed storage, authenticated tenant membership/authorization, owner onboarding/invitations, payment-provider configuration, and tax/accounting review for each business.

## Implementation approach

- Preserve the attached project's existing Django runtime contract, and restore `manage.py`, a small Django project, and a focused `ordering` app. Pin Django and the QR library in `requirements.txt`.
- Use Django models and JSON endpoints for businesses, tables, categories, menu items, orders, order lines, and waiter calls. Enforce business scoping in every query and validate that submitted table/menu item IDs belong to the requested business.
- Keep sample data in the ignored local SQLite database; seed it idempotently for two demo businesses so cross-business isolation and switching are visible without writing demo data to a shared production database.
- Render real per-table QR SVGs that point to the corresponding customer menu URL. Public customer paths use `/menu/<business>/<table>/`; the owner, kitchen, menu, tables/QR, and settings screens live in the app shell.
- Customer checkout validates the cart server-side, calculates configurable sample GST and CGST/SGST, creates the order, returns the receipt and Wi-Fi password after placement, and records the chosen payment mode. Online payment is a pending demo state until a provider is integrated.
- Owner/kitchen views poll the scoped API and reflect kitchen status changes and remaining ETA. The customer order view refreshes status and countdown; a waiter call is persisted and shown on the owner panel.
- Keep the current forest-green, warm-paper SpiceTable identity. No decorative stock imagery is needed for this operations-first dashboard.

## Project structure

- `manage.py`, `spicetable/`: Django entry point, settings, root URLs, and WSGI configuration.
- `ordering/models.py`: tenant/business, dining-table, menu, order, and waiter-call records.
- `ordering/views.py` and `ordering/urls.py`: page routes, QR endpoint, tenant-scoped JSON APIs, receipt math, and idempotent demo seeding.
- `templates/index.html`: shared app shell and customer-menu mount.
- `static/css/app.css`, `static/js/app.js`: responsive operations UI and guest ordering/cart flows.
- `manus-routes.json`: route manifest synchronized with the page routes.
- `tests/`: focused tests for cart submission, tenant isolation, tax totals, order status, and service calls.
- `data/`: local demo SQLite file, excluded from Git.

## Design

Three styles considered: warm editorial café craft (0.07); neo-Tokyo kiosk utility (0.04); Swiss operations minimalism (0.06). **Chosen: warm editorial café craft**, balancing hospitality with fast, legible service operations.

- **Design movement:** Contemporary restaurant editorial with the discipline of a service console.
- **Core principles:** (1) Order and kitchen state is immediately scannable. (2) Hospitality feels calm, not clinical. (3) The same order has a consistent identity across guest, owner, and kitchen views. (4) Costs, GST, ETA, and payment state are explicit.
- **Color philosophy:** Warm paper and dark forest green create a grounded dining-room feel; terracotta marks urgency, and restrained saffron marks action and progress.
- **Layout paradigm:** A persistent compact navigation rail anchors a wide, uneven dashboard; dense queue information sits next to airy business context. The guest menu is mobile-first with a persistent cart entry point and a clearly reachable cart section.
- **Signature elements:** Ticket-shaped order cards; thin dotted hand-off lines between received/preparing/ready; small table-number chips with a circular QR seal.
- **Interaction philosophy:** One clear action per state. Adding a dish takes the guest to the cart section; order placement returns an unambiguous receipt and live progress. Kitchen status changes propagate to other views.
- **Animation:** Brief 140–220 ms transitions for panels and status chips; no looping or decorative motion. New orders receive one short entrance highlight; reduced-motion preferences are respected.
- **Typography system:** Fraunces/DM Sans where available, with Georgia/system-sans fallbacks. Strong compact headings, tabular numerals for money and timers, comfortably sized guest-menu descriptions.
- **Brand essence:** “A calmer front-of-house and kitchen for independent food businesses.” Personality: warm, exact, dependable.
- **Brand voice:** Direct, hospitable, operational. Examples: “Your table is ready to order.” “Kitchen pace, in real time.”
- **Wordmark & logo:** A distinctive SpiceTable wordmark beside a small outlined four-leaf spice mark; avoid default icon-font branding.
- **Signature brand color:** Forest green `#315846`.
