import uuid
from pathlib import Path

from django.db import models
from django.utils import timezone


def menu_item_image_upload_to(instance, filename):
    suffix = Path(filename).suffix.lower()
    return f"menu-items/{instance.business.slug}/{uuid.uuid4().hex}{suffix}"


class Business(models.Model):
    name = models.CharField(max_length=120)
    slug = models.SlugField(max_length=80, unique=True)
    location = models.CharField(max_length=120, blank=True)
    gstin = models.CharField(max_length=20, blank=True)
    gst_rate = models.DecimalField(max_digits=5, decimal_places=2, default=5)
    upi_vpa = models.CharField(max_length=255, blank=True)
    wifi_password = models.CharField(max_length=120, blank=True)
    prep_minutes = models.PositiveSmallIntegerField(default=18)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class DiningTable(models.Model):
    business = models.ForeignKey(Business, on_delete=models.CASCADE, related_name="tables")
    code = models.CharField(max_length=20)
    capacity = models.PositiveSmallIntegerField(default=2)
    is_prebooked = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["code"]
        constraints = [models.UniqueConstraint(fields=["business", "code"], name="unique_table_per_business")]

    def __str__(self):
        return f"{self.business.name} · {self.code}"


class MenuCategory(models.Model):
    business = models.ForeignKey(Business, on_delete=models.CASCADE, related_name="categories")
    name = models.CharField(max_length=80)
    sort_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "name"]
        constraints = [models.UniqueConstraint(fields=["business", "name"], name="unique_category_per_business")]

    def __str__(self):
        return self.name


class MenuItem(models.Model):
    business = models.ForeignKey(Business, on_delete=models.CASCADE, related_name="menu_items")
    category = models.ForeignKey(MenuCategory, on_delete=models.SET_NULL, null=True, blank=True, related_name="items")
    name = models.CharField(max_length=120)
    description = models.CharField(max_length=280, blank=True)
    image = models.FileField(upload_to=menu_item_image_upload_to, blank=True)
    price = models.DecimalField(max_digits=9, decimal_places=2)
    is_vegetarian = models.BooleanField(default=True)
    is_available = models.BooleanField(default=True)
    featured = models.BooleanField(default=False)

    class Meta:
        ordering = ["category__sort_order", "name"]

    def __str__(self):
        return self.name


class Customer(models.Model):
    business = models.ForeignKey(Business, on_delete=models.CASCADE, related_name="customers")
    name = models.CharField(max_length=120)
    phone = models.CharField(max_length=32)
    email = models.EmailField(blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    last_visit_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["name"]
        constraints = [models.UniqueConstraint(fields=["business", "phone"], name="unique_customer_phone_per_business")]


class OperatingExpense(models.Model):
    business = models.ForeignKey(Business, on_delete=models.CASCADE, related_name="expenses")
    description = models.CharField(max_length=160)
    category = models.CharField(max_length=60, default="Other")
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    incurred_on = models.DateField(default=timezone.localdate)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-incurred_on", "-id"]


class StaffMember(models.Model):
    business = models.ForeignKey(Business, on_delete=models.CASCADE, related_name="staff")
    name = models.CharField(max_length=120)
    monthly_salary = models.DecimalField(max_digits=10, decimal_places=2)
    started_on = models.DateField(default=timezone.localdate)
    ended_on = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["name"]


class Order(models.Model):
    STATUS_CHOICES = [(value, label) for value, label in [
        ("received", "Received"),
        ("preparing", "Preparing"),
        ("ready", "Ready"),
        ("served", "Served"),
        ("cancelled", "Cancelled"),
    ]]
    PAYMENT_CHOICES = [(value, label) for value, label in [
        ("not_selected", "Not selected"),
        ("cash", "Cash"),
        ("online", "Online"),
    ]]
    PAYMENT_STATUS_CHOICES = [(value, label) for value, label in [
        ("unselected", "Payment not selected"),
        ("due", "Due at counter"),
        ("pending", "Online payment pending"),
        ("reported", "Customer reported paid"),
        ("paid", "Paid"),
    ]]

    business = models.ForeignKey(Business, on_delete=models.CASCADE, related_name="orders")
    table = models.ForeignKey(DiningTable, on_delete=models.PROTECT, related_name="orders")
    customer = models.ForeignKey(Customer, on_delete=models.SET_NULL, null=True, blank=True, related_name="orders")
    number = models.CharField(max_length=24)
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default="received")
    payment_method = models.CharField(max_length=16, choices=PAYMENT_CHOICES, default="not_selected")
    payment_status = models.CharField(max_length=16, choices=PAYMENT_STATUS_CHOICES, default="unselected")
    subtotal = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    gst_rate = models.DecimalField(max_digits=5, decimal_places=2, default=5)
    cgst = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    sgst = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    total = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    eta_minutes = models.PositiveSmallIntegerField(default=18)
    estimated_ready_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)
    notes = models.CharField(max_length=280, blank=True)
    invoice_issued_at = models.DateTimeField(null=True, blank=True)
    payment_reported_at = models.DateTimeField(null=True, blank=True)
    payment_completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [models.UniqueConstraint(fields=["business", "number"], name="unique_order_number_per_business")]


class OrderLine(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="lines")
    item = models.ForeignKey(MenuItem, on_delete=models.PROTECT, related_name="order_lines")
    item_name = models.CharField(max_length=120)
    quantity = models.PositiveSmallIntegerField()
    unit_price = models.DecimalField(max_digits=9, decimal_places=2)

    @property
    def line_total(self):
        return self.unit_price * self.quantity


class Feedback(models.Model):
    order = models.OneToOneField(Order, on_delete=models.CASCADE, related_name="feedback")
    rating = models.PositiveSmallIntegerField()
    comment = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-created_at"]


class WaiterCall(models.Model):
    STATUS_CHOICES = [(value, label) for value, label in [
        ("open", "New"),
        ("acknowledged", "On the way"),
        ("resolved", "Resolved"),
    ]]

    business = models.ForeignKey(Business, on_delete=models.CASCADE, related_name="waiter_calls")
    table = models.ForeignKey(DiningTable, on_delete=models.CASCADE, related_name="waiter_calls")
    order = models.ForeignKey(Order, on_delete=models.SET_NULL, null=True, blank=True, related_name="waiter_calls")
    note = models.CharField(max_length=160, blank=True)
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default="open")
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
