from datetime import timedelta
from decimal import Decimal
from django.core.management.base import BaseCommand
from django.utils import timezone

from ordering.models import Business, DiningTable, MenuCategory, MenuItem, Order, OrderLine, WaiterCall


BUSINESSES = [
    {
        "name": "Juniper & Salt", "slug": "juniper-salt", "location": "Indiranagar · Bengaluru",
        "gstin": "29AABCU9603R1ZM", "gst_rate": Decimal("5.00"),
        "upi_vpa": "juniper-demo@spicetable.invalid",
        "wifi_password": "JuniperTable24", "prep_minutes": 18,
        "categories": [
            ("Small plates", [("Crispy lotus root", "Tossed with sesame, scallions & a bright chilli glaze.", "245", True, True),
                              ("Burrata toast", "Charred sourdough, basil oil & summer tomatoes.", "340", True, True),
                              ("Miso mushrooms", "Roasted mushrooms with a silky white-miso butter.", "280", True, False)]),
            ("From the kitchen", [("Lemon herb rice bowl", "Citrus rice, greens, toasted seeds & house yoghurt.", "390", True, True),
                                  ("Crispy tofu bowl", "Golden tofu, crunchy vegetables & ginger dressing.", "420", True, False),
                                  ("Truffle mushroom pasta", "Wild mushrooms, parmesan & a little truffle.", "540", True, False)]),
            ("Something to sip", [("Yuzu spritz", "Bright yuzu, soda & rosemary.", "190", True, True),
                                   ("Matcha tonic", "Ceremonial matcha over a crisp citrus tonic.", "210", True, False)]),
        ],
    },
    {
        "name": "Chilli & Chai", "slug": "chilli-chai", "location": "Jubilee Hills · Hyderabad",
        "gstin": "36AAECS3316L1ZJ", "gst_rate": Decimal("5.00"),
        "upi_vpa": "chilli-demo@spicetable.invalid",
        "wifi_password": "ChaiAndChill", "prep_minutes": 22,
        "categories": [
            ("Street snacks", [("Tandoori paneer skewers", "Smoky paneer, mint chutney & pickled onion.", "310", True, True),
                               ("Chilli cheese pakora", "Crisp, golden bites with a cooling coriander dip.", "220", True, False)]),
            ("House favourites", [("Butter chicken", "Slow-cooked tomato gravy, cream & warm spices.", "440", False, True),
                                  ("Veg dum biryani", "Aromatic basmati rice, seasonal vegetables & raita.", "360", True, True),
                                  ("Dal makhani", "Black lentils simmered overnight, finished with butter.", "330", True, False)]),
            ("Coolers & chai", [("Mango lassi", "Thick yoghurt, ripe mango & a hint of cardamom.", "160", True, True),
                                 ("Masala chai", "Slow-brewed Assam tea with ginger and spice.", "90", True, False)]),
        ],
    },
]


class Command(BaseCommand):
    help = "Create sample SpiceTable restaurants without replacing saved demo edits."

    def handle(self, *args, **options):
        for business_config in BUSINESSES:
            business_data = dict(business_config)
            categories_data = business_data.pop("categories")
            business, _ = Business.objects.get_or_create(slug=business_data["slug"], defaults=business_data)
            if not business.upi_vpa:
                business.upi_vpa = business_data["upi_vpa"]
                business.save(update_fields=["upi_vpa"])
            tables = []
            for index in range(1, 9):
                table, _ = DiningTable.objects.get_or_create(business=business, code=f"T{index:02d}")
                tables.append(table)
            for sort_order, (category_name, entries) in enumerate(categories_data):
                category, _ = MenuCategory.objects.get_or_create(
                    business=business, name=category_name, defaults={"sort_order": sort_order}
                )
                for name, description, price, vegetarian, featured in entries:
                    MenuItem.objects.get_or_create(
                        business=business, name=name,
                        defaults={"category": category, "description": description, "price": Decimal(price),
                                  "is_vegetarian": vegetarian, "featured": featured},
                    )
            if business.orders.exists():
                continue
            first_items = list(business.menu_items.all()[:5])
            if len(first_items) < 2:
                continue
            now = timezone.now()
            sample_orders = [
                ("received", 0, tables[2], [(first_items[0], 2), (first_items[1], 1)]),
                ("preparing", 7, tables[0], [(first_items[2], 1), (first_items[3], 2)]),
                ("ready", 16, tables[5], [(first_items[1], 1), (first_items[4], 1)]),
            ]
            for status, age, table, lines in sample_orders:
                subtotal = sum((item.price * quantity for item, quantity in lines), Decimal("0.00"))
                gst_total = (subtotal * business.gst_rate / Decimal("100")).quantize(Decimal("0.01"))
                cgst = (gst_total / Decimal("2")).quantize(Decimal("0.01"))
                order = Order.objects.create(
                    business=business, table=table, number=f"ST-DEMO-{business.id}-{age:02d}",
                    status=status, payment_method="not_selected", payment_status="unselected",
                    subtotal=subtotal, gst_rate=business.gst_rate, cgst=cgst, sgst=gst_total-cgst,
                    total=subtotal + gst_total, eta_minutes=max(0, business.prep_minutes-age),
                    estimated_ready_at=now + timedelta(minutes=max(0, business.prep_minutes-age)),
                    created_at=now-timedelta(minutes=age),
                )
                for item, quantity in lines:
                    OrderLine.objects.create(order=order, item=item, item_name=item.name,
                                             quantity=quantity, unit_price=item.price)
            if business.slug == "juniper-salt":
                WaiterCall.objects.get_or_create(business=business, table=tables[5], status="open",
                                                 defaults={"note": "Could we get a glass of water?"})
        self.stdout.write(self.style.SUCCESS("SpiceTable demo businesses are ready."))
