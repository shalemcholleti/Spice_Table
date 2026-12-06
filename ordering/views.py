import json
import re
import uuid
from calendar import monthrange
from datetime import date, datetime, time, timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from io import BytesIO
from pathlib import Path
from urllib.parse import urlencode, urlparse

import qrcode
from qrcode.image.svg import SvgPathImage
from django.db import transaction
from django.db.models import Count, Q, Sum
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import render
from django.utils import timezone
from django.utils.text import slugify
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from .models import Business, Customer, DiningTable, Feedback, MenuCategory, MenuItem, OperatingExpense, Order, OrderLine, StaffMember, WaiterCall

CENT = Decimal("0.01")
MENU_IMAGE_MAX_BYTES = 5 * 1024 * 1024
MENU_IMAGE_TYPES = {
    ".jpg": ({"image/jpeg"}, lambda data: data.startswith(b"\xff\xd8\xff")),
    ".jpeg": ({"image/jpeg"}, lambda data: data.startswith(b"\xff\xd8\xff")),
    ".png": ({"image/png"}, lambda data: data.startswith(b"\x89PNG\r\n\x1a\n")),
    ".webp": ({"image/webp"}, lambda data: len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP"),
    ".gif": ({"image/gif"}, lambda data: data.startswith((b"GIF87a", b"GIF89a"))),
}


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


def _menu_request_data(request):
    if request.content_type and request.content_type.lower().startswith("multipart/form-data"):
        data = request.POST.dict()
        for field in ("is_vegetarian", "featured", "is_available", "remove_image"):
            if field in data:
                data[field] = str(data[field]).lower() in {"true", "1", "on", "yes"}
        return data
    return _body(request)


def _menu_image_error(upload):
    if not upload:
        return None
    if upload.size <= 0:
        return "Choose a food photo with content."
    if upload.size > MENU_IMAGE_MAX_BYTES:
        return "Food photos must be 5 MB or smaller."
    suffix = Path(upload.name).suffix.lower()
    rule = MENU_IMAGE_TYPES.get(suffix)
    content_type = (upload.content_type or "").split(";", 1)[0].lower()
    if not rule or content_type not in rule[0]:
        return "Use a JPG, PNG, WebP, or GIF food photo."
    header = upload.read(12)
    upload.seek(0)
    if not rule[1](header):
        return "That file does not appear to be a valid image."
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
    "upi_vpa": business.upi_vpa,
    "wifi_configured": bool(business.wifi_password),
    "prep_minutes": business.prep_minutes,
        "tables": [
            {"id": table.id, "code": table.code, "capacity": table.capacity, "is_active": table.is_active,
                 "is_prebooked": table.is_prebooked,
                 "menu_path": f"/menu/{business.slug}/{table.code}/"}
            for table in business.tables.filter(is_active=True)
        ],
    }


