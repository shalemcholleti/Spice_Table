import json
import uuid
from datetime import timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from io import BytesIO
from urllib.parse import urlparse

import qrcode
from qrcode.image.svg import SvgPathImage
from django.db import transaction
from django.db.models import Sum
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import render
from django.utils import timezone
from django.utils.text import slugify
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from .models import Business, DiningTable, MenuCategory, MenuItem, Order, OrderLine, WaiterCall

CENT = Decimal("0.01")


def home(request, tenant_slug=None, table_code=None):
    return render(request, "index.html", {"tenant_slug": tenant_slug or "", "table_code": table_code or ""})


def route_manifest(request):
    return JsonResponse({"routes": [
        {"path": "/", "title": "SpiceTable owner and kitchen console"},
        {"path": "/menu/:tenant_slug/:table_code/", "title": "Table menu"},
        {"path": "/manus-routes.json", "title": "Route manifest"},
    ]})


def _json(data, status=200):
    return JsonResponse(data, status=status, json_dumps_params={"ensure_ascii": False})


def _body(request):
    try:
        return json.loads(request.body.decode("utf-8") or "{}")
    except (json.JSONDecodeError, UnicodeDecodeError):
        return None


def _business(slug):
    try:
        return Business.objects.get(slug=slug)
    except Business.DoesNotExist as exc:
        raise Http404("Business not found") from exc


def _money(value):
    return Decimal(value).quantize(CENT, rounding=ROUND_HALF_UP)


def _business_data(business):
    return {
        "id": business.id,
        "name": business.name,
        "slug": business.slug,
    "location": business.location,
    "gstin": business.gstin,
    "gst_rate": float(business.gst_rate),
    "wifi_configured": bool(business.wifi_password),
    "prep_minutes": business.prep_minutes,
        "tables": [
            {"id": table.id, "code": table.code, "capacity": table.capacity, "is_active": table.is_active,
                 "menu_path": f"/menu/{business.slug}/{table.code}/"}
            for table in business.tables.filter(is_active=True)
        ],
    }


def _item_data(item):
    return {
        "id": item.id,
        "name": item.name,
        "description": item.description,
        "price": float(item.price),
        "is_vegetarian": item.is_vegetarian,
        "is_available": item.is_available,
        "featured": item.featured,
        "category_id": item.category_id,
        "category": item.category.name if item.category_id else "Other",
    }


