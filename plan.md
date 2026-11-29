# SpiceTable — implementation plan

## Scope and constraints

The attached project repository contained only an empty initial scaffold; no Django source, cart handler, or existing UI was present. Restore the project as a runnable Django demo and deliver the requested ordering workflow rather than pretending to patch unavailable code.

This iteration is a functional multi-business prototype. It demonstrates tenant-separated sample businesses, QR-linked table menus, guest orders visible to the owner and kitchen, live preparation estimates, waiter calls, occupied/empty table state, a final GST invoice requested after service, a per-business UPI payment QR, owner-confirmed payment, and guest feedback after payment. The managed database is disabled, so the project uses local SQLite demo data and unauthenticated demo write APIs. Seed UPI identifiers end in the reserved `.invalid` domain and cannot receive funds. A real UPI transfer can be initiated only after the business configures its own VPA; without a provider webhook, the customer can report payment and an owner must verify it manually. Do not present the prototype as production-ready SaaS: before launch it needs durable managed storage, authenticated tenant membership/authorization, owner onboarding/invitations, provider/webhook-based payment verification, and tax/accounting review for each business.

## Implementation approach

- Preserve the attached project's existing Django runtime contract and maintain the existing `manage.py`, Django project, and focused `ordering` app. Keep Django and the QR library pinned in `requirements.txt`.
- Use tenant-scoped Django models and JSON endpoints for businesses, tables, menu categories/items, orders, order lines, waiter calls, invoices, and feedback. Validate that submitted table/menu/order IDs belong to the requested business.
- Keep sample data in the ignored local SQLite database; seed it idempotently for two demo businesses so cross-business isolation and switching are visible without writing demo data to a shared production database.
- Keep public customer paths at `/menu/<business>/<table>/`; the owner, kitchen, menu, Tables, and settings screens stay in the existing app shell. Tables retains each scannable menu QR and adds live occupancy, order progress/estimated wait, and table-specific open waiter requests. The owner’s Waiter calls section identifies the originating table and offers an explicit “Waiter reached” action followed by “Mark work complete” after service at the requested table.
- The guest can add or adjust multiple dishes in one bag; Add to bag still scrolls to the cart, Continue browsing returns to the menu, and only a deliberate Place order submits the complete selection together. Checkout validates the cart server-side, calculates configurable sample GST and CGST/SGST, creates one order, and reveals Wi-Fi after placement. After the kitchen marks food served, the guest explicitly requests the final invoice; only then can they choose cash or UPI QR payment. The QR encodes the business-configured VPA, amount, currency, and order reference. A customer payment report alerts the owner; the owner verifies the transaction and marks it paid. The customer can then submit one feedback form. This is manual demo verification, not an automatic bank/payment-provider callback.
- Owner and guest screens poll tenant-scoped order state. The owner sees new payment reports and confirmed-payment state; a table becomes empty after payment is confirmed and no waiter call remains open. Guest order tracking refreshes kitchen status, payment state, and feedback availability, and restores the order in the same browser tab after a reload.
- Keep the current forest-green, warm-paper SpiceTable identity. No decorative stock imagery is needed for this operations-first dashboard.

## Project structure

- `manage.py`, `spicetable/`: Django entry point, settings, root URLs, and WSGI configuration.
- `ordering/models.py`: tenant/business, dining-table, menu, order/invoice/payment, waiter-call, and feedback records.
- `ordering/views.py` and `ordering/urls.py`: page routes, menu/payment QR endpoints, tenant-scoped JSON APIs, receipt math, and idempotent demo seeding.
- `templates/index.html`: shared app shell and customer-menu mount.
- `static/css/app.css`, `static/js/app.js`: responsive owner/kitchen operations UI and guest ordering, bill, payment-report, and feedback flows.
- `manus-routes.json`: route manifest synchronized with the page routes.
- `tests/`: focused tests for cart submission, tenant isolation, GST totals, order lifecycle, occupancy, payment confirmation, and service calls.
- `data/`: local demo SQLite file, excluded from Git.

## Design

Three styles considered: warm editorial café craft (0.07); neo-Tokyo kiosk utility (0.04); Swiss operations minimalism (0.06). **Chosen: warm editorial café craft**, balancing hospitality with fast, legible service operations.

- **Design movement:** Contemporary restaurant editorial with the discipline of a service console.
- **Core principles:** (1) Order and kitchen state is immediately scannable. (2) Hospitality feels calm, not clinical. (3) The same order has a consistent identity across guest, owner, and kitchen views. (4) Costs, GST, ETA, and payment state are explicit.
- **Color philosophy:** Warm paper and dark forest green create a grounded dining-room feel; terracotta marks urgency, and restrained saffron marks action and progress.
- **Layout paradigm:** A persistent compact navigation rail anchors a wide, uneven dashboard; dense queue information sits next to airy business context. The guest menu is mobile-first with a persistent cart entry point and a clearly reachable cart section.
- **Signature elements:** Ticket-shaped order cards; thin dotted hand-off lines between received/preparing/ready; small table-number chips with a circular QR seal.
- **Interaction philosophy:** One clear action per state. Adding a dish takes the guest to the cart section; the editable bag supports multiple dishes, Continue browsing returns to the menu, and one explicit Place order submits the selection. The owner sees each waiter call’s table, marks “Waiter reached,” then resolves it. Order placement returns live progress, and a final invoice appears only after service and an explicit bill request. Payment report, owner confirmation, and feedback are distinct visible states.
- **Animation:** Brief 140–220 ms transitions for panels and status chips; no looping or decorative motion. New orders receive one short entrance highlight; reduced-motion preferences are respected.
- **Typography system:** Fraunces/DM Sans where available, with Georgia/system-sans fallbacks. Strong compact headings, tabular numerals for money and timers, comfortably sized guest-menu descriptions.
- **Brand essence:** “A calmer front-of-house and kitchen for independent food businesses.” Personality: warm, exact, dependable.
- **Brand voice:** Direct, hospitable, operational. Examples: “Your table is ready to order.” “Kitchen pace, in real time.”
- **Wordmark & logo:** A distinctive SpiceTable wordmark beside a small outlined four-leaf spice mark; avoid default icon-font branding.
- **Signature brand color:** Forest green `#315846`.


## Owner editing and business naming
Keep current tenant-scoped Menu and Tables screens. Give each section distinct Edit and Add actions; provide inline edit flows for dish details and table capacity, retaining existing item availability and QR workflows. Expose the business name as “Name your Business” in settings and save through the existing tenant settings endpoint so the guest menu uses the same updated tenant name.

## Customer return-to-bill and owner reports
Resolve a table QR to the newest non-cancelled order for that tenant/table when the guest opens the menu without a saved browser-session order. On a re-scan after service, issue and show the existing itemized GST invoice and retain the cash/UPI choices. Keep payment verification behavior; collect customer name and phone only after payment is confirmed and link the order to a business-scoped customer profile.

Add business-scoped expense and staff records, with soft-removal dates for staff so historical salary reporting remains intact. Build a Reports owner route/API for weekly and monthly paid sales, previous-period comparison, top/least ordered items, monthly sales history, expenses including prorated salary costs, repeat customers, and customers inactive for 60 days. Keep all APIs tenant-scoped and preserve existing Django/vanilla-JS structure and responsive dashboard style.
