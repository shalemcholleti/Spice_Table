# SpiceTable

SpiceTable is a Django demo of QR-led restaurant ordering and service operations for multiple food businesses. It demonstrates a guest menu/cart, per-table menu QR, owner order panel, kitchen queue, live estimated wait, occupied/empty tables, table-specific waiter calls, a final GST invoice after service, UPI QR payment reporting, owner confirmation, and post-payment feedback.

## Run the demo

Install the pinned packages with `python3 -m pip install -r requirements.txt`, then run `python3 manage.py migrate`, `python3 manage.py seed_demo`, and `python3 manage.py runserver 0.0.0.0:3000`. The application creates `data/spicetable.sqlite3` locally; that file is intentionally ignored by Git. `python3 manage.py test` runs the API behavior tests.

Open the owner console at `/`. The sample business switcher contains Juniper & Salt and Chilli & Chai. Open **Tables** to see occupancy, food progress/ETA, waiter requests, and each table’s menu QR, or visit `/menu/juniper-salt/T01/` directly. The guest requests a final invoice after the order is served, then selects cash or UPI QR. UPI transfers are reported by the guest and must be verified by the owner before the order is marked paid; the feedback form appears after that confirmation.

## Prototype boundary

This is a functional preview, not a commercial-ready SaaS deployment. The owner console and demo write APIs are intentionally open for demonstration; do not store real customer or restaurant information in this build. SQLite is local demo storage, not a multi-instance production database. Seeded UPI IDs end in `.invalid` and cannot receive funds; a real business must configure its own merchant VPA in Business settings. This demo has no provider callback: customers can report payment and the owner must verify it manually before marking it paid. Before selling this as a live service, add authenticated tenant membership and permissions, durable managed storage and migrations, operational monitoring/backups, a payment provider and signed webhooks for automatic confirmation, and jurisdiction-reviewed GST/invoice configuration. Verify actual restaurant GST rates and invoice requirements with the business's tax adviser.
