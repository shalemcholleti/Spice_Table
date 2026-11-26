# TODO

## [COMPLETE] Customer menu, bag, cart, QR, and order placement
- “When the add to bag button is clicked it should navigate to cart section”
- “there should a qr on each table”
- “the user scan then the menu pops up”
- “user select items and place order”
- Each business has table-specific menu links and QR codes; each menu and order is scoped to the selected business/table.
- Public business, menu, and state responses do not disclose the Wi-Fi password before ordering; a successful order response reveals it.

## [COMPLETE] Owner and kitchen order operations
- “the order should be dispalyed on owner's panel and kichten screen”
- “the user can see actual waiting of order preparation”
- Guest tracking shows a live preparation estimate refreshed from kitchen status; the displayed time is an estimate, not a guaranteed actual wait.

## [COMPLETE] Waiter call, Wi-Fi access, receipt, and payment choice
- “the user can get wifi password after palcing order”
- “also a option for calling waiter if anything required”
- “the bill should generate including gst”
- “after generating like cash or online payment”
- Online payment is demo-only and remains pending; no payment is charged.

## [COMPLETE] Multi-business food SaaS foundation
- “I want saas product which i can sell for multiple business for food.”
- Each business keeps its own menu, tables, orders, calls, settings, GST, and Wi-Fi details separate in the demo.
- The current implementation is a prototype foundation; it is not production-ready SaaS.

## [OPEN] Production launch integrations
- Replace local demo persistence with a durable managed database and authenticated tenant membership/permissions.
- Connect an online payment provider before presenting online payment as live.
- Configure per-business tax/invoice details and validate them for the relevant jurisdiction.
- Add production monitoring, backup/restore, operational support, and security hardening before selling the service.
