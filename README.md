# SpiceTable

**SpiceTable is a prototype restaurant-service platform built around table QR codes.** Guests browse a restaurant menu, add several dishes to one order, and follow the kitchen’s preparation status. Restaurant staff manage orders, tables, menu availability, expenses, payroll, and customer-retention insights from an owner console.

> **Prototype only:** this repository is not production-ready SaaS. Owner APIs are unauthenticated, data is stored in local SQLite for the demo, and the sample UPI IDs ending in `.invalid` cannot receive money. Do not enter real customer, employee, payment, or business data.

## Screenshots

### Owner console

![SpiceTable owner dashboard showing live tickets, kitchen activity, service calls, and sales](docs/screenshots/owner-console.png)

### Guest table menu and order tracker

![Guest QR menu showing dishes, a bag/order summary, preparation tracking, and Wi-Fi details](docs/screenshots/guest-table-menu.png)

Screenshots use seeded demo data. The guest-menu image includes a seeded demonstration order so the live order tracker is visible.

## What it demonstrates

- **Table QR ordering:** each active table has its own QR/menu link; guests can add multiple dishes to a bag and place them together.
- **Kitchen and owner workflows:** tickets move through received, preparing, ready, and served; guests see an estimated wait and can call a waiter for help.
- **Invoice and payment:** after service the guest can request an itemized GST invoice, then choose cash or UPI. UPI reports require manual owner verification; there is no payment-provider callback.
- **Table operations:** occupancy, waiter requests, capacity, prebooking, QR links, and soft removal. Removal is blocked while a table has active orders or requests, preserving history.
- **Menu management:** edit dish information, price, category, dietary/featured flags, and availability; upload optional JPG, PNG, WebP, or GIF food photos; unavailable dishes are hidden from guest ordering.
- **Business profile:** business name, location, GST, UPI VPA, preparation estimate, and guest Wi-Fi configuration.
- **Reports:** weekly/monthly paid sales comparisons, best/least-sold items, six-month sales history, operating expenses, prorated staff salaries, repeat customers, and customers without a visit in at least 60 days.
- **Post-payment records:** confirmed paid orders can be linked to business-specific customer profiles; feedback is collected after payment.

## Run locally

Requirements: Python 3 and the packages in `requirements.txt`.

```bash
python3 -m pip install -r requirements.txt
python3 manage.py migrate
python3 manage.py seed_demo
python3 manage.py runserver 0.0.0.0:3000
```

Open `http://127.0.0.1:3000/` for the owner console. A seeded guest menu is available at `http://127.0.0.1:3000/menu/juniper-salt/T01/`. Seed data includes **Juniper & Salt** and **Chilli & Chai**. The local SQLite database is created under `data/` and is ignored by Git.

Run automated tests with:

```bash
python3 manage.py test tests -v 2
```

## Project layout

```text
ordering/             Django models, APIs, URL routes, and migrations
static/css/app.css    Responsive styles for owner and guest experiences
static/js/app.js     Owner console, guest menu, and interaction logic
templates/            Shared application shell and page template
tests/                API and lifecycle regression tests
docs/screenshots/     README screenshots captured from the demo preview
```

The application is a Django-served single-page interface: `static/js/app.js` renders the owner and guest views, while the Django APIs scope menu, table, order, customer, expense, and staff records to a business slug. A route manifest is served from `/manus-routes.json` for the hosting environment.

## Before production use

Before offering this as a live multi-tenant service, implement authenticated owner accounts and business membership/authorization; move the SQLite database and locally stored menu photos to durable managed storage and production-safe migrations; add monitoring, backups, and support procedures; integrate a payment provider with signed callbacks; and review GST/invoice configuration for the jurisdiction and business. Do not expose the current demo write APIs to untrusted users.
