import json
import struct
import zlib
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase
from ordering.models import Business, Order


def _tiny_png():
    def chunk(kind, data):
        payload = kind + data
        return struct.pack(">I", len(data)) + payload + struct.pack(">I", zlib.crc32(payload) & 0xFFFFFFFF)

    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(b"\x00\xff\x40\x20\xff"))
            + chunk(b"IEND", b""))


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

    def test_recently_confirmed_paid_order_remains_in_owner_state_after_more_than_40_newer_orders(self):
        item = self.business.menu_items.filter(is_available=True).first()
        order = self.post(f"/api/orders/{self.business.slug}/", {
            "table_code": "T02", "items": [{"item_id": item.id, "quantity": 1}],
        }).json()["order"]
        self.client.patch(f"/api/orders/{self.business.slug}/{order['id']}/",
                          data=json.dumps({"status": "served"}), content_type="application/json")
        self.post(f"/api/orders/{self.business.slug}/{order['id']}/invoice/", {})
        self.post(f"/api/orders/{self.business.slug}/{order['id']}/payment/", {"method": "cash"})
        self.post(f"/api/orders/{self.business.slug}/{order['id']}/payment/confirm/", {})
        table = self.business.tables.get(code="T03")
        for index in range(45):
            Order.objects.create(business=self.business, table=table, number=f"ST-NEWER-{index:03d}")
        state = self.client.get(f"/api/state/{self.business.slug}/").json()
        paid = next(row for row in state["orders"] if row["id"] == order["id"])
        self.assertEqual(paid["payment_status"], "paid")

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

    def test_menu_edit_updates_price_and_availability_for_guest_menu(self):
        item = self.business.menu_items.filter(is_available=True).first()
        response = self.client.patch(f"/api/menu/{self.business.slug}/items/{item.id}/",
                                     data=json.dumps({"price": 455.50, "is_available": False}),
                                     content_type="application/json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["item"]["price"], 455.5)
        self.assertFalse(response.json()["item"]["is_available"])
        guest_items = [dish for category in self.client.get(f"/api/menu/{self.business.slug}/").json()["categories"] for dish in category["items"]]
        self.assertNotIn(item.id, [dish["id"] for dish in guest_items])

    def test_owner_can_upload_replace_and_remove_menu_item_photo(self):
        created = self.client.post(f"/api/menu/{self.business.slug}/items/", {
            "name": "Photo special", "description": "A seasonal dish", "category": "Small plates",
            "price": "321", "is_vegetarian": "true", "featured": "false",
            "image": SimpleUploadedFile("dish.png", _tiny_png(), content_type="image/png"),
        })
        self.assertEqual(created.status_code, 201)
        item_data = created.json()["item"]
        self.assertTrue(item_data["image_url"].startswith("/media/menu-items/juniper-salt/"))
        item = self.business.menu_items.get(id=item_data["id"])
        first_name = item.image.name
        self.addCleanup(item.image.storage.delete, first_name)
        self.assertTrue(item.image.storage.exists(first_name))
        guest_menu = self.client.get(f"/api/menu/{self.business.slug}/").json()
        guest_items = [dish for category in guest_menu["categories"] for dish in category["items"]]
        self.assertEqual(next(dish for dish in guest_items if dish["id"] == item.id)["image_url"], item_data["image_url"])

        replaced = self.client.post(f"/api/menu/{self.business.slug}/items/{item.id}/", {
            "image": SimpleUploadedFile("replacement.png", _tiny_png(), content_type="image/png"),
        })
        self.assertEqual(replaced.status_code, 200)
        item.refresh_from_db()
        second_name = item.image.name
        self.addCleanup(item.image.storage.delete, second_name)
        self.assertNotEqual(first_name, second_name)
        self.assertFalse(item.image.storage.exists(first_name))
        self.assertTrue(item.image.storage.exists(second_name))

        removed = self.client.patch(
            f"/api/menu/{self.business.slug}/items/{item.id}/",
            data=json.dumps({"remove_image": True}), content_type="application/json",
        )
        self.assertEqual(removed.status_code, 200)
        self.assertEqual(removed.json()["item"]["image_url"], "")
        self.assertFalse(item.image.storage.exists(second_name))

    def test_menu_item_photo_rejects_unsupported_file_types(self):
        response = self.client.post(f"/api/menu/{self.business.slug}/items/", {
            "name": "Unsupported photo", "price": "100",
            "image": SimpleUploadedFile("dish.svg", b"<svg></svg>", content_type="image/svg+xml"),
        })
        self.assertEqual(response.status_code, 400)
        self.assertIn("JPG, PNG, WebP, or GIF", response.json()["error"])

    def test_table_can_be_prebooked_and_removed_without_deleting_history(self):
        table = self.business.tables.get(code="T08")
        updated = self.client.patch(f"/api/tables/{self.business.slug}/{table.id}/",
                                    data=json.dumps({"capacity": 4, "is_prebooked": True}),
                                    content_type="application/json")
        self.assertEqual(updated.status_code, 200)
        self.assertTrue(updated.json()["table"]["is_prebooked"])
        removed = self.client.delete(f"/api/tables/{self.business.slug}/{table.id}/")
        self.assertEqual(removed.status_code, 200)
        self.assertFalse(self.business.tables.filter(id=table.id, is_active=True).exists())
        self.assertTrue(self.business.tables.filter(id=table.id, is_active=False).exists())

    def test_table_with_active_order_cannot_be_removed(self):
        table = self.business.tables.get(code="T01")
        response = self.client.delete(f"/api/tables/{self.business.slug}/{table.id}/")
        self.assertEqual(response.status_code, 409)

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

    def test_table_qr_recovers_the_current_order_and_keeps_the_lookup_tenant_scoped(self):
        item = self.business.menu_items.filter(is_available=True).first()
        order = self.post(f"/api/orders/{self.business.slug}/", {
            "table_code": "T08", "items": [{"item_id": item.id, "quantity": 1}],
        }).json()["order"]
        recovered = self.client.get(f"/api/orders/{self.business.slug}/table/T08/current/")
        self.assertEqual(recovered.status_code, 200)
        self.assertEqual(recovered.json()["order"]["id"], order["id"])
        self.assertNotIn("phone", json.dumps(recovered.json()))
        self.assertIsNone(self.client.get(f"/api/orders/{self.other.slug}/table/T08/current/").json()["order"])

    def test_customer_details_can_only_be_saved_after_payment_and_link_to_order(self):
        item = self.business.menu_items.filter(is_available=True).first()
        order = self.post(f"/api/orders/{self.business.slug}/", {
            "table_code": "T08", "items": [{"item_id": item.id, "quantity": 1}],
        }).json()["order"]
        path = f"/api/orders/{self.business.slug}/{order['id']}"
        before_paid = self.post(f"{path}/customer/", {"name": "Riya", "phone": "+91 98765 43210"})
        self.assertEqual(before_paid.status_code, 409)
        self.client.patch(f"{path}/", data=json.dumps({"status": "served"}), content_type="application/json")
        self.post(f"{path}/invoice/", {})
        self.post(f"{path}/payment/", {"method": "cash"})
        self.post(f"{path}/payment/confirm/", {})
        saved = self.post(f"{path}/customer/", {
            "name": "Riya", "phone": "+91 98765 43210", "email": "riya@example.com",
        })
        self.assertEqual(saved.status_code, 201)
        self.assertTrue(saved.json()["customer_saved"])
        customer = self.business.customers.get(phone="+919876543210")
        self.assertEqual(customer.name, "Riya")
        self.assertEqual(customer.orders.count(), 1)
        self.assertEqual(self.post(f"{path}/customer/", {"name": "Riya", "phone": "invalid"}).status_code, 400)

    def test_reports_include_paid_item_totals_expenses_salary_and_retention(self):
        from datetime import timedelta
        from decimal import Decimal
        from django.utils import timezone
        from ordering.models import Customer, OrderLine, OperatingExpense, StaffMember

        table = self.business.tables.get(code="T08")
        items = list(self.business.menu_items.filter(is_available=True).order_by("id")[:2])
        now = timezone.now()
        repeat = Customer.objects.create(business=self.business, name="Repeat Guest", phone="5551112222",
                                         last_visit_at=now - timedelta(days=8))
        for index, quantity in enumerate((2, 1)):
            order = Order.objects.create(
                business=self.business, table=table, customer=repeat, number=f"ST-REPORT-{index}",
                status="served", payment_method="cash", payment_status="paid", total=Decimal("110.00"),
                payment_completed_at=now, invoice_issued_at=now,
            )
            OrderLine.objects.create(order=order, item=items[0], item_name=items[0].name,
                                     quantity=quantity, unit_price=items[0].price)
            if index == 0:
                OrderLine.objects.create(order=order, item=items[1], item_name=items[1].name,
                                         quantity=1, unit_price=items[1].price)
        lapsed = Customer.objects.create(business=self.business, name="Lapsed Guest", phone="5559998888",
                                         last_visit_at=now - timedelta(days=61))
        old = Order.objects.create(
            business=self.business, table=table, customer=lapsed, number="ST-REPORT-OLD", status="served",
            payment_method="cash", payment_status="paid", total=Decimal("20.00"),
            payment_completed_at=now - timedelta(days=90), invoice_issued_at=now - timedelta(days=90),
        )
        OrderLine.objects.create(order=old, item=items[1], item_name=items[1].name, quantity=1, unit_price=items[1].price)
        OperatingExpense.objects.create(business=self.business, description="Produce", category="Supplies",
                                        amount=Decimal("500.00"), incurred_on=timezone.localdate())
        StaffMember.objects.create(business=self.business, name="Asha", monthly_salary=Decimal("31000.00"),
                                   started_on=timezone.localdate().replace(day=1))
        report = self.client.get(f"/api/reports/{self.business.slug}/?period=month").json()
        self.assertEqual(report["sales"], 220.0)
        self.assertEqual(report["most_ordered"], {"name": items[0].name, "quantity": 3})
        self.assertEqual(report["least_ordered"]["name"], items[1].name)
        self.assertEqual(report["operating_expenses"], 500.0)
        self.assertGreater(report["salary_expenses"], 0)
        self.assertEqual(report["repeat_customer_count"], 1)
        self.assertEqual(report["lapsed_customer_count"], 1)
        self.assertEqual(report["lapsed_customers"][0]["days_since_visit"], 61)
        self.assertEqual(self.client.get(f"/api/reports/{self.other.slug}/?period=month").json()["sales"], 0)

    def test_historical_month_report_retains_removed_worker_salary_and_expenses(self):
        from datetime import datetime, time, timedelta
        from decimal import Decimal
        from django.utils import timezone
        from ordering.models import OperatingExpense, StaffMember

        today = timezone.localdate()
        month_end = today.replace(day=1) - timedelta(days=1)
        month_start = month_end.replace(day=1)
        paid_at = timezone.make_aware(datetime.combine(month_end, time(12, 0)))
        Order.objects.create(business=self.business, table=self.business.tables.get(code="T08"),
                             number="ST-HISTORIC-1", status="served", payment_method="cash",
                             payment_status="paid", total=Decimal("123.00"), payment_completed_at=paid_at,
                             invoice_issued_at=paid_at)
        OperatingExpense.objects.create(business=self.business, description="Utilities", category="Bills",
                                        amount=Decimal("200.00"), incurred_on=month_start)
        worker = StaffMember.objects.create(business=self.business, name="Former worker",
                                            monthly_salary=Decimal("31000.00"), started_on=month_start, ended_on=today)
        month = month_start.strftime("%Y-%m")
        report = self.client.get(f"/api/reports/{self.business.slug}/?period=month&month={month}").json()
        self.assertEqual(report["month"], month)
        self.assertEqual(report["sales"], 123.0)
        self.assertEqual(report["operating_expenses"], 200.0)
        self.assertEqual(report["salary_expenses"], 31000.0)
        self.assertFalse(self.business.staff.filter(id=worker.id, ended_on__isnull=True).exists())

    def test_worker_removal_is_soft_and_tenant_scoped(self):
        staff = self.post(f"/api/staff/{self.business.slug}/", {
            "name": "Worker", "monthly_salary": 25000,
        }).json()["staff"]
        self.assertEqual(self.client.delete(f"/api/staff/{self.other.slug}/{staff['id']}/").status_code, 404)
        removed = self.client.delete(f"/api/staff/{self.business.slug}/{staff['id']}/")
        self.assertEqual(removed.status_code, 200)
        self.assertTrue(removed.json()["historical_salary_preserved"])
        self.assertIsNotNone(self.business.staff.get(id=staff["id"]).ended_on)
