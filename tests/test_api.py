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

    def test_cross_business_item_cannot_be_ordered_for_another_business(self):
        item = self.other.menu_items.filter(is_available=True).first()
        previous_count = Order.objects.filter(business=self.business).count()
        response = self.post(f"/api/orders/{self.business.slug}/", {
            "table_code": "T01", "items": [{"item_id": item.id, "quantity": 1}],
        })
        self.assertEqual(response.status_code, 400)
        self.assertEqual(Order.objects.filter(business=self.business).count(), previous_count)

    def test_kitchen_status_and_payment_choice_are_recorded(self):
        item = self.business.menu_items.filter(is_available=True).first()
        created = self.post(f"/api/orders/{self.business.slug}/", {
            "table_code": "T02", "items": [{"item_id": item.id, "quantity": 1}],
        }).json()["order"]
        changed = self.client.patch(f"/api/orders/{self.business.slug}/{created['id']}/",
                                    data=json.dumps({"status": "preparing"}), content_type="application/json")
        self.assertEqual(changed.status_code, 200)
        self.assertEqual(changed.json()["order"]["status"], "preparing")
        payment = self.post(f"/api/orders/{self.business.slug}/{created['id']}/payment/", {"method": "online"})
        self.assertEqual(payment.status_code, 200)
        self.assertEqual(payment.json()["payment_status"], "pending")
        self.assertIn("no payment was charged", payment.json()["note"])
        self.assertEqual(Order.objects.get(id=created["id"]).payment_method, "online")

    def test_waiter_call_is_created_for_the_correct_business_table(self):
        response = self.post(f"/api/waiter-calls/{self.business.slug}/", {
            "table_code": "T04", "note": "Water, please",
        })
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["call"]["table_code"], "T04")
        self.assertEqual(response.json()["call"]["status"], "open")
        other_state = self.client.get(f"/api/state/{self.other.slug}/").json()
        self.assertNotIn("Water, please", [call["note"] for call in other_state["calls"]])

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