def _item_data(item):
    return {
        "id": item.id,
        "name": item.name,
        "description": item.description,
        "image_url": item.image.url if item.image else "",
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
        "customer_saved": bool(order.customer_id),
        "number": order.number,
        "table_code": order.table.code,
        "status": order.status,
        "payment_method": order.payment_method,
        "payment_status": order.payment_status,
        "payment_reported_at": order.payment_reported_at.isoformat() if order.payment_reported_at else None,
        "invoice_issued": order.invoice_issued_at is not None,
        "invoice_number": f"INV-{order.number}" if order.invoice_issued_at else None,
        "business_upi_configured": bool(order.business.upi_vpa),
        "payment_qr_demo": bool(order.business.upi_vpa and order.business.upi_vpa.endswith(".invalid")),
        "feedback_submitted": getattr(order, "feedback", None) is not None,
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


def _table_state_data(table):
    order = table.orders.filter(status__in=["received", "preparing", "ready", "served"]).exclude(
        payment_status="paid"
    ).order_by("-created_at").first()
    calls = table.waiter_calls.filter(status__in=["open", "acknowledged"]).order_by("-created_at")
    waiter_requests = [{
        "id": call.id, "note": call.note, "status": call.status,
        "created_at": call.created_at.isoformat(),
    } for call in calls]
    return {
        "id": table.id,
        "code": table.code,
        "capacity": table.capacity,
        "is_prebooked": table.is_prebooked,
        "occupancy": "occupied" if order or waiter_requests else "empty",
        "current_order": {
            "id": order.id,
            "number": order.number,
            "status": order.status,
            "payment_status": order.payment_status,
            "invoice_issued": order.invoice_issued_at is not None,
            "remaining_minutes": _remaining_minutes(order),
        } if order else None,
        "waiter_calls": waiter_requests,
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
        upi_vpa=f"{slug}-demo@spicetable.invalid",
        wifi_password=str(data.get("wifi_password", ""))[:120], prep_minutes=prep,
    )
    DiningTable.objects.bulk_create([DiningTable(business=business, code=f"T{i:02d}") for i in range(1, 9)])
    return _json({"business": _business_data(business)}, 201)


@csrf_exempt
@require_http_methods(["GET"])
def state_api(request, tenant_slug):
    business = _business(tenant_slug)
    orders_query = business.orders.select_related("table", "business", "feedback").prefetch_related("lines")
    orders_by_id = {order.id: order for order in orders_query.all()[:40]}
    for order in orders_query.filter(payment_status__in=["due", "pending", "reported"]):
        orders_by_id[order.id] = order
    for order in orders_query.filter(payment_status="paid").order_by("-payment_completed_at")[:40]:
        orders_by_id[order.id] = order
    orders = sorted(orders_by_id.values(), key=lambda order: order.created_at, reverse=True)
    calls = business.waiter_calls.select_related("table", "order").filter(status__in=["open", "acknowledged"])[:30]
    today = timezone.localdate()
    sales = business.orders.filter(payment_status="paid", payment_completed_at__date=today).aggregate(total=Sum("total"))["total"] or Decimal("0.00")
    menu = MenuItem.objects.filter(business=business).select_related("category")
    return _json({
        "business": _business_data(business),
        "orders": [_order_data(order) for order in orders],
        "tables": [_table_state_data(table) for table in business.tables.filter(is_active=True)],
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
    data = _menu_request_data(request)
    if not isinstance(data, dict) or not str(data.get("name", "")).strip():
        return _json({"error": "Enter a dish name."}, 400)
    image = request.FILES.get("image")
    image_error = _menu_image_error(image)
    if image_error:
        return _json({"error": image_error}, 400)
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
    item = MenuItem(
        business=business, category=category, name=str(data["name"]).strip()[:120],
        description=str(data.get("description", ""))[:280], price=price,
        is_vegetarian=bool(data.get("is_vegetarian", True)), featured=bool(data.get("featured", False)),
    )
    if image:
        item.image = image
    item.save()
    return _json({"item": _item_data(item)}, 201)


@csrf_exempt
@require_http_methods(["PATCH", "POST"])
def menu_item_detail_api(request, tenant_slug, item_id):
    business = _business(tenant_slug)
    try:
        item = business.menu_items.select_related("category").get(id=item_id)
    except MenuItem.DoesNotExist:
        return _json({"error": "Menu item not found."}, 404)
    data = _menu_request_data(request)
    if not isinstance(data, dict):
        return _json({"error": "Invalid update."}, 400)
    image = request.FILES.get("image")
    image_error = _menu_image_error(image)
    if image_error:
        return _json({"error": image_error}, 400)
    if "name" in data:
        name = str(data["name"]).strip()
        if not name:
            return _json({"error": "Enter a dish name."}, 400)
        item.name = name[:120]
    if "description" in data:
        item.description = str(data["description"])[:280]
    if "category" in data:
        category_name = str(data["category"]).strip()[:80]
        item.category = MenuCategory.objects.get_or_create(business=business, name=category_name)[0] if category_name else None
    if "is_vegetarian" in data:
        item.is_vegetarian = bool(data["is_vegetarian"])
    if "featured" in data:
        item.featured = bool(data["featured"])
    if "is_available" in data:
        item.is_available = bool(data["is_available"])
    if "price" in data:
        try:
            item.price = _money(data["price"])
            if item.price <= 0 or item.price > Decimal("999999"):
                raise ValueError
        except (ValueError, InvalidOperation, TypeError):
            return _json({"error": "Enter a valid price greater than ₹0."}, 400)
    image_storage = item.image.storage
    old_image_name = item.image.name if item.image else ""
    if image:
        item.image = image
    elif data.get("remove_image"):
        item.image = ""
    item.save()
    if old_image_name and (image or data.get("remove_image")):
        image_storage.delete(old_image_name)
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
@require_http_methods(["PATCH", "DELETE"])
def table_detail_api(request, tenant_slug, table_id):
    business = _business(tenant_slug)
    try:
        table = business.tables.get(id=table_id, is_active=True)
    except DiningTable.DoesNotExist:
        return _json({"error": "Table not found."}, 404)
    if request.method == "DELETE":
        active_order = table.orders.filter(status__in=["received", "preparing", "ready", "served"]).exclude(payment_status="paid").exists()
        active_calls = table.waiter_calls.filter(status__in=["open", "acknowledged"]).exists()
        if active_order or active_calls:
            return _json({"error": "Resolve the table’s active order and waiter requests before removing it."}, 409)
        table.is_active = False
        table.save(update_fields=["is_active"])
        return _json({"removed": True})
    data = _body(request)
    if not isinstance(data, dict):
        return _json({"error": "Invalid table details."}, 400)
    if "capacity" in data:
        try:
            capacity = int(data["capacity"])
            if not 1 <= capacity <= 24:
                raise ValueError
        except (ValueError, TypeError):
            return _json({"error": "Table capacity must be between 1 and 24."}, 400)
        table.capacity = capacity
    if "is_prebooked" in data:
        if not isinstance(data["is_prebooked"], bool):
            return _json({"error": "Prebooked must be true or false."}, 400)
        table.is_prebooked = data["is_prebooked"]
    table.save(update_fields=["capacity", "is_prebooked"])
    return _json({"table": {"id": table.id, "code": table.code, "capacity": table.capacity,
                    "is_prebooked": table.is_prebooked, "menu_path": f"/menu/{business.slug}/{table.code}/"}})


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
    if order.invoice_issued_at and status != "served":
        return _json({"error": "A final invoice has been issued; the served order cannot be moved back."}, 409)
    order.status = status
    now = timezone.now()
    if status == "preparing":
        order.estimated_ready_at = now + timedelta(minutes=max(3, business.prep_minutes // 2))
    elif status in {"ready", "served", "cancelled"}:
        order.estimated_ready_at = now
    order.save()
    order = Order.objects.select_related("table", "business", "feedback").prefetch_related("lines").get(id=order.id)
    return _json({"order": _order_data(order)})


@csrf_exempt
@require_http_methods(["POST"])
def order_invoice_api(request, tenant_slug, order_id):
    business = _business(tenant_slug)
    try:
        order = business.orders.select_related("table", "business", "feedback").prefetch_related("lines").get(id=order_id)
    except Order.DoesNotExist:
        return _json({"error": "Order not found."}, 404)
    if order.status != "served":
        return _json({"error": "The final invoice is available after the kitchen marks this order served."}, 409)
    if order.invoice_issued_at is None:
        order.invoice_issued_at = timezone.now()
        order.save(update_fields=["invoice_issued_at", "updated_at"])
    return _json({"order": _order_data(order)})


@csrf_exempt
@require_http_methods(["GET"])
def payment_qr_api(request, tenant_slug, order_id):
    business = _business(tenant_slug)
    try:
        order = business.orders.select_related("business").get(id=order_id)
    except Order.DoesNotExist:
        return _json({"error": "Order not found."}, 404)
    if order.status != "served" or not order.invoice_issued_at or order.payment_method != "online":
        return _json({"error": "Choose UPI after requesting the final invoice."}, 409)
    if not business.upi_vpa:
        return _json({"error": "This business has not configured a UPI ID."}, 409)
    uri = "upi://pay?" + urlencode({
        "pa": business.upi_vpa,
        "pn": business.name[:80],
        "am": f"{order.total:.2f}",
        "cu": "INR",
        "tn": f"SpiceTable {order.number}"[:80],
    })
    code = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=8, border=2)
    code.add_data(uri)
    code.make(fit=True)
    image = code.make_image(image_factory=SvgPathImage, fill_color="#315846", back_color="#fffdf8")
    output = BytesIO()
    image.save(output)
    response = HttpResponse(output.getvalue(), content_type="image/svg+xml; charset=utf-8")
    response["Cache-Control"] = "no-store"
    return response


@csrf_exempt
@require_http_methods(["POST"])
def order_payment_api(request, tenant_slug, order_id):
    business = _business(tenant_slug)
    try:
        order = business.orders.select_related("business").get(id=order_id)
    except Order.DoesNotExist:
        return _json({"error": "Order not found."}, 404)
    data = _body(request)
    method = data.get("method") if isinstance(data, dict) else None
    if method not in {"cash", "online"}:
        return _json({"error": "Choose cash or online payment."}, 400)
    if order.status != "served" or not order.invoice_issued_at:
        return _json({"error": "Request the final invoice after service before choosing payment."}, 409)
    if order.payment_status in {"reported", "paid"}:
        return _json({"error": "Payment has already been reported or confirmed and cannot be changed."}, 409)
    if method == "online" and not business.upi_vpa:
        return _json({"error": "This business has not configured a UPI ID. Choose cash or ask the team."}, 409)
    order.payment_method = method
    order.payment_status = "due" if method == "cash" else "pending"
    order.save(update_fields=["payment_method", "payment_status", "updated_at"])
    note = "Pay your server; the owner will confirm cash received." if method == "cash" else (
        "Demo UPI QR only: the sample VPA cannot receive funds."
        if business.upi_vpa.endswith(".invalid")
        else "Scan the UPI QR, then report payment. The owner must verify the transfer; this demo has no automatic provider callback."
    )
    return _json({"payment_method": order.payment_method, "payment_status": order.payment_status, "note": note})


@csrf_exempt
@require_http_methods(["POST"])
def order_payment_report_api(request, tenant_slug, order_id):
    business = _business(tenant_slug)
    try:
        order = business.orders.select_related("business").get(id=order_id)
    except Order.DoesNotExist:
        return _json({"error": "Order not found."}, 404)
    if not order.invoice_issued_at or order.payment_method != "online":
        return _json({"error": "Choose UPI after the final invoice is issued."}, 409)
    if order.payment_status == "reported":
        return _json({"payment_status": "reported", "note": "The team has your payment report and will verify it."})
    if order.payment_status != "pending":
        return _json({"error": "There is no pending UPI payment to report."}, 409)
    order.payment_status = "reported"
    order.payment_reported_at = timezone.now()
    order.save(update_fields=["payment_status", "payment_reported_at", "updated_at"])
    note = "Demo payment report sent; the sample QR did not transfer money."
    if not business.upi_vpa.endswith(".invalid"):
        note = "Payment reported. The team will verify the UPI transfer before marking it paid."
    return _json({"payment_status": order.payment_status, "note": note})


@csrf_exempt
@require_http_methods(["POST"])
def order_payment_confirm_api(request, tenant_slug, order_id):
    business = _business(tenant_slug)
    try:
        order = business.orders.get(id=order_id)
    except Order.DoesNotExist:
        return _json({"error": "Order not found."}, 404)
    if not order.invoice_issued_at:
        return _json({"error": "Issue the final invoice before confirming payment."}, 409)
    if order.payment_status == "paid":
        return _json({"payment_status": "paid", "note": "Payment is already confirmed."})
    expected_status = "due" if order.payment_method == "cash" else "reported"
    if order.payment_status != expected_status:
        return _json({"error": "Verify the payment with the guest or payment app before confirming it."}, 409)
    order.payment_status = "paid"
    order.payment_completed_at = timezone.now()
    order.save(update_fields=["payment_status", "payment_completed_at", "updated_at"])
    return _json({"payment_status": order.payment_status, "note": "Payment confirmed."})


@csrf_exempt
@require_http_methods(["POST"])
def order_feedback_api(request, tenant_slug, order_id):
    business = _business(tenant_slug)
    try:
        order = business.orders.select_related("business").get(id=order_id)
    except Order.DoesNotExist:
        return _json({"error": "Order not found."}, 404)
    if order.payment_status != "paid":
        return _json({"error": "Feedback is available after payment is confirmed."}, 409)
    if Feedback.objects.filter(order=order).exists():
        return _json({"error": "Feedback has already been sent for this order."}, 409)
    data = _body(request)
    try:
        rating = int(data.get("rating")) if isinstance(data, dict) else 0
        if not 1 <= rating <= 5:
            raise ValueError
    except (TypeError, ValueError):
        return _json({"error": "Choose a rating from 1 to 5."}, 400)
    comment = str(data.get("comment", "")).strip()[:500]
    Feedback.objects.create(order=order, rating=rating, comment=comment)
    return _json({"feedback_submitted": True, "message": "Thank you for sharing feedback."}, 201)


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
    if "upi_vpa" in data:
        upi_vpa = str(data.get("upi_vpa", "")).strip()
        if upi_vpa and not re.fullmatch(r"[A-Za-z0-9._-]{2,128}@[A-Za-z0-9.-]{2,120}", upi_vpa):
            return _json({"error": "Enter a valid UPI ID such as restaurant@bank."}, 400)
        business.upi_vpa = upi_vpa
    business.save()
    return _json({"business": _business_data(business)})


@csrf_exempt
@require_http_methods(["GET"])
def table_current_order_api(request, tenant_slug, table_code):
    business = _business(tenant_slug)
    try:
        table = _require_table(business, table_code)
    except ValueError as exc:
        return _json({"error": str(exc)}, 404)
    order = business.orders.select_related("table", "business", "feedback").prefetch_related("lines").filter(
        table=table
    ).exclude(status="cancelled").order_by("-created_at", "-id").first()
    if not order:
        return _json({"order": None})
    if order.payment_status == "paid" and order.customer_id and getattr(order, "feedback", None):
        return _json({"order": None})
    return _json({"order": _order_data(order), "wifi_password": business.wifi_password})


@csrf_exempt
@require_http_methods(["POST"])
def order_customer_api(request, tenant_slug, order_id):
    business = _business(tenant_slug)
    try:
        order = business.orders.get(id=order_id)
    except Order.DoesNotExist:
        return _json({"error": "Order not found."}, 404)
    if order.payment_status != "paid":
        return _json({"error": "Save customer details after payment is confirmed."}, 409)
    data = _body(request)
    if not isinstance(data, dict):
        return _json({"error": "Enter your name and phone number."}, 400)
    name = str(data.get("name", "")).strip()
    phone = re.sub(r"[\s().-]", "", str(data.get("phone", "")).strip())
    email = str(data.get("email", "")).strip()[:254]
    phone_digits = phone[1:] if phone.startswith("+") else phone
    if not name or len(name) > 120:
        return _json({"error": "Enter your name (up to 120 characters)."}, 400)
    if not phone_digits.isdigit() or not 7 <= len(phone_digits) <= 15:
        return _json({"error": "Enter a valid phone number with 7–15 digits."}, 400)
    if email and not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
        return _json({"error": "Enter a valid email address or leave it blank."}, 400)
    now = timezone.now()
    visit_at = order.payment_completed_at or now
    customer, created = Customer.objects.get_or_create(
        business=business, phone=phone,
        defaults={"name": name, "email": email, "last_visit_at": visit_at},
    )
    if not created:
        customer.name = name
        customer.email = email
        customer.last_visit_at = max(customer.last_visit_at, visit_at)
        customer.save(update_fields=["name", "email", "last_visit_at"])
    order.customer = customer
    order.save(update_fields=["customer", "updated_at"])
    return _json({"customer_saved": True, "message": "Your visit has been added to your customer record."}, 201)


def _parse_report_date(value, fallback):
    if not value:
        return fallback
    try:
        return date.fromisoformat(str(value))
    except ValueError:
        return None


def _paid_orders(business, start, end):
    return business.orders.filter(
        payment_status="paid", payment_completed_at__date__gte=start, payment_completed_at__date__lte=end,
    )


def _sales_total(business, start, end):
    return _paid_orders(business, start, end).aggregate(total=Sum("total"))["total"] or Decimal("0.00")


def _month_start(value):
    return date(value.year, value.month, 1)


def _previous_month(value):
    return date(value.year - 1, 12, 1) if value.month == 1 else date(value.year, value.month - 1, 1)


def _payroll_cost(business, start, end):
    total = Decimal("0.00")
    for worker in business.staff.filter(started_on__lte=end).filter(Q(ended_on__isnull=True) | Q(ended_on__gte=start)):
        cursor = max(start, worker.started_on)
        active_end = min(end, worker.ended_on or end)
        while cursor <= active_end:
            days_in_month = monthrange(cursor.year, cursor.month)[1]
            chunk_end = min(active_end, date(cursor.year, cursor.month, days_in_month))
            active_days = (chunk_end - cursor).days + 1
            total += worker.monthly_salary * Decimal(active_days) / Decimal(days_in_month)
            cursor = chunk_end + timedelta(days=1)
    return _money(total)


def _monthly_sales(business, today):
    months = []
    first = _month_start(today)
    for offset in range(5, -1, -1):
        year, month = first.year, first.month - offset
        while month <= 0:
            year -= 1
            month += 12
        start = date(year, month, 1)
        end = date(year, month, monthrange(year, month)[1])
        months.append({"month": start.strftime("%Y-%m"), "label": start.strftime("%b %Y"),
                       "sales": float(_sales_total(business, start, end))})
    return months


@csrf_exempt
@require_http_methods(["GET"])
def reports_api(request, tenant_slug):
    business = _business(tenant_slug)
    today = timezone.localdate()
    period = request.GET.get("period", "month")
    if period not in {"week", "month"}:
        return _json({"error": "Choose a weekly or monthly report."}, 400)
    if period == "week":
        start = today - timedelta(days=today.weekday())
        elapsed = (today - start).days
        previous_start, previous_end = start - timedelta(days=7), start - timedelta(days=7 - elapsed)
        end = today
    else:
        requested_month = request.GET.get("month")
        try:
            selected = datetime.strptime(requested_month, "%Y-%m").date() if requested_month else _month_start(today)
            start = _month_start(selected)
            if start > _month_start(today):
                raise ValueError
        except ValueError:
            return _json({"error": "Choose a valid month that is not in the future."}, 400)
        selected_month_end = date(start.year, start.month, monthrange(start.year, start.month)[1])
        end = min(today, selected_month_end)
        previous_start = _previous_month(start)
        previous_month_end = date(previous_start.year, previous_start.month, monthrange(previous_start.year, previous_start.month)[1])
        previous_end = previous_month_end if end == selected_month_end else date(
            previous_start.year, previous_start.month, min(end.day, previous_month_end.day)
        )
    sales = _sales_total(business, start, end)
    previous_sales = _sales_total(business, previous_start, previous_end)
    change = None if not previous_sales else float((sales - previous_sales) * Decimal("100") / previous_sales)
    item_totals = list(_paid_orders(business, start, end).values("lines__item_name").annotate(
        quantity=Sum("lines__quantity")
    ).order_by("-quantity", "lines__item_name"))
    best = item_totals[0] if item_totals else None
    least = item_totals[-1] if item_totals else None
    expenses = list(business.expenses.filter(incurred_on__gte=start, incurred_on__lte=end).values(
        "id", "description", "category", "amount", "incurred_on"
    ))
    expense_sum = sum((row["amount"] for row in expenses), Decimal("0.00"))
    salary_sum = _payroll_cost(business, start, end)
    workers = business.staff.filter(ended_on__isnull=True)
    customers = business.customers.annotate(visit_count=Count("orders", filter=Q(orders__payment_status="paid")))
    repeat_rows = customers.filter(visit_count__gte=2).order_by("-visit_count", "name")
    lapsed_rows = customers.filter(last_visit_at__date__lt=today - timedelta(days=60)).order_by("last_visit_at", "name")

    def customer_data(customer):
        return {"name": customer.name, "phone": customer.phone, "visits": customer.visit_count,
                "last_visit": customer.last_visit_at.isoformat(), "days_since_visit": (today - customer.last_visit_at.date()).days}

    return _json({
        "period": period, "month": start.strftime("%Y-%m") if period == "month" else None,
        "start": start.isoformat(), "end": end.isoformat(),
        "previous_start": previous_start.isoformat(), "previous_end": previous_end.isoformat(),
        "sales": float(sales), "previous_sales": float(previous_sales), "sales_change_percent": change,
        "sales_direction": "increased" if sales > previous_sales else "decreased" if sales < previous_sales else "unchanged",
        "most_ordered": {"name": best["lines__item_name"], "quantity": best["quantity"]} if best else None,
        "least_ordered": {"name": least["lines__item_name"], "quantity": least["quantity"]} if least else None,
        "item_totals": [{"name": row["lines__item_name"], "quantity": row["quantity"]} for row in item_totals],
        "monthly_sales": _monthly_sales(business, today),
        "expenses": [{**row, "amount": float(row["amount"]), "incurred_on": row["incurred_on"].isoformat()} for row in expenses],
        "operating_expenses": float(expense_sum), "salary_expenses": float(salary_sum),
        "total_expenses": float(_money(expense_sum + salary_sum)),
        "staff": [{"id": worker.id, "name": worker.name, "monthly_salary": float(worker.monthly_salary),
                   "started_on": worker.started_on.isoformat()} for worker in workers],
        "customer_count": customers.count(), "repeat_customer_count": repeat_rows.count(),
        "repeat_customers": [customer_data(row) for row in repeat_rows[:100]],
        "lapsed_customer_count": lapsed_rows.count(), "lapsed_days": 60,
        "lapsed_customers": [customer_data(row) for row in lapsed_rows[:100]],
    })


@csrf_exempt
@require_http_methods(["GET", "POST"])
def expenses_api(request, tenant_slug):
    business = _business(tenant_slug)
    if request.method == "GET":
        expenses = business.expenses.all()[:200]
        return _json({"expenses": [{"id": row.id, "description": row.description, "category": row.category,
                                     "amount": float(row.amount), "incurred_on": row.incurred_on.isoformat()} for row in expenses]})
    data = _body(request)
    if not isinstance(data, dict) or not str(data.get("description", "")).strip():
        return _json({"error": "Enter an expense description."}, 400)
    try:
        amount = _money(data.get("amount", 0))
        incurred_on = _parse_report_date(data.get("incurred_on"), timezone.localdate())
        if amount <= 0 or amount > Decimal("99999999") or incurred_on is None or incurred_on > timezone.localdate():
            raise ValueError
    except (ValueError, InvalidOperation, TypeError):
        return _json({"error": "Enter a valid positive amount and a date no later than today."}, 400)
    expense = OperatingExpense.objects.create(business=business, description=str(data["description"]).strip()[:160],
        category=str(data.get("category", "Other")).strip()[:60] or "Other", amount=amount, incurred_on=incurred_on)
    return _json({"expense": {"id": expense.id, "description": expense.description, "category": expense.category,
                               "amount": float(expense.amount), "incurred_on": expense.incurred_on.isoformat()}}, 201)


@csrf_exempt
@require_http_methods(["DELETE"])
def expense_detail_api(request, tenant_slug, expense_id):
    business = _business(tenant_slug)
    deleted, _ = business.expenses.filter(id=expense_id).delete()
    return _json({"deleted": True}) if deleted else _json({"error": "Expense not found."}, 404)


@csrf_exempt
@require_http_methods(["GET", "POST"])
def staff_api(request, tenant_slug):
    business = _business(tenant_slug)
    if request.method == "GET":
        return _json({"staff": [{"id": row.id, "name": row.name, "monthly_salary": float(row.monthly_salary),
                                 "started_on": row.started_on.isoformat()} for row in business.staff.filter(ended_on__isnull=True)]})
    data = _body(request)
    name = str(data.get("name", "")).strip() if isinstance(data, dict) else ""
    try:
        salary = _money(data.get("monthly_salary", 0))
        started_on = _parse_report_date(data.get("started_on"), timezone.localdate())
        if not name or salary <= 0 or salary > Decimal("99999999") or started_on is None or started_on > timezone.localdate():
            raise ValueError
    except (ValueError, InvalidOperation, TypeError):
        return _json({"error": "Enter a worker name, a positive monthly salary, and a start date no later than today."}, 400)
    worker = StaffMember.objects.create(business=business, name=name[:120], monthly_salary=salary, started_on=started_on)
    return _json({"staff": {"id": worker.id, "name": worker.name, "monthly_salary": float(worker.monthly_salary),
                             "started_on": worker.started_on.isoformat()}}, 201)


@csrf_exempt
@require_http_methods(["DELETE"])
def staff_detail_api(request, tenant_slug, staff_id):
    business = _business(tenant_slug)
    try:
        worker = business.staff.get(id=staff_id, ended_on__isnull=True)
    except StaffMember.DoesNotExist:
        return _json({"error": "Worker not found."}, 404)
    worker.ended_on = timezone.localdate()
    worker.save(update_fields=["ended_on"])
    return _json({"deleted": True, "historical_salary_preserved": True})
