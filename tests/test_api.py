import json
from django.core.management import call_command
from django.test import TestCase
from ordering.models import Business, Order


class OrderingApiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", verbosity=0)
        cls.business = Business.objects.get(slug="juniper-salt")
        cls.other = Business.objects.get(slug="chilli-chai")

    def post(self, path, data):
        return self.client.post(path, data=json.dumps(data), content_type="application/json")

    def test_order_receipt_includes_split_gst_and_wifi_after_order_placement(self):
        item = self.business.menu_items.filter(is_available=True).first()
        response = self.post(f"/api/orders/{self.business.slug}/", {
            "table_code": "T01", "items": [{"item_id": item.id, "quantity": 2}],
        })
        self.assertEqual(response.status_code, 201)
        body = response.json()
        order = body["order"]
        self.assertEqual(order["subtotal"], float(item.price * 2))
        self.assertEqual(round(order["cgst"] + order["sgst"], 2), round(order["subtotal"] * .05, 2))
        self.assertEqual(round(order["total"], 2), round(order["subtotal"] + order["cgst"] + order["sgst"], 2))
        self.assertEqual(body["wifi_password"], self.business.wifi_password)
        self.assertEqual(order["status"], "received")

    def test_multiple_menu_items_are_submitted_together_in_one_order(self):
        items = list(self.business.menu_items.filter(is_available=True).order_by("id")[:2])
        self.assertEqual(len(items), 2)
        response = self.post(f"/api/orders/{self.business.slug}/", {
            "table_code": "T01", "items": [{"item_id": item.id, "quantity": index + 1} for index, item in enumerate(items)],
        })
        self.assertEqual(response.status_code, 201)
        order = response.json()["order"]
        self.assertEqual(len(order["lines"]), 2)
        self.assertEqual({line["name"] for line in order["lines"]}, {item.name for item in items})
        expected_subtotal = sum(item.price * (index + 1) for index, item in enumerate(items))
        self.assertEqual(order["subtotal"], float(expected_subtotal))

    def test_cross_business_item_cannot_be_ordered_for_another_business(self):
        item = self.other.menu_items.filter(is_available=True).first()
        previous_count = Order.objects.filter(business=self.business).count()
        response = self.post(f"/api/orders/{self.business.slug}/", {
            "table_code": "T01", "items": [{"item_id": item.id, "quantity": 1}],
        })
        self.assertEqual(response.status_code, 400)
        self.assertEqual(Order.objects.filter(business=self.business).count(), previous_count)

    def test_kitchen_status_payment_verification_and_feedback_lifecycle(self):
        item = self.business.menu_items.filter(is_available=True).first()
        created = self.post(f"/api/orders/{self.business.slug}/", {
            "table_code": "T02", "items": [{"item_id": item.id, "quantity": 1}],
        }).json()["order"]
        invoice_before_service = self.post(f"/api/orders/{self.business.slug}/{created['id']}/invoice/", {})
        self.assertEqual(invoice_before_service.status_code, 409)
        payment_before_invoice = self.post(f"/api/orders/{self.business.slug}/{created['id']}/payment/", {"method": "online"})
        self.assertEqual(payment_before_invoice.status_code, 409)

        for status in ("preparing", "ready", "served"):
            changed = self.client.patch(f"/api/orders/{self.business.slug}/{created['id']}/",
                                        data=json.dumps({"status": status}), content_type="application/json")
            self.assertEqual(changed.status_code, 200)
            self.assertEqual(changed.json()["order"]["status"], status)

        invoice = self.post(f"/api/orders/{self.business.slug}/{created['id']}/invoice/", {})
        self.assertEqual(invoice.status_code, 200)
        self.assertTrue(invoice.json()["order"]["invoice_issued"])
        self.assertTrue(invoice.json()["order"]["invoice_number"].startswith("INV-ST-"))
        payment = self.post(f"/api/orders/{self.business.slug}/{created['id']}/payment/", {"method": "online"})
        self.assertEqual(payment.status_code, 200)
        self.assertEqual(payment.json()["payment_status"], "pending")
        self.assertIn("sample VPA cannot receive funds", payment.json()["note"])

        qr = self.client.get(f"/api/orders/{self.business.slug}/{created['id']}/payment-qr/")
        self.assertEqual(qr.status_code, 200)
        self.assertEqual(qr["Content-Type"], "image/svg+xml; charset=utf-8")
        report = self.post(f"/api/orders/{self.business.slug}/{created['id']}/payment/report/", {})
        self.assertEqual(report.status_code, 200)
        self.assertEqual(report.json()["payment_status"], "reported")
        pending_state = self.client.get(f"/api/state/{self.business.slug}/").json()
        table = next(row for row in pending_state["tables"] if row["code"] == "T02")
        self.assertEqual(table["occupancy"], "occupied")
        self.assertEqual(table["current_order"]["payment_status"], "reported")

        confirmed = self.post(f"/api/orders/{self.business.slug}/{created['id']}/payment/confirm/", {})
        self.assertEqual(confirmed.status_code, 200)
        self.assertEqual(confirmed.json()["payment_status"], "paid")
        feedback = self.post(f"/api/orders/{self.business.slug}/{created['id']}/feedback/", {
            "rating": 5, "comment": "Lovely meal and kind service.",
        })
        self.assertEqual(feedback.status_code, 201)
        self.assertTrue(feedback.json()["feedback_submitted"])
        duplicate_feedback = self.post(f"/api/orders/{self.business.slug}/{created['id']}/feedback/", {"rating": 4})
        self.assertEqual(duplicate_feedback.status_code, 409)
        final_state = self.client.get(f"/api/state/{self.business.slug}/").json()
        table = next(row for row in final_state["tables"] if row["code"] == "T02")
        self.assertEqual(table["occupancy"], "empty")

    def test_reported_payment_remains_in_owner_state_after_more_than_40_newer_orders(self):
        item = self.business.menu_items.filter(is_available=True).first()
        created = self.post(f"/api/orders/{self.business.slug}/", {
            "table_code": "T02", "items": [{"item_id": item.id, "quantity": 1}],
        }).json()["order"]
        for status in ("preparing", "ready", "served"):
            self.client.patch(f"/api/orders/{self.business.slug}/{created['id']}/",
                              data=json.dumps({"status": status}), content_type="application/json")
        self.post(f"/api/orders/{self.business.slug}/{created['id']}/invoice/", {})
        self.post(f"/api/orders/{self.business.slug}/{created['id']}/payment/", {"method": "online"})
        self.post(f"/api/orders/{self.business.slug}/{created['id']}/payment/report/", {})

        table = self.business.tables.get(code="T03")
        for index in range(45):
            Order.objects.create(business=self.business, table=table, number=f"ST-RECENT-{index:03d}")

        owner_state = self.client.get(f"/api/state/{self.business.slug}/").json()
        payment_order_ids = {order["id"] for order in owner_state["orders"]}
        self.assertIn(created["id"], payment_order_ids)

    def test_table_state_reports_wait_eta_and_originating_waiter_request(self):
        response = self.post(f"/api/waiter-calls/{self.business.slug}/", {
            "table_code": "T07", "note": "Extra napkins, please",
        })
        self.assertEqual(response.status_code, 201)
        tables = {table["code"]: table for table in self.client.get(f"/api/state/{self.business.slug}/").json()["tables"]}
        self.assertEqual(tables["T01"]["occupancy"], "occupied")
        self.assertEqual(tables["T01"]["current_order"]["status"], "preparing")
        self.assertGreater(tables["T01"]["current_order"]["remaining_minutes"], 0)
        self.assertEqual(tables["T05"]["occupancy"], "empty")
        self.assertEqual(tables["T07"]["occupancy"], "occupied")
        self.assertEqual(tables["T07"]["waiter_calls"][0]["note"], "Extra napkins, please")

    def test_online_payment_requires_business_upi_vpa_configuration(self):
        self.business.upi_vpa = ""
        self.business.save(update_fields=["upi_vpa"])
        item = self.business.menu_items.filter(is_available=True).first()
        order = self.post(f"/api/orders/{self.business.slug}/", {
            "table_code": "T08", "items": [{"item_id": item.id, "quantity": 1}],
        }).json()["order"]
        self.client.patch(f"/api/orders/{self.business.slug}/{order['id']}/",
                          data=json.dumps({"status": "served"}), content_type="application/json")
        self.post(f"/api/orders/{self.business.slug}/{order['id']}/invoice/", {})
        response = self.post(f"/api/orders/{self.business.slug}/{order['id']}/payment/", {"method": "online"})
        self.assertEqual(response.status_code, 409)
        invalid_vpa = self.client.patch(f"/api/settings/{self.business.slug}/",
                                        data=json.dumps({"upi_vpa": "not-a-vpa"}), content_type="application/json")
        self.assertEqual(invalid_vpa.status_code, 400)

    def test_waiter_call_is_created_for_the_correct_business_table(self):
        response = self.post(f"/api/waiter-calls/{self.business.slug}/", {
            "table_code": "T04", "note": "Water, please",
        })
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["call"]["table_code"], "T04")
        self.assertEqual(response.json()["call"]["status"], "open")
        other_state = self.client.get(f"/api/state/{self.other.slug}/").json()
        self.assertNotIn("Water, please", [call["note"] for call in other_state["calls"]])

    def test_waiter_call_can_be_marked_reached_then_work_complete(self):
        created = self.post(f"/api/waiter-calls/{self.business.slug}/", {
            "table_code": "T06", "note": "Water, please",
        }).json()["call"]
        reached = self.client.patch(f"/api/waiter-calls/{self.business.slug}/{created['id']}/",
                                    data=json.dumps({"status": "acknowledged"}), content_type="application/json")
        self.assertEqual(reached.status_code, 200)
        self.assertEqual(reached.json()["call"]["status"], "acknowledged")
        resolved = self.client.patch(f"/api/waiter-calls/{self.business.slug}/{created['id']}/",
                                     data=json.dumps({"status": "resolved"}), content_type="application/json")
        self.assertEqual(resolved.status_code, 200)
        self.assertEqual(resolved.json()["call"]["status"], "resolved")
        active_calls = self.client.get(f"/api/state/{self.business.slug}/").json()["calls"]
        self.assertNotIn(created["id"], [call["id"] for call in active_calls])

    def test_owner_can_edit_menu_item_and_table_and_business_name_is_guest_visible(self):
        item = self.business.menu_items.first()
        edited = self.client.patch(
            f"/api/menu/{self.business.slug}/items/{item.id}/",
            data=json.dumps({"name": "New dish name", "description": "Updated details", "category": "New plates", "price": 444, "is_vegetarian": False, "featured": True}),
            content_type="application/json",
        )
        self.assertEqual(edited.status_code, 200)
        self.assertEqual(edited.json()["item"]["name"], "New dish name")
        self.assertEqual(edited.json()["item"]["category"], "New plates")
        table = self.business.tables.first()
        table_response = self.client.patch(
            f"/api/tables/{self.business.slug}/{table.id}/",
            data=json.dumps({"capacity": 6}), content_type="application/json",
        )
        self.assertEqual(table_response.status_code, 200)
        self.assertEqual(table_response.json()["table"]["capacity"], 6)
        settings = self.client.patch(
            f"/api/settings/{self.business.slug}/",
            data=json.dumps({"name": "Updated restaurant name"}), content_type="application/json",
        )
        self.assertEqual(settings.status_code, 200)
        guest_menu = self.client.get(f"/api/menu/{self.business.slug}/")
        self.assertEqual(guest_menu.json()["business"]["name"], "Updated restaurant name")

    def test_table_edit_rejects_capacity_outside_supported_range(self):
        table = self.business.tables.first()
        response = self.client.patch(
            f"/api/tables/{self.business.slug}/{table.id}/",
            data=json.dumps({"capacity": 25}), content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)

    def test_business_menu_and_state_apis_do_not_expose_wifi_before_order(self):
        for path in ("/api/tenants/", f"/api/menu/{self.business.slug}/", f"/api/state/{self.business.slug}/"):
            response = self.client.get(path)
            self.assertEqual(response.status_code, 200)
            self.assertNotIn("wifi_password", json.dumps(response.json()))

    def test_blank_wifi_setting_preserves_stored_password(self):
        saved_password = self.business.wifi_password
        response = self.client.patch(f"/api/settings/{self.business.slug}/",
                                     data=json.dumps({"wifi_password": ""}), content_type="application/json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Business.objects.get(id=self.business.id).wifi_password, saved_password)

    def test_table_menu_route_and_qr_endpoint_are_scoped(self):
        menu = self.client.get(f"/api/menu/{self.business.slug}/")
        self.assertEqual(menu.status_code, 200)
        self.assertEqual(menu.json()["business"]["slug"], self.business.slug)
        qr_url = f"http://testserver/menu/{self.business.slug}/T01/"
        qr = self.client.get(f"/api/qr/{self.business.slug}/T01/", {"url": qr_url})
        self.assertEqual(qr.status_code, 200)
        self.assertEqual(qr["Content-Type"], "image/svg+xml; charset=utf-8")
