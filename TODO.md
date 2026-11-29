# TODO

## [COMPLETE] Customer menu, bag, cart, QR, and order placement
- “When the add to bag button is clicked it should navigate to cart section”
- “there should a qr on each table”
- “the user scan then the menu pops up”
- “user select items and place order”
- “the user select the food items and then should select place order.” Guests can add multiple dishes, continue browsing, adjust quantities, and submit the complete bag together with one deliberate “Place order”; nothing is sent to the kitchen earlier.
- Each business has table-specific menu links and QR codes; each menu and order is scoped to the selected business/table.
- Public business, menu, and state responses do not disclose the Wi-Fi password before ordering; a successful order response reveals it.

## [COMPLETE] Owner and kitchen order operations
- “the order should be dispalyed on owner's panel and kichten screen”
- “the user can see actual waiting of order preparation”
- Guest tracking shows a live preparation estimate refreshed from kitchen status; the displayed time is an estimate, not a guaranteed actual wait.

## [COMPLETE] Waiter calls and Wi-Fi access
- “the user can get wifi password after palcing an order”
- “also a option for calling waiter if anything required”
- “the screen should have waiter reached button in waiter calls section”
- “in waiter calls section it should from which table the coustmer called”
- Waiter calls are saved with the originating business and table and shown on the owner panel.
- The owner’s Waiter calls section displays the source table and an explicit “Waiter reached” action for open calls. After the waiter finishes the requested work at that table, provide a separate “Mark work complete” action; marking it complete closes the active call.

## [COMPLETE] Owner Tables occupancy and table-specific service requests
- In the Owner’s view, “change the Tables & QR codes to Tables where it should show which table is occuiped, empty”.
- “If occupied what is the waiting time of food”. Show the active order’s live remaining estimate while preparing and a clear ready/served/dining state after preparation.
- “If customer requestor waiter then it should which table raised it”. Show each open waiter request with its originating table on the Tables view and owner panel.

## [COMPLETE] Final GST invoice and table payment QR after dining
- “After serving the food and completion of eating the food the user need to recieve the invoice bill of the food including gst and also with qr for the payment”. After food is marked served, let the guest explicitly request the final invoice; show the itemized GST invoice with CGST/SGST and a UPI payment QR generated from that business’s configured VPA, amount, and order reference.
- Offer cash or UPI QR payment only after the final invoice is requested. The demo QR uses a reserved `.invalid` sample VPA unless the business configures its own; no payment provider is connected, so no actual transfer is verified automatically.

## [COMPLETE] Payment owner update and post-payment guest feedback
- “after payment completion the software need to sent update to owner about payment completion”. Let the guest report that they paid, surface that report to the owner, and let the owner verify receipt and mark cash/UPI payment complete; show the owner the updated paid state and an in-app alert. Do not claim bank/provider verification without a configured provider callback.
- “after payment done user need to get feedback form”. Show a one-time feedback form only after the owner marks payment paid, and persist the guest’s rating/comment against the order.

## [COMPLETE] Multi-business food SaaS foundation
- “I want saas product which i can sell for multiple business for food.”
- Each business keeps its own menu, tables, orders, calls, settings, GST, and Wi-Fi details separate in the demo.
- The current implementation is a prototype foundation; it is not production-ready SaaS.

## [OPEN] Production launch integrations
- Replace local demo persistence with a durable managed database and authenticated tenant membership/permissions.
- Connect a payment provider and signed webhook/callback for automatic payment verification before presenting payment as automatically confirmed.
- Configure real merchant UPI VPA, per-business tax/invoice details, and validate them for the relevant jurisdiction.
- Add production monitoring, backup/restore, operational support, and security hardening before selling the service.


## [COMPLETE] Owner editing and business naming
- In Menu and Tables, provide separate Edit and Add options: Edit changes existing features, while Add creates new dishes or tables.
- Let the owner edit existing menu dish name, description, category, price and dietary/featured flags; preserve availability pause/resume behavior.
- Let the owner edit table capacity without changing its table code or QR link.
- Add a clearly named “Name your Business” control in owner settings; saving it updates the name shown in the customer table menu.

## [COMPLETE] Table QR return-to-bill and customer records
- After a customer has ordered from a table QR, scanning the same QR again should recover that table's current order; when food has been marked served, the returning customer sees the itemized GST invoice and can select cash or UPI.
- After payment is confirmed, save the customer's name and phone number against a business-specific customer record and associate it with the paid order for future visit history.

## [COMPLETE] Owner reports, expenses, salaries, and customer insights
- Add a separate owner section with weekly and monthly reporting for most-ordered and least-ordered items, sales increase/decrease, and comparisons of monthly sales.
- Track monthly business expenditure and show expenditure totals in reports.
- Let the owner add and remove workers and record each worker's monthly salary; include active salary costs in expenditure reporting while retaining past report history after a worker is removed.
- Show customer records, identify repeat customers, and surface customers who have not returned for at least 60 days.

## [COMPLETE] Owner form reliability and expanded editing
- Keep Business Profile values and Reports expense/worker details intact while the owner is typing; automatic dashboard refresh must not replace an active form or open edit dialog.
- Menu item Edit must allow price and item availability changes, and saved availability must affect the guest menu.
- Table Edit must allow capacity and prebooked-state changes; provide a table removal action that preserves history and refuses removal while active orders or waiter requests remain.
