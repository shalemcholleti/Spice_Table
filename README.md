# SpiceTable

SpiceTable is a Django demo of QR-led restaurant ordering and service operations for multiple food businesses. It restores the attached project's empty scaffold and demonstrates the guest menu/cart, table QR, owner order panel, kitchen queue, live estimated wait, waiter calls, GST-style bill, and cash/online choice.

## Run the demo

Install the pinned packages with `python3 -m pip install -r requirements.txt`, then run `python3 manage.py migrate`, `python3 manage.py seed_demo`, and `python3 manage.py runserver 0.0.0.0:3000`. The application creates `data/spicetable.sqlite3` locally; that file is intentionally ignored by Git. `python3 manage.py test` runs the API behavior tests.

Open the owner console at `/`. The sample business switcher contains Juniper & Salt and Chilli & Chai. Open **Tables & QR** to preview a real QR and its customer link, or visit `/menu/juniper-salt/T01/` directly. Guest orders are persisted in the demo database and appear in the business-scoped owner and kitchen views.

## Prototype boundary

This is a functional preview, not a commercial-ready SaaS deployment. The owner console and demo write APIs are intentionally open for demonstration; do not store real customer or restaurant information in this build. SQLite is local demo storage, not a multi-instance production database. The online-payment option only records a pending choice and never charges a card or UPI account. Before selling this as a live service, add authenticated tenant membership and permissions, durable managed storage and migrations, operational monitoring/backups, a payment provider and webhooks, and jurisdiction-reviewed GST/invoice configuration. Verify actual restaurant GST rates and invoice requirements with the business's tax adviser.