def _remaining_minutes(order):
    if order.status in {"ready", "served", "cancelled"} or not order.estimated_ready_at:
        return 0
    seconds = (order.estimated_ready_at - timezone.now()).total_seconds()
    return max(0, int((seconds + 59) // 60))


def _order_data(order):
    return {
        "id": order.id,
        "number": order.number,
        "table_code": order.table.code,
        "status": order.status,
        "payment_method": order.payment_method,
        "payment_status": order.payment_status,
        "subtotal": float(order.subtotal),
        "gst_rate": float(order.gst_rate),
        "cgst": float(order.cgst),
        "sgst": float(order.sgst),
        "total": float(order.total),
        "eta_minutes": order.eta_minutes,
        "remaining_minutes": _remaining_minutes(order),
        "created_at": order.created_at.isoformat(),
        "estimated_ready_at": order.estimated_ready_at.isoformat() if order.estimated_ready_at else None,
        "notes": order.notes,
        "lines": [
            {"name": line.item_name, "quantity": line.quantity, "unit_price": float(line.unit_price),
             "line_total": float(line.line_total)}
            for line in order.lines.all()
        ],
    }


def _call_data(call):
    return {
        "id": call.id,
        "table_code": call.table.code,
        "order_number": call.order.number if call.order_id else None,
        "note": call.note,
        "status": call.status,
        "created_at": call.created_at.isoformat(),
    }


def _require_table(business, code):
    try:
        return DiningTable.objects.get(business=business, code=code, is_active=True)
    except DiningTable.DoesNotExist as exc:
        raise ValueError("That table does not belong to this business or is inactive.") from exc


@csrf_exempt
@require_http_methods(["GET", "POST"])
def tenants_api(request):
    if request.method == "GET":
        return _json({"businesses": [_business_data(b) for b in Business.objects.prefetch_related("tables").all()]})
    data = _body(request)
    if not isinstance(data, dict) or not str(data.get("name", "")).strip():
        return _json({"error": "Enter a business name."}, 400)
    name = str(data["name"]).strip()[:120]
    base = slugify(name)[:70] or "restaurant"
    slug, suffix = base, 2
    while Business.objects.filter(slug=slug).exists():
        slug = f"{base}-{suffix}"
        suffix += 1
    try:
        rate = Decimal(str(data.get("gst_rate", 5)))
        prep = int(data.get("prep_minutes", 18))
        if not Decimal("0") <= rate <= Decimal("30") or not 5 <= prep <= 120:
            raise ValueError
    except (ValueError, InvalidOperation, TypeError):
        return _json({"error": "Use a GST rate from 0–30% and preparation time from 5–120 minutes."}, 400)
    business = Business.objects.create(
        name=name, slug=slug, location=str(data.get("location", ""))[:120],
        gstin=str(data.get("gstin", ""))[:20], gst_rate=rate,
        wifi_password=str(data.get("wifi_password", ""))[:120], prep_minutes=prep,
    )
    DiningTable.objects.bulk_create([DiningTable(business=business, code=f"T{i:02d}") for i in range(1, 9)])
    return _json({"business": _business_data(business)}, 201)


@csrf_exempt
@require_http_methods(["GET"])
def state_api(request, tenant_slug):
    business = _business(tenant_slug)
    orders = list(business.orders.select_related("table").prefetch_related("lines").all()[:40])
    calls = business.waiter_calls.select_related("table", "order").filter(status__in=["open", "acknowledged"])[:30]
    today = timezone.localdate()
    sales = business.orders.filter(created_at__date=today).exclude(status="cancelled").aggregate(total=Sum("total"))["total"] or Decimal("0.00")
    menu = MenuItem.objects.filter(business=business).select_related("category")
    return _json({
        "business": _business_data(business),
        "orders": [_order_data(order) for order in orders],
        "calls": [_call_data(call) for call in calls],
        "menu": [_item_data(item) for item in menu],
        "summary": {
            "active_orders": business.orders.filter(status__in=["received", "preparing", "ready"]).count(),
            "today_sales": float(sales),
            "open_calls": business.waiter_calls.filter(status__in=["open", "acknowledged"]).count(),
            "average_wait": business.prep_minutes,
        },
    })


@csrf_exempt
@require_http_methods(["GET"])
def menu_api(request, tenant_slug):
    business = _business(tenant_slug)
    categories = []
    for category in business.categories.all():
        items = category.items.filter(is_available=True)
        if items.exists():
            categories.append({"id": category.id, "name": category.name, "items": [_item_data(item) for item in items]})
    uncategorized = business.menu_items.filter(category__isnull=True, is_available=True)
    if uncategorized.exists():
        categories.append({"id": None, "name": "More", "items": [_item_data(item) for item in uncategorized]})
    return _json({"business": _business_data(business), "categories": categories})


@csrf_exempt
@require_http_methods(["POST"])
def menu_item_api(request, tenant_slug):
    business = _business(tenant_slug)
    data = _body(request)
    if not isinstance(data, dict) or not str(data.get("name", "")).strip():
        return _json({"error": "Enter a dish name."}, 400)
    try:
        price = _money(data.get("price", 0))
        if price <= 0 or price > Decimal("999999"):
            raise ValueError
    except (ValueError, InvalidOperation, TypeError):
        return _json({"error": "Enter a valid price greater than ₹0."}, 400)
    category_name = str(data.get("category", "")).strip()[:80]
    category = None
    if category_name:
        category, _ = MenuCategory.objects.get_or_create(business=business, name=category_name)
    item = MenuItem.objects.create(
        business=business, category=category, name=str(data["name"]).strip()[:120],
        description=str(data.get("description", ""))[:280], price=price,
        is_vegetarian=bool(data.get("is_vegetarian", True)), featured=bool(data.get("featured", False)),
    )
    return _json({"item": _item_data(item)}, 201)


@csrf_exempt
@require_http_methods(["PATCH"])
def menu_item_detail_api(request, tenant_slug, item_id):
    business = _business(tenant_slug)
    try:
        item = business.menu_items.select_related("category").get(id=item_id)
    except MenuItem.DoesNotExist:
        return _json({"error": "Menu item not found."}, 404)
    data = _body(request)
    if not isinstance(data, dict):
        return _json({"error": "Invalid update."}, 400)
    if "is_available" in data:
        item.is_available = bool(data["is_available"])
    if "price" in data:
        try:
            item.price = _money(data["price"])
            if item.price <= 0 or item.price > Decimal("999999"):
                raise ValueError
        except (ValueError, InvalidOperation, TypeError):
            return _json({"error": "Enter a valid price greater than ₹0."}, 400)
    item.save()
    return _json({"item": _item_data(item)})


@csrf_exempt
@require_http_methods(["POST"])
def tables_api(request, tenant_slug):
    business = _business(tenant_slug)
    data = _body(request) or {}
    used = set(business.tables.values_list("code", flat=True))
    index = 1
    while f"T{index:02d}" in used:
        index += 1
    try:
        capacity = int(data.get("capacity", 2))
        if not 1 <= capacity <= 24:
            raise ValueError
    except (ValueError, TypeError):
        return _json({"error": "Table capacity must be between 1 and 24."}, 400)
    table = DiningTable.objects.create(business=business, code=f"T{index:02d}", capacity=capacity)
    return _json({"table": {"id": table.id, "code": table.code, "capacity": table.capacity,
                    "menu_path": f"/menu/{business.slug}/{table.code}/"}}, 201)


@csrf_exempt
@require_http_methods(["GET"])
def qr_api(request, tenant_slug, table_code):
    business = _business(tenant_slug)
    try:
        table = _require_table(business, table_code)
    except ValueError as exc:
        return _json({"error": str(exc)}, 404)
    menu_path = f"/menu/{business.slug}/{table.code}/"
    requested_url = request.GET.get("url", "")
    parsed = urlparse(requested_url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc or parsed.path != menu_path or parsed.query or parsed.fragment:
        return _json({"error": "Pass the current site's menu link for this table."}, 400)
    code = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=8, border=2)
    code.add_data(requested_url)
    code.make(fit=True)
    image = code.make_image(image_factory=SvgPathImage, fill_color="#315846", back_color="#fffdf8")
    output = BytesIO()
    image.save(output)
    response = HttpResponse(output.getvalue(), content_type="image/svg+xml; charset=utf-8")
    response["Cache-Control"] = "no-store"
    return response


@csrf_exempt
@require_http_methods(["POST"])
def orders_api(request, tenant_slug):
    business = _business(tenant_slug)
    data = _body(request)
    if not isinstance(data, dict) or not isinstance(data.get("items"), list) or not data["items"]:
        return _json({"error": "Add at least one item before placing your order."}, 400)
    try:
        table = _require_table(business, str(data.get("table_code", "")))
    except ValueError as exc:
        return _json({"error": str(exc)}, 400)
    requested = {}
    try:
        for row in data["items"]:
            item_id, quantity = int(row["item_id"]), int(row["quantity"])
            if not 1 <= quantity <= 20:
                raise ValueError
            requested[item_id] = requested.get(item_id, 0) + quantity
            if requested[item_id] > 20:
                raise ValueError
    except (KeyError, ValueError, TypeError):
        return _json({"error": "Each item quantity must be between 1 and 20."}, 400)
    items = list(business.menu_items.filter(id__in=requested, is_available=True))
    if len(items) != len(requested):
        return _json({"error": "One or more selected dishes are no longer available for this business."}, 400)
    subtotal = sum((_money(item.price) * requested[item.id] for item in items), Decimal("0.00"))
    gst_rate = business.gst_rate
    gst_total = _money(subtotal * gst_rate / Decimal("100"))
    cgst = _money(gst_total / Decimal("2"))
    sgst = gst_total - cgst
    total = subtotal + cgst + sgst
    now = timezone.now()
    queued = business.orders.filter(status__in=["received", "preparing"]).count()
    eta = min(60, max(8, business.prep_minutes + max(0, queued) * 3))
    with transaction.atomic():
        order = Order.objects.create(
            business=business, table=table,
            number=f"ST-{uuid.uuid4().hex[:6].upper()}",
            subtotal=subtotal, gst_rate=gst_rate, cgst=cgst, sgst=sgst, total=total,
            eta_minutes=eta, estimated_ready_at=now + timedelta(minutes=eta),
            notes=str(data.get("notes", ""))[:280],
        )
        OrderLine.objects.bulk_create([
            OrderLine(order=order, item=item, item_name=item.name, quantity=requested[item.id], unit_price=item.price)
            for item in items
        ])
    order = Order.objects.select_related("table").prefetch_related("lines").get(id=order.id)
    return _json({"order": _order_data(order), "wifi_password": business.wifi_password,
                  "business": {"name": business.name, "gstin": business.gstin}}, 201)


@csrf_exempt
@require_http_methods(["GET", "PATCH"])
def order_detail_api(request, tenant_slug, order_id):
    business = _business(tenant_slug)
    try:
        order = business.orders.select_related("table").prefetch_related("lines").get(id=order_id)
    except Order.DoesNotExist:
        return _json({"error": "Order not found."}, 404)
    if request.method == "GET":
        return _json({"order": _order_data(order)})
    data = _body(request)
    status = data.get("status") if isinstance(data, dict) else None
    allowed = {"received", "preparing", "ready", "served", "cancelled"}
    if status not in allowed:
        return _json({"error": "Choose a valid kitchen status."}, 400)
    order.status = status
    now = timezone.now()
    if status == "preparing":
        order.estimated_ready_at = now + timedelta(minutes=max(3, business.prep_minutes // 2))
    elif status in {"ready", "served", "cancelled"}:
        order.estimated_ready_at = now
    order.save()
    order = Order.objects.select_related("table").prefetch_related("lines").get(id=order.id)
    return _json({"order": _order_data(order)})


@csrf_exempt
@require_http_methods(["POST"])
def order_payment_api(request, tenant_slug, order_id):
    business = _business(tenant_slug)
    try:
        order = business.orders.get(id=order_id)
    except Order.DoesNotExist:
        return _json({"error": "Order not found."}, 404)
    data = _body(request)
    method = data.get("method") if isinstance(data, dict) else None
    if method not in {"cash", "online"}:
        return _json({"error": "Choose cash or online payment."}, 400)
    order.payment_method = method
    order.payment_status = "due" if method == "cash" else "pending"
    order.save(update_fields=["payment_method", "payment_status", "updated_at"])
    note = "Pay the cashier when your bill is settled." if method == "cash" else "Online gateway not connected in this demo; no payment was charged."
    return _json({"payment_method": order.payment_method, "payment_status": order.payment_status, "note": note})


@csrf_exempt
@require_http_methods(["POST"])
def waiter_calls_api(request, tenant_slug):
    business = _business(tenant_slug)
    data = _body(request)
    if not isinstance(data, dict):
        return _json({"error": "Invalid service request."}, 400)
    try:
        table = _require_table(business, str(data.get("table_code", "")))
    except ValueError as exc:
        return _json({"error": str(exc)}, 400)
    order = None
    if data.get("order_id"):
        try:
            order = business.orders.get(id=int(data["order_id"]), table=table)
        except (Order.DoesNotExist, ValueError, TypeError):
            return _json({"error": "That order does not match this table."}, 400)
    call = WaiterCall.objects.create(business=business, table=table, order=order,
                                     note=str(data.get("note", ""))[:160])
    return _json({"call": _call_data(call), "message": "The team has been notified."}, 201)


@csrf_exempt
@require_http_methods(["PATCH"])
def waiter_call_detail_api(request, tenant_slug, call_id):
    business = _business(tenant_slug)
    try:
        call = business.waiter_calls.select_related("table", "order").get(id=call_id)
    except WaiterCall.DoesNotExist:
        return _json({"error": "Service request not found."}, 404)
    data = _body(request)
    status = data.get("status") if isinstance(data, dict) else None
    if status not in {"acknowledged", "resolved"}:
        return _json({"error": "Choose an available service-call status."}, 400)
    call.status = status
    call.save(update_fields=["status", "updated_at"])
    return _json({"call": _call_data(call)})


@csrf_exempt
@require_http_methods(["PATCH"])
def settings_api(request, tenant_slug):
    business = _business(tenant_slug)
    data = _body(request)
    if not isinstance(data, dict):
        return _json({"error": "Invalid settings."}, 400)
    if "gst_rate" in data:
        try:
            value = Decimal(str(data["gst_rate"]))
            if not Decimal("0") <= value <= Decimal("30"):
                raise ValueError
            business.gst_rate = value
        except (ValueError, InvalidOperation, TypeError):
            return _json({"error": "GST rate must be between 0% and 30%."}, 400)
    if "prep_minutes" in data:
        try:
            value = int(data["prep_minutes"])
            if not 5 <= value <= 120:
                raise ValueError
            business.prep_minutes = value
        except (ValueError, TypeError):
            return _json({"error": "Preparation time must be 5–120 minutes."}, 400)
    for field in ("name", "location", "gstin"):
        if field in data:
            value = str(data[field]).strip()
            limit = 120 if field in {"name", "location"} else 20
            if field == "name" and not value:
                return _json({"error": "Business name cannot be blank."}, 400)
            setattr(business, field, value[:limit])
    if str(data.get("wifi_password", "")).strip():
        business.wifi_password = str(data["wifi_password"]).strip()[:120]
    business.save()
    return _json({"business": _business_data(business)})
